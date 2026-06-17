"""
搜索接口

=== 全文搜索方案 ===
我们用 PostgreSQL 内置的全文搜索功能，不需要额外的搜索引擎。

PostgreSQL 全文搜索原理：
1. 把文档内容分词（中文需要 pg_jieba 扩展，或简单用 ilike）
2. 建立索引（tsvector）
3. 查询时匹配关键词（tsquery）

简单版本：用 SQL 的 LIKE/ILIKE 做模糊搜索
    优点：简单，不需要额外配置
    缺点：大数据量时慢（全表扫描）

进阶版本：用 PostgreSQL 的 tsvector + tsquery
    优点：快（有索引），支持相关度排序
    缺点：中文分词需要额外扩展

我们先用简单版本（ILIKE），后面可以升级。
"""

from typing import List

from fastapi import APIRouter, Depends, Query
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select, or_, func

from app.core.deps import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.models.document import Document
from app.schemas.document import DocumentResponse

router = APIRouter()


@router.get("/", response_model=List[DocumentResponse])
async def search_documents(
    q: str = Query(min_length=1, max_length=100, description="搜索关键词"),
    limit: int = Query(default=20, ge=1, le=100, description="返回数量"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    全文搜索文档

    搜索范围：标题、内容、标签
    搜索方式：ILIKE 模糊匹配（不区分大小写）

    用法：
        GET /api/v1/search?q=python&limit=10

    返回：
        匹配的文档列表，按更新时间倒序

    后续优化方向：
        1. 用 PostgreSQL tsvector 实现真正的全文搜索
        2. 加入向量搜索（Embedding + pgvector）
        3. 搜索结果高亮
    """
    search_pattern = f"%{q}%"

    # 在标题、内容中搜索
    statement = (
        select(Document)
        .where(
            Document.user_id == current_user.id,
            or_(
                Document.title.ilike(search_pattern),
                Document.content.ilike(search_pattern),
            ),
        )
        .order_by(Document.updated_at.desc())
        .limit(limit)
    )

    result = await session.exec(statement)
    documents = list(result.all())

    return [DocumentResponse.model_validate(d) for d in documents]
