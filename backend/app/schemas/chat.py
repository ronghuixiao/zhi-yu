"""
对话相关的请求/响应模型
"""

from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """对话请求体"""
    message: str = Field(min_length=1, max_length=10000, description="用户消息")
    conversation_id: Optional[str] = Field(
        default=None,
        description="对话 ID（不传则创建新对话）"
    )


class ChatResponse(BaseModel):
    """对话响应体"""
    content: str = Field(description="AI 回复内容")
    conversation_id: str = Field(description="对话 ID")
    model: Optional[str] = Field(description="使用的模型")
    input_tokens: int = Field(description="输入 Token 数")
    output_tokens: int = Field(description="输出 Token 数")


class ConversationResponse(BaseModel):
    """对话列表项"""
    id: str
    title: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MessageResponse(BaseModel):
    """消息响应体"""
    id: str
    role: str
    content: str
    model_used: Optional[str] = None
    input_tokens: int = 0
    output_tokens: int = 0
    created_at: datetime

    class Config:
        from_attributes = True
