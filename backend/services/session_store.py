# backend/services/session_store.py
"""内存会话存储：按 session_id 隔离多轮对话历史。"""

import uuid
from typing import Dict, List, Literal

from backend.models.schemas import ChatMessage

# 进程内会话字典：session_id -> 消息列表
_sessions: Dict[str, List[ChatMessage]] = {}


def create_session() -> str:
    """创建新会话，返回 UUID 格式的 session_id。"""
    session_id = str(uuid.uuid4())
    _sessions[session_id] = []
    return session_id


def get_session(session_id: str) -> List[ChatMessage] | None:
    """获取会话历史；不存在时返回 None。"""
    return _sessions.get(session_id)


def append_message(
    session_id: str,
    role: Literal["user", "assistant", "tool"],
    content: str,
) -> None:
    """向会话追加一条消息；会话不存在时抛出 ValueError。"""
    if session_id not in _sessions:
        raise ValueError(f"会话不存在：{session_id}")
    _sessions[session_id].append(ChatMessage(role=role, content=content))


def trim_history(session_id: str, max_rounds: int = 20) -> None:
    """
    按用户消息轮数截断历史，保留最近 max_rounds 轮。
    每轮包含该 user 消息及其后连续的 assistant/tool 消息。
    """
    if session_id not in _sessions:
        return

    messages = _sessions[session_id]
    user_indices = [i for i, m in enumerate(messages) if m.role == "user"]
    if len(user_indices) <= max_rounds:
        return

    # 保留从第 (总数 - max_rounds) 个 user 消息开始的所有记录
    start_index = user_indices[len(user_indices) - max_rounds]
    _sessions[session_id] = messages[start_index:]
