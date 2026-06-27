# backend/tools/registry.py
"""工具注册与路由：意图检测、执行分发、回复格式化。"""

import re
from typing import Any, Callable

from backend.tools.calc_tool import calculate
from backend.tools.time_tool import get_current_time

# 时间工具触发正则
TIME_PATTERNS = [
    r"几点",
    r"现在.*时间",
    r"当前时间",
    r"今天.*几号",
    r"什么日期",
    r"日期",
    r"星期几",
    r"what\s*time",
]

# 计算器触发正则
CALC_PATTERNS = [
    r"计算",
    r"算一下",
    r"等于多少",
    r"加|减|乘|除",
    r"再乘|再加|再减|再除",
    r"[\d]+\s*[+\-*/]\s*[\d]+",
    r"[\d]+(?:加|减|乘|除)[\d]+",
]

ToolHandler = Callable[..., dict[str, Any]]

TOOLS: dict[str, dict[str, Any]] = {
    "time": {
        "name": "time",
        "description": "查询当前本地日期和时间",
        "handler": get_current_time,
    },
    "calc": {
        "name": "calc",
        "description": "执行数学计算",
        "handler": calculate,
    },
}


def _match_patterns(text: str, patterns: list[str]) -> bool:
    """检查文本是否匹配任一正则模式。"""
    for pattern in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False


def detect_tool_intent(message: str) -> str | None:
    """根据用户消息自动判断是否需要调用工具，返回 time / calc 或 None。"""
    text = message.strip()

    if _match_patterns(text, TIME_PATTERNS):
        return "time"

    if _match_patterns(text, CALC_PATTERNS):
        return "calc"

    return None


def _extract_last_calc_result(history_text: str) -> float | None:
    """
    从历史回复中提取最近一次计算结果，用于多轮续算。
    优先匹配「计算结果为」格式。
    """
    patterns = [
        r"计算结果为\s*(-?\d+(?:\.\d+)?)",
        r"结果为\s*(-?\d+(?:\.\d+)?)",
        r"计算结果[是为：:]\s*(-?\d+(?:\.\d+)?)",
        r"=\s*(-?\d+(?:\.\d+)?)",
    ]
    for pattern in patterns:
        matches = re.findall(pattern, history_text)
        if matches:
            try:
                return float(matches[-1])
            except ValueError:
                continue
    return None


def execute_tool(tool_name: str, message: str, history_text: str = "") -> dict[str, Any]:
    """执行工具并返回结构化结果，捕获执行异常。"""
    tool = TOOLS.get(tool_name)
    if not tool:
        return {"success": False, "error": f"未知工具：{tool_name}"}

    handler: ToolHandler = tool["handler"]

    try:
        if tool_name == "calc":
            last_result = _extract_last_calc_result(history_text)
            return handler(message, last_result=last_result)
        return handler(message)
    except Exception as e:
        return {"success": False, "error": f"工具执行异常：{e}"}


def format_tool_reply(tool_name: str, result: dict[str, Any]) -> str:
    """将工具结果格式化为自然语言回复，calc 统一「计算结果为」便于续算提取。"""
    if not result.get("success"):
        return f"抱歉，{result.get('error', '工具执行失败')}"

    if tool_name == "time":
        display = result.get("display") or (
            f"当前时间：{result['datetime']} {result['weekday']}"
        )
        return f"{display}。如需其他帮助，请继续提问。"

    if tool_name == "calc":
        expr = result["expression"]
        val = result["result"]
        return (
            f"计算结果为 {val}（{expr} = {val}）。"
            f"你可以继续追问，例如「再乘以2」。"
        )

    return str(result)
