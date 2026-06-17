"""
AI 对话接口

=== 这个文件做什么？ ===
提供 AI 对话的 API 接口。
前端通过这些接口和 AI 精灵交互。

=== 接口列表 ===
POST /api/v1/chat              → 发送消息（普通响应）
POST /api/v1/chat/stream       → 发送消息（流式响应，SSE）
GET  /api/v1/chat/conversations → 对话列表
GET  /api/v1/chat/conversations/{id}/messages → 对话历史

=== SSE（Server-Sent Events）是什么？ ===
一种让服务器持续向客户端推送数据的技术。
和 WebSocket 的区别：
- SSE：单向（服务器→客户端），基于 HTTP，简单
- WebSocket：双向，需要单独的连接协议，复杂

对于 AI 对话场景，SSE 足够了（只有服务器需要推数据给客户端）。

=== FastAPI 中实现 SSE ===
用 StreamingResponse 返回流式数据：
- 设置 Content-Type 为 text/event-stream
- 持续 yield 数据块
- 前端用 EventSource 或 fetch 接收
"""

import json
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select

from app.core.deps import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.models.conversation import Conversation, Message
from app.schemas.chat import (
    ChatRequest, ChatResponse, ConversationResponse, MessageResponse
)
from app.sdk.agent import KnowledgeAgent

router = APIRouter()


@router.post("/", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    普通对话（非流式）

    发送一条消息，等待 AI 完整回复后返回。
    适用于不需要实时显示的场景。

    请求：
        {
            "message": "帮我总结一下 FastAPI 的特点",
            "conversation_id": "可选，不传则创建新对话"
        }

    响应：
        {
            "content": "FastAPI 有以下特点：...",
            "conversation_id": "xxx",
            "model": "claude-haiku-4-5-20251001",
            "input_tokens": 150,
            "output_tokens": 80
        }
    """
    # 创建 Agent 实例
    agent = KnowledgeAgent(current_user, session)

    # 获取或创建对话
    conversation_id = body.conversation_id
    if not conversation_id:
        conversation = await agent.create_conversation()
        conversation_id = conversation.id

    # 调用 Agent 对话
    result = await agent.chat(body.message, conversation_id)

    # 更新对话的最后修改时间
    from datetime import datetime
    statement = select(Conversation).where(Conversation.id == conversation_id)
    conv_result = await session.exec(statement)
    conversation = conv_result.first()
    if conversation:
        conversation.updated_at = datetime.utcnow()

    return ChatResponse(
        content=result["content"],
        conversation_id=conversation_id,
        model=result["model"],
        input_tokens=result["input_tokens"],
        output_tokens=result["output_tokens"],
    )


@router.post("/stream")
async def chat_stream(
    body: ChatRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    流式对话

    发送一条消息，实时返回 AI 的回复（打字效果）。

    技术实现：
    1. 使用 StreamingResponse 返回 SSE 数据
    2. 每个数据块格式：data: {"type":"text","content":"你"}\n\n
    3. 结束信号：data: {"type":"done"}\n\n

    前端接收方式：
        const eventSource = new EventSource('/api/v1/chat/stream');
        eventSource.onmessage = (event) => {
            const data = JSON.parse(event.data);
            if (data.type === 'text') {
                // 追加文字到界面
            } else if (data.type === 'done') {
                // 对话结束
            }
        };

    或者用 fetch + ReadableStream：
        const response = await fetch('/api/v1/chat/stream', { method: 'POST', body: ... });
        const reader = response.body.getReader();
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            // 处理数据
        }
    """
    agent = KnowledgeAgent(current_user, session)

    conversation_id = body.conversation_id
    if not conversation_id:
        conversation = await agent.create_conversation()
        conversation_id = conversation.id

    async def event_generator():
        """
        SSE 事件生成器

        持续 yield 格式化的 SSE 数据。
        FastAPI 的 StreamingResponse 会把这些数据推送给客户端。
        """
        async for chunk in agent.stream_chat(body.message, conversation_id):
            if chunk["type"] == "text":
                # SSE 格式：data: <json>\n\n
                data = json.dumps({"type": "text", "content": chunk["content"]}, ensure_ascii=False)
                yield f"data: {data}\n\n"
            elif chunk["type"] == "done":
                data = json.dumps({
                    "type": "done",
                    "conversation_id": conversation_id,
                    "model": chunk["model"],
                    "input_tokens": chunk["input_tokens"],
                    "output_tokens": chunk["output_tokens"],
                }, ensure_ascii=False)
                yield f"data: {data}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",       # 不缓存
            "Connection": "keep-alive",         # 保持连接
            "X-Accel-Buffering": "no",          # 禁用 Nginx 缓冲
        },
    )


@router.get("/conversations", response_model=List[ConversationResponse])
async def list_conversations(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    获取对话列表

    返回当前用户的所有对话，按最后更新时间倒序。
    """
    statement = (
        select(Conversation)
        .where(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
    )
    result = await session.exec(statement)
    conversations = list(result.all())

    return [ConversationResponse.model_validate(c) for c in conversations]


@router.get("/conversations/{conversation_id}/messages", response_model=List[MessageResponse])
async def list_messages(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    获取对话的消息历史

    返回指定对话的所有消息，按时间正序。
    """
    # 先验证对话属于当前用户
    statement = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.user_id == current_user.id,
    )
    result = await session.exec(statement)
    if not result.first():
        raise HTTPException(status_code=404, detail="对话不存在")

    # 获取消息
    statement = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc())
    )
    result = await session.exec(statement)
    messages = list(result.all())

    return [MessageResponse.model_validate(m) for m in messages]
