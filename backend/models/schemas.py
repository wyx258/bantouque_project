# backend/models/schemas.py
"""API 请求/响应与会话消息数据模型。"""

from typing import Literal, Optional

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    """单条会话消息。"""

    role: Literal["user", "assistant", "tool"] = Field(
        ...,
        description="消息角色：user 用户 / assistant 助手 / tool 工具结果",
    )
    content: str = Field(..., description="消息正文")


class ChatRequest(BaseModel):
    """聊天接口请求体。"""

    message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="用户消息，长度 1~2000 字符",
    )
    session_id: Optional[str] = Field(
        None,
        description="会话 ID，首轮可不传，由服务端生成",
    )


class ChatResponse(BaseModel):
    """聊天接口响应体。"""

    reply: str = Field(..., description="助手最终回复（已整合工具结果）")
    session_id: str = Field(..., description="会话 ID，后续请求需回传")
    tool_used: Optional[str] = Field(
        None,
        description="本次调用的工具名：time / calc，无工具时为 null",
    )


class HealthResponse(BaseModel):
    """健康检查响应体。"""

    status: str = Field(..., description="服务状态，固定 ok")
    mock_mode: bool = Field(..., description="当前是否为 Mock 模式")
    llm_reason: Optional[str] = Field(
        None,
        description="运行模式原因：mock_mode_true / invalid_api_key / real_llm",
    )
