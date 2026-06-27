# backend/tools/calc_tool.py
"""计算器工具：安全四则运算、中文运算符、多轮续算。"""

import re
from typing import Any

# 中文运算符映射
_CHINESE_OPS = {
    "加": "+",
    "加上": "+",
    "减": "-",
    "减去": "-",
    "乘": "*",
    "乘以": "*",
    "除": "/",
    "除以": "/",
}


def _normalize_expression(text: str) -> str:
    """将中文运算符归一化为 +-*/，并去除空白。"""
    expr = text.strip()
    for cn, op in _CHINESE_OPS.items():
        expr = expr.replace(cn, op)
    return re.sub(r"\s+", "", expr)


def _extract_expression(text: str) -> str | None:
    """从自然语言中提取数学表达式。"""
    normalized = _normalize_expression(text)

    match = re.search(
        r"(-?\d+(?:\.\d+)?(?:[+\-*/](?:\d+(?:\.\d+)?))+)",
        normalized,
    )
    if match:
        return match.group(1)

    match = re.search(
        r"(-?\d+(?:\.\d+)?)\s*([+\-*/])\s*(-?\d+(?:\.\d+)?)",
        normalized,
    )
    if match:
        return f"{match.group(1)}{match.group(2)}{match.group(3)}"

    return None


def _safe_eval(expr: str) -> float:
    """
    安全计算：仅允许数字、+-*/.() 及空格，禁止恶意代码注入。
    """
    if not re.fullmatch(r"[\d+\-*/.() ]+", expr):
        raise ValueError("表达式包含非法字符")
    if expr.count("(") != expr.count(")"):
        raise ValueError("括号不匹配")
    if re.search(r"[+\-*/]{2,}", expr.replace(" ", "")):
        raise ValueError("表达式格式错误")
    result = eval(expr, {"__builtins__": {}}, {})  # noqa: S307
    if not isinstance(result, (int, float)):
        raise ValueError("计算结果无效")
    return float(result)


def calculate(text: str, last_result: float | None = None) -> dict[str, Any]:
    """
    解析自然语言或表达式并计算。
    支持续算：当无法提取表达式且 last_result 存在时，匹配「再乘以2」等追问。
    """
    expr = _extract_expression(text)

    if not expr and last_result is not None:
        follow = re.search(
            r"再?\s*([加减乘除]|加上|减去|乘以|除以)?\s*(-?\d+(?:\.\d+)?)",
            text,
        )
        if follow:
            op_word = follow.group(1) or "乘"
            num = follow.group(2)
            op = _CHINESE_OPS.get(op_word, "*")
            base = int(last_result) if last_result == int(last_result) else last_result
            expr = f"{base}{op}{num}"

    if not expr:
        return {
            "success": False,
            "error": "未能从消息中识别出可计算的表达式，请尝试如「计算 123+456」",
        }

    try:
        result = _safe_eval(expr)
        if result == int(result):
            result_str = str(int(result))
        else:
            result_str = str(round(result, 6))
        return {
            "success": True,
            "expression": expr,
            "result": result_str,
        }
    except (ValueError, SyntaxError, ZeroDivisionError) as e:
        return {
            "success": False,
            "error": f"计算失败：{e}",
        }
