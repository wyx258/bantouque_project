# backend/services/chat_service.py
"""对话编排服务：串联会话、模型、工具，项目核心业务层。"""

import logging
from typing import Any

import httpx

from backend.config import settings
from backend.models.schemas import ChatMessage
from backend.services import session_store
from backend.services.llm_client import (
    call_real_llm,
    is_llm_available,
    synthesize_tool_reply,
)
from backend.services.mock_llm import mock_process
from backend.tools.registry import execute_tool, format_tool_reply

logger = logging.getLogger(__name__)

# 此类 API 错误不应静默降级 Mock，应直接告知用户
_LLM_FATAL_STATUS = frozenset({401, 402, 403, 429})


class LLMCallError(Exception):
    """大模型远程调用失败（余额不足、鉴权失败等）。"""


def _format_llm_error(exc: Exception) -> str:
    """将 LLM 调用异常转为可读说明。"""
    if isinstance(exc, httpx.HTTPStatusError):
        try:
            body = exc.response.json()
            msg = body.get("error", {}).get("message") or exc.response.text
            return f"HTTP {exc.response.status_code} - {msg}"
        except Exception:
            return f"HTTP {exc.response.status_code} - {exc.response.text[:200]}"
    return str(exc)


def _user_friendly_llm_error(exc: Exception) -> str:
    """生成面向用户的错误说明。"""
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code == 402:
            return "DeepSeek 账户余额不足，请登录 platform.deepseek.com 充值后重试"
        if code == 401:
            return "API Key 无效或已过期，请检查 .env 中的 LLM_API_KEY"
        if code == 403:
            return "API 访问被拒绝，请检查 Key 权限或账户状态"
        if code == 429:
            return "API 调用频率超限，请稍后再试"
    return f"大模型 API 调用失败：{_format_llm_error(exc)}"


def _should_fallback_to_mock(exc: Exception) -> bool:
    """网络抖动等临时错误可降级 Mock；鉴权/余额类错误应直接报错。"""
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code not in _LLM_FATAL_STATUS
    if isinstance(exc, (httpx.ConnectError, httpx.TimeoutException)):
        return True
    return False


def _history_to_dicts(history: list[ChatMessage]) -> list[dict[str, str]]:
    """ChatMessage 列表转为 dict 列表，供模型层使用。"""
    return [{"role": m.role, "content": m.content} for m in history]


def _get_or_create_session(session_id: str | None) -> str:
    """【文档节点 2】获取已有会话或创建新会话。"""
    if session_id and session_store.get_session(session_id) is not None:
        return session_id
    return session_store.create_session()


class ChatService:
    async def chat(self, message: str, session_id: str | None) -> dict[str, Any]:
        """
        核心对话流程（对齐方案说明 §5）：
        接收消息 → 会话管理 → 模型分支 → 工具执行 → 写入历史 → 返回响应
        """
        # 【节点 1】参数校验
        message = message.strip()
        if not message:
            raise ValueError("消息不能为空")

        # 【节点 2】获取/创建会话
        sid = _get_or_create_session(session_id)

        # 【节点 3】追加用户消息并截断历史
        session_store.append_message(sid, "user", message)
        session_store.trim_history(sid, max_rounds=20)

        # 【节点 4】构建历史（不含刚追加的 user 消息）
        history = session_store.get_session(sid) or []
        history_dicts = _history_to_dicts(history[:-1])

        use_mock = settings.mock_mode or not is_llm_available()
        tool_used: str | None = None
        tool_result: dict[str, Any] | None = None
        reply: str

        # 【节点 5】模型分支：Mock / 真实 LLM / 降级
        if use_mock:
            result = mock_process(message, history_dicts)
            reply = result["reply"]
            tool_used = result.get("tool_used")
            tool_result = result.get("tool_result")
        else:
            try:
                llm_result = await call_real_llm(message, history_dicts)
                if llm_result["type"] == "tool":
                    tool_used = llm_result["tool_name"]
                    history_text = "\n".join(
                        f"{m['role']}:{m['content']}" for m in history_dicts
                    )
                    tool_result = execute_tool(tool_used, message, history_text)
                    try:
                        reply = await synthesize_tool_reply(
                            message, history_dicts, tool_used, tool_result
                        )
                    except Exception as synth_err:
                        logger.warning("工具结果合成失败，使用模板回复: %s", synth_err)
                        reply = format_tool_reply(tool_used, tool_result)
                else:
                    reply = llm_result["content"]
            except Exception as e:
                reason = _format_llm_error(e)
                logger.warning("真实 LLM 调用失败: %s", reason)
                if not _should_fallback_to_mock(e):
                    raise LLMCallError(_user_friendly_llm_error(e)) from e
                result = mock_process(message, history_dicts)
                reply = result["reply"] + f"（API 临时不可用：{reason}，已自动降级为 Mock 模式）"
                tool_used = result.get("tool_used")
                tool_result = result.get("tool_result")

        # 【节点 6】工具结果写入 tool 角色历史
        if tool_used and tool_result:
            session_store.append_message(
                sid,
                "tool",
                f"[{tool_used}] {tool_result}",
            )

        # 【节点 7】assistant 回复写入历史并返回
        session_store.append_message(sid, "assistant", reply)

        return {
            "reply": reply,
            "session_id": sid,
            "tool_used": tool_used,
        }
