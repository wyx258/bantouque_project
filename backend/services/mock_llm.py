# backend/services/mock_llm.py
"""Mock LLM：正则意图识别 + 普通对话模板，无需真实 API Key。"""

import re
from typing import Any

from backend.tools.registry import (
    detect_tool_intent,
    execute_tool,
    format_tool_reply,
)


def _build_history_text(history: list[dict[str, str]]) -> str:
    """将会话历史转为可读文本，供工具续算提取使用。"""
    lines = []
    for msg in history:
        role = msg.get("role", "")
        content = msg.get("content", "")
        if role == "user":
            lines.append(f"用户：{content}")
        elif role == "assistant":
            lines.append(f"助手：{content}")
        elif role == "tool":
            lines.append(f"工具：{content}")
    return "\n".join(lines)


def _handle_general_chat(message: str, history: list[dict[str, str]]) -> str:
    """Mock 普通对话：支持问候、能力介绍、多轮追问。"""
    text = message.strip()

    # 追问上一轮内容（刚才/上次/上面说的）
    if re.search(r"(刚才|之前|上次|上面|说的)", text):
        last_assistant = ""
        for msg in reversed(history):
            if msg.get("role") == "assistant":
                last_assistant = msg.get("content", "")
                break
        if last_assistant:
            return (
                f"根据我们之前的对话，我上次回复是：「{last_assistant}」。"
                f"如需进一步操作，可以直接告诉我。"
            )
        return "我们还没有太多对话历史，你可以先问我问题或让我帮你计算、查时间。"

    # 问候
    if re.search(r"^(你好|您好|hi|hello)", text, re.IGNORECASE):
        return (
            "你好！我是内部 AI 助手（Mock 模式）。"
            "我可以和你多轮对话，也能自动帮你查询当前时间或做数学计算。"
            "试试问我「现在几点」或「计算 100+200」。"
        )

    # 能力介绍
    if re.search(r"(你能做什么|你会什么|有什么功能|帮助)", text):
        return (
            "当前 MVP 支持：\n"
            "1. 多轮自然语言对话（会记住上下文）\n"
            "2. 自动查询当前时间（如：现在几点）\n"
            "3. 自动数学计算（如：计算 123+456，或追问「再乘以2」）\n"
            "工具调用由系统自动判断触发，无需手动点击。"
        )

    # 默认回复，体现上下文感知
    turn_count = sum(1 for m in history if m.get("role") == "user")
    return (
        f"收到你的消息：「{text}」。"
        f"（Mock 模式，当前会话已有 {turn_count} 轮用户消息。）"
        f"如需查时间可说「现在几点」，如需计算可说「计算 10+20」。"
    )


def mock_process(message: str, history: list[dict[str, str]]) -> dict[str, Any]:
    """
    Mock LLM 主流程：
    1. 意图识别 → 2. 工具调用（如需）→ 3. 组装自然语言回复
    """
    tool_name = detect_tool_intent(message)
    history_text = _build_history_text(history)

    if tool_name:
        tool_result = execute_tool(tool_name, message, history_text)
        reply = format_tool_reply(tool_name, tool_result)
        return {
            "reply": reply,
            "tool_used": tool_name,
            "tool_result": tool_result,
        }

    reply = _handle_general_chat(message, history)
    return {
        "reply": reply,
        "tool_used": None,
        "tool_result": None,
    }
