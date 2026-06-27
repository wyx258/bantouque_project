# backend/tools/time_tool.py
"""时间查询工具：返回本地日期时间与星期。"""

from datetime import datetime
from typing import Any

_WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def get_current_time(_: str = "") -> dict[str, Any]:
    """
    查询当前本地时间。
    返回结构化 dict，display 字段为标准化展示串。
    """
    now = datetime.now()
    datetime_str = now.strftime("%Y-%m-%d %H:%M:%S")
    weekday = _WEEKDAYS[now.weekday()]
    return {
        "success": True,
        "datetime": datetime_str,
        "weekday": weekday,
        "timestamp": int(now.timestamp()),
        "display": f"当前时间：{datetime_str} {weekday}",
    }
