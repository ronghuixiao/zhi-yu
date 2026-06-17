"""
文档管理接口 — CRUD 操作

=== RESTful 设计 ===
POST   /api/v1/documents          → 创建文档
GET    /api/v1/documents          → 文档列表（分页、过滤）
GET    /api/v1/documents/{id}     → 文档详情
PUT    /api/v1/documents/{id}     → 更新文档
DELETE /api/v1/documents/{id}     → 删除文档

=== 分页查询参数 ===
GET /api/v1/documents?page=1&page_size=20&doc_type=note&tag=python&search=fastapi

- page: 页码（默认 1）
- page_size: 每页数量（默认 20，最大 100）
- doc_type: 按类型过滤
- tag: 按标签过滤
- search: 关键词搜索
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.deps import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.schemas.document import (
    DocumentCreate, DocumentUpdate, DocumentResponse, DocumentListResponse
)
from app.services.document_service import DocumentService

router = APIRouter()


@router.post("/", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def create_document(
    body: DocumentCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    创建文档

    保存时自动：
    1. AI 自动分类（如果没指定分类）
    2. 生成 embedding 向量（用于语义搜索）
    3. 更新分类统计
    """
    service = DocumentService(session)
    document = await service.create_document(current_user.id, body)

    # 自动分类 + 向量化（异步执行，不阻塞响应）
    try:
        from app.sdk.agent import KnowledgeAgent
        agent = KnowledgeAgent(current_user, session)
        await agent.save_document_with_embedding(document, auto_classify=True)
    except Exception as e:
        # 分类/向量化失败不影响文档保存
        print(f"[Documents] 自动分类/向量化失败: {e}")

    return DocumentResponse.model_validate(document)


@router.get("/", response_model=DocumentListResponse)
async def list_documents(
    page: int = Query(default=1, ge=1, description="页码"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页数量"),
    doc_type: Optional[str] = Query(default=None, description="按类型过滤"),
    tag: Optional[str] = Query(default=None, description="按标签过滤"),
    search: Optional[str] = Query(default=None, description="关键词搜索"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    文档列表

    支持分页、按类型过滤、按标签过滤、关键词搜索
    """
    service = DocumentService(session)
    documents, total = await service.list_documents(
        user_id=current_user.id,
        page=page,
        page_size=page_size,
        doc_type=doc_type,
        tag=tag,
        search=search,
    )

    return DocumentListResponse(
        items=[DocumentResponse.model_validate(d) for d in documents],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    获取文档详情

    同时会增加阅读次数
    """
    service = DocumentService(session)
    document = await service.get_document(document_id, current_user.id)

    if not document:
        raise HTTPException(status_code=404, detail="文档不存在")

    # 增加阅读次数
    document.view_count += 1
    await session.flush()

    return DocumentResponse.model_validate(document)


@router.put("/{document_id}", response_model=DocumentResponse)
async def update_document(
    document_id: str,
    body: DocumentUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    更新文档

    只传需要修改的字段即可
    """
    service = DocumentService(session)
    document = await service.update_document(document_id, current_user.id, body)

    if not document:
        raise HTTPException(status_code=404, detail="文档不存在")

    return DocumentResponse.model_validate(document)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    删除文档

    204 No Content: 删除成功，没有响应体
    """
    service = DocumentService(session)
    deleted = await service.delete_document(document_id, current_user.id)

    if not deleted:
        raise HTTPException(status_code=404, detail="文档不存在")
