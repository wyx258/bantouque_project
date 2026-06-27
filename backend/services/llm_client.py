# backend/services/llm_client.py
"""真实 LLM 客户端：OpenAI 兼容接口，支持 tool_calls 与自然语言回复。"""

import json
import logging
from typing import Any

import httpx

from backend.config import settings
from backend.tools.registry import TOOLS

logger = logging.getLogger(__name__)

# 占位符 Key 视为未配置，避免误走真实 LLM 长时间等待
_PLACEHOLDER_KEYS = frozenset({
    "",
    "your-api-key-here",
    "sk-your-deepseek-key-here",
    "sk-xxx",
    "changeme",
    "placeholder",
})

SYSTEM_PROMPT = """你是内部员工使用的 AI 助手，请用简洁自然的中文回答。
当用户询问当前时间、今天日期、星期几时，请调用 time 工具获取准确时间后再回答。
当用户需要数学计算时，请调用 calc 工具。
其他问题（如明天几号、闲聊、知识问答）可直接回答；若需要知道今天日期，可先调用 time 工具再推算。
回答时直接给出结论，不要输出 [TOOL:xxx] 文本标记。"""

# 真实 LLM 请求超时：连接 5s，整体 30s
_LLM_TIMEOUT = httpx.Timeout(30.0, connect=5.0)

# OpenAI 兼容 tools 描述
LLM_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "time",
            "description": TOOLS["time"]["description"],
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calc",
            "description": TOOLS["calc"]["description"],
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "数学表达式或自然语言计算描述",
                    },
                },
            },
        },
    },
]


def _is_valid_api_key(key: str) -> bool:
    """排除空值与模板占位符，避免无效 Key 触发远程调用。"""
    normalized = key.strip()
    if not normalized:
        return False
    if normalized.lower() in _PLACEHOLDER_KEYS:
        return False
    if normalized.startswith("your-") or normalized.endswith("-here"):
        return False
    return True


def is_llm_available() -> bool:
    """是否应使用真实 LLM：需关闭 Mock 且配置了有效 API Key。"""
    return not settings.mock_mode and _is_valid_api_key(settings.llm_api_key)


def is_effective_mock_mode() -> bool:
    """实际运行时是否走 Mock（含未配置有效 Key 的情况）。"""
    return settings.mock_mode or not is_llm_available()


def get_llm_reason() -> str:
    """返回当前运行模式原因，供健康检查与前端提示。"""
    if settings.mock_mode:
        return "mock_mode_true"
    if not _is_valid_api_key(settings.llm_api_key):
        return "invalid_api_key"
    return "real_llm"


def sanitize_history_for_llm(history: list[dict[str, str]]) -> list[dict[str, str]]:
    """
    将会话历史转为 LLM API 可接受的格式。

    内存 Session 中的 tool 消息不含 tool_call_id，OpenAI/DeepSeek 会拒绝。
    assistant 回复已整合工具结果，发送历史时跳过 tool 角色即可。
    """
    sanitized: list[dict[str, str]] = []
    for msg in history:
        role = msg.get("role", "")
        content = msg.get("content", "")
        if role == "tool":
            continue
        if role in ("user", "assistant") and content:
            sanitized.append({"role": role, "content": content})
    return sanitized


async def _post_chat_completion(
    messages: list[dict[str, str]],
    *,
    tools: list[dict[str, Any]] | None = None,
    temperature: float = 0.3,
) -> str:
    """调用 OpenAI 兼容 chat/completions，返回 assistant 文本内容。"""
    if not _is_valid_api_key(settings.llm_api_key):
        raise ValueError("未配置有效的 LLM_API_KEY")

    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key.strip()}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": temperature,
    }
    if tools is not None:
        payload["tools"] = tools

    async with httpx.AsyncClient(timeout=_LLM_TIMEOUT) as client:
        response = await client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()

    choice = data["choices"][0]["message"]
    return (choice.get("content") or "").strip()


async def call_real_llm(message: str, history: list[dict[str, str]]) -> dict[str, Any]:
    """
    调用真实 LLM（OpenAI / DeepSeek 等兼容接口）。
    解析 tool_calls 或 [TOOL:xxx] 标记；失败时抛出异常供上层降级。
    """
    if not _is_valid_api_key(settings.llm_api_key):
        raise ValueError("未配置有效的 LLM_API_KEY")

    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for msg in sanitize_history_for_llm(history):
        messages.append(msg)
    messages.append({"role": "user", "content": message})

    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key.strip()}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": 0.3,
        "tools": LLM_TOOLS,
    }

    async with httpx.AsyncClient(timeout=_LLM_TIMEOUT) as client:
        response = await client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()

    choice = data["choices"][0]["message"]
    content = (choice.get("content") or "").strip()

    tool_calls = choice.get("tool_calls")
    if tool_calls:
        fn_name = tool_calls[0].get("function", {}).get("name", "")
        if fn_name in ("time", "calc"):
            return {"type": "tool", "tool_name": fn_name, "raw": fn_name}

    if content.startswith("[TOOL:") and content.endswith("]"):
        tool_name = content[6:-1].strip()
        return {"type": "tool", "tool_name": tool_name, "raw": content}

    return {"type": "text", "content": content}


async def synthesize_tool_reply(
    message: str,
    history: list[dict[str, str]],
    tool_name: str,
    tool_result: dict[str, Any],
) -> str:
    """工具执行后，由大模型将结构化结果整理为自然语言回复。"""
    synthesis_prompt = (
        f"用户问题：{message}\n"
        f"工具名称：{tool_name}\n"
        f"工具返回：{json.dumps(tool_result, ensure_ascii=False)}\n\n"
        "请根据工具返回的数据，用简洁自然的中文直接回答用户。"
        "若涉及相对日期（如明天、后天），请基于工具中的当前日期推算。"
        "不要提及工具或 Mock。"
    )
    messages: list[dict[str, str]] = [
        {
            "role": "system",
            "content": "你是内部员工助手，负责把工具数据整理成清晰的中文回复。",
        },
    ]
    for msg in sanitize_history_for_llm(history):
        messages.append(msg)
    messages.append({"role": "user", "content": synthesis_prompt})
    return await _post_chat_completion(messages, temperature=0.5)
