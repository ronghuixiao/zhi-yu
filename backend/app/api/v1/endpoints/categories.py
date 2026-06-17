"""
分类浏览接口

让用户像浏览网页一样浏览自己的知识库。
按分类（如 "技术/后端/Redis"）组织文档。
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select

from app.core.deps import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.models.document import Document, Category
from app.schemas.document import DocumentResponse

router = APIRouter()


@router.get("/", response_model=List[dict])
async def list_categories(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    获取所有分类

    返回用户的分类列表，每个分类包含路径和文档数量。
    前端可以用这个数据展示分类树/分类导航。
    """
    statement = (
        select(Category)
        .where(Category.user_id == current_user.id)
        .order_by(Category.document_count.desc())
    )
    result = await session.exec(statement)
    categories = list(result.all())

    return [
        {
            "path": cat.path,
            "document_count": cat.document_count,
            "description": cat.description,
        }
        for cat in categories
    ]


@router.get("/{category_path:path}/documents", response_model=List[DocumentResponse])
async def list_documents_by_category(
    category_path: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    获取某个分类下的所有文档

    用法：GET /api/v1/categories/技术/后端/Redis/documents
    """
    statement = (
        select(Document)
        .where(
            Document.user_id == current_user.id,
            Document.category == category_path,
        )
        .order_by(Document.updated_at.desc())
    )
    result = await session.exec(statement)
    documents = list(result.all())

    return [DocumentResponse.model_validate(d) for d in documents]
