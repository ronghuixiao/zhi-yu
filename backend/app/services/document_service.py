"""
文档业务逻辑层

=== 为什么需要 Service 层？ ===
路由层（endpoints）只负责：接收请求 → 调用 Service → 返回响应
Service 层负责：具体的业务逻辑（查询、过滤、排序等）

这样做的好处：
1. 代码复用：多个接口可以用同一个 Service 方法
2. 可测试：Service 可以单独测试，不需要启动 Web 服务
3. 关注点分离：路由管 HTTP，Service 管业务

=== 这个文件做什么？ ===
提供文档的 CRUD（创建、读取、更新、删除）操作。
路由层调用这些方法，不需要直接操作数据库。
"""

from typing import Optional, List
from datetime import datetime

from sqlmodel import select, func, or_
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.document import Document
from app.schemas.document import DocumentCreate, DocumentUpdate


class DocumentService:
    """
    文档服务类

    把所有文档相关的业务逻辑封装在这个类中。
    每个方法对应一个具体的业务操作。
    """

    def __init__(self, session: AsyncSession):
        """
        初始化：传入数据库会话

        为什么不在方法里创建会话？
        因为多个操作需要在同一个会话中执行（保证事务一致性）
        """
        self.session = session

    async def create_document(self, user_id: str, data: DocumentCreate) -> Document:
        """
        创建文档

        流程：
        1. 如果没填摘要，自动从内容中截取前 200 个字符
        2. 创建文档对象
        3. 保存到数据库
        """
        # 自动生成摘要
        summary = data.summary
        if not summary and data.content:
            summary = data.content[:200].replace("\n", " ").strip()

        document = Document(
            user_id=user_id,
            title=data.title,
            content=data.content,
            doc_type=data.doc_type,
            category=data.category or "未分类",
            tags=data.tags,
            is_public=data.is_public,
            summary=summary,
        )

        self.session.add(document)
        await self.session.flush()
        return document

    async def get_document(self, document_id: str, user_id: str) -> Optional[Document]:
        """
        获取单个文档

        安全考虑：只能获取自己的文档（通过 user_id 过滤）
        """
        statement = select(Document).where(
            Document.id == document_id,
            Document.user_id == user_id,
        )
        result = await self.session.exec(statement)
        return result.first()

    async def list_documents(
        self,
        user_id: str,
        page: int = 1,
        page_size: int = 20,
        doc_type: Optional[str] = None,
        tag: Optional[str] = None,
        search: Optional[str] = None,
    ) -> tuple[List[Document], int]:
        """
        获取文档列表（分页 + 过滤）

        参数：
            user_id: 用户 ID
            page: 页码（从 1 开始）
            page_size: 每页数量
            doc_type: 按类型过滤
            tag: 按标签过滤
            search: 按关键词搜索（标题和内容）

        返回：
            (文档列表, 总数量)

        分页原理：
            SELECT * FROM documents
            WHERE user_id = 'xxx'
            ORDER BY created_at DESC
            LIMIT 20 OFFSET 0    ← 第 1 页
            LIMIT 20 OFFSET 20   ← 第 2 页
            LIMIT 20 OFFSET 40   ← 第 3 页

            OFFSET = (page - 1) * page_size
        """
        # 构建查询条件
        conditions = [Document.user_id == user_id]

        if doc_type:
            conditions.append(Document.doc_type == doc_type)

        if tag:
            # JSON 数组包含查询：tags 字段包含指定标签
            # @> 是 PostgreSQL 的 JSON 包含操作符
            conditions.append(Document.tags.contains([tag]))

        if search:
            # 模糊搜索：标题或内容包含关键词
            # ilike: 不区分大小写的 LIKE
            search_pattern = f"%{search}%"
            conditions.append(
                or_(
                    Document.title.ilike(search_pattern),
                    Document.content.ilike(search_pattern),
                )
            )

        # 查询总数
        count_statement = select(func.count()).select_from(Document).where(*conditions)
        count_result = await self.session.exec(count_statement)
        total = count_result.one()

        # 查询列表
        offset = (page - 1) * page_size
        statement = (
            select(Document)
            .where(*conditions)
            .order_by(Document.updated_at.desc())
            .limit(page_size)
            .offset(offset)
        )
        result = await self.session.exec(statement)
        documents = list(result.all())

        return documents, total

    async def update_document(
        self, document_id: str, user_id: str, data: DocumentUpdate
    ) -> Optional[Document]:
        """
        更新文档

        只更新传入的字段，没传的字段保持不变。
        """
        document = await self.get_document(document_id, user_id)
        if not document:
            return None

        # 只更新非 None 的字段
        update_data = data.model_dump(exclude_unset=True)
        # exclude_unset=True: 只包含客户端实际传入的字段
        # 如果客户端传 {"title": "新标题"}，则只更新 title

        for key, value in update_data.items():
            setattr(document, key, value)

        document.updated_at = datetime.utcnow()
        await self.session.flush()
        return document

    async def delete_document(self, document_id: str, user_id: str) -> bool:
        """
        删除文档

        返回：True 表示删除成功，False 表示文档不存在
        """
        document = await self.get_document(document_id, user_id)
        if not document:
            return False

        await self.session.delete(document)
        await self.session.flush()
        return True
