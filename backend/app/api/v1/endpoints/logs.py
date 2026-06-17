"""
可观测性接口 — 工具调用日志

让用户看到 AI 的完整决策过程：
- 调用了什么工具
- 输入了什么
- 输出了什么
- 耗时多久
- 消耗了多少 Token
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select

from app.core.deps import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.models.memory import ToolCallLog

router = APIRouter()


class ToolCallLogResponse(BaseModel):
    id: str
    conversation_id: Optional[str]
    tool_name: str
    input_data: Optional[str]
    output_data: Optional[str]
    duration_ms: int
    tokens_used: int
    status: str
    error_message: Optional[str]
    created_at: str

    class Config:
        from_attributes = True


@router.get("/", response_model=List[ToolCallLogResponse])
async def list_tool_logs(
    conversation_id: Optional[str] = Query(default=None, description="按对话过滤"),
    tool_name: Optional[str] = Query(default=None, description="按工具名过滤"),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    获取工具调用日志

    可以按对话 ID 或工具名过滤。
    返回最近的调用记录，包含输入、输出、耗时、Token 消耗。

    用途：
    1. 查看 AI 做了什么（为什么给我这个答案？）
    2. 调试问题（为什么 AI 没找到我的文档？）
    3. 成本分析（哪个环节消耗 Token 最多？）
    """
    conditions = [ToolCallLog.user_id == current_user.id]
    if conversation_id:
        conditions.append(ToolCallLog.conversation_id == conversation_id)
    if tool_name:
        conditions.append(ToolCallLog.tool_name == tool_name)

    statement = (
        select(ToolCallLog)
        .where(*conditions)
        .order_by(ToolCallLog.created_at.desc())
        .limit(limit)
    )
    result = await session.exec(statement)
    logs = list(result.all())

    return [
        ToolCallLogResponse(
            id=log.id,
            conversation_id=log.conversation_id,
            tool_name=log.tool_name,
            input_data=log.input_data,
            output_data=log.output_data,
            duration_ms=log.duration_ms,
            tokens_used=log.tokens_used,
            status=log.status,
            error_message=log.error_message,
            created_at=log.created_at.isoformat(),
        )
        for log in logs
    ]


@router.get("/stats", response_model=dict)
async def tool_stats(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    工具调用统计

    返回每个工具的调用次数、平均耗时、总 Token 消耗。
    用于成本分析和性能优化。
    """
    from sqlalchemy import func

    statement = (
        select(
            ToolCallLog.tool_name,
            func.count(ToolCallLog.id).label("count"),
            func.avg(ToolCallLog.duration_ms).label("avg_duration"),
            func.sum(ToolCallLog.tokens_used).label("total_tokens"),
        )
        .where(ToolCallLog.user_id == current_user.id)
        .group_by(ToolCallLog.tool_name)
    )
    result = await session.exec(statement)
    rows = result.all()

    return {
        row.tool_name: {
            "count": row.count,
            "avg_duration_ms": round(row.avg_duration or 0),
            "total_tokens": row.total_tokens or 0,
        }
        for row in rows
    }
