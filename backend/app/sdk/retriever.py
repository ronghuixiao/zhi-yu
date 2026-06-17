"""
文档检索模块

=== 这个文件做什么？ ===
从知识库中检索和用户问题相关的文档。
这是 RAG（Retrieval-Augmented Generation）中的"R"——检索。

=== RAG 工作原理 ===
传统 AI 对话：
    用户问问题 → AI 用自己训练时的知识回答（可能过时、不准确）

RAG 对话：
    用户问问题
        → 先从知识库中检索相关文档
        → 把文档内容作为上下文传给 AI
        → AI 基于这些文档回答（更准确、更个性化）

这样 AI 就能"看到"你的笔记、文章等私人知识。

=== 检索策略 ===
当前方案：关键词匹配
    - 用 SQL 的 ILIKE 在标题和内容中搜索
    - 简单、可靠、不需要额外依赖

进阶方案（后续迭代）：
    - 向量检索：把文档和问题都转成 Embedding 向量
    - 语义搜索：理解意思，不只是匹配关键词
    - 混合检索：关键词 + 向量，两者加权

=== 面试时怎么讲？ ===
"我实现了 RAG 模式中的文档检索模块：
- 当前使用 PostgreSQL 的 ILIKE 做关键词匹配
- 设计了清晰的接口，可以平滑升级到向量检索
- 检索结果会拼接成上下文，注入到 LLM 的 prompt 中"
"""

from typing import List, Optional

from sqlmodel import select, or_
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.document import Document


class DocumentRetriever:
    """
    文档检索器

    负责从用户的知识库中检索相关文档。
    """

    def __init__(self, user_id: str, session: AsyncSession):
        """
        初始化

        参数：
            user_id: 用户 ID（只能检索自己的文档）
            session: 数据库会话
        """
        self.user_id = user_id
        self.session = session

    async def search(
        self,
        query: str,
        limit: int = 5,
        doc_type: Optional[str] = None,
    ) -> List[Document]:
        """
        搜索相关文档

        根据用户的问题，在文档的标题和内容中搜索匹配的内容。

        参数：
            query: 搜索关键词（用户的问题或其中的关键词）
            limit: 最多返回几篇文档
            doc_type: 可选，只搜索特定类型的文档

        返回：
            匹配的文档列表

        搜索逻辑：
            1. 在标题中搜索（标题匹配优先）
            2. 在内容中搜索
            3. 按更新时间排序（最近更新的优先）
            4. 限制返回数量
        """
        conditions = [Document.user_id == self.user_id]

        # 关键词匹配
        search_pattern = f"%{query}%"
        conditions.append(
            or_(
                Document.title.ilike(search_pattern),
                Document.content.ilike(search_pattern),
            )
        )

        # 按类型过滤
        if doc_type:
            conditions.append(Document.doc_type == doc_type)

        statement = (
            select(Document)
            .where(*conditions)
            .order_by(Document.updated_at.desc())
            .limit(limit)
        )

        result = await self.session.exec(statement)
        return list(result.all())

    async def build_context(
        self,
        query: str,
        max_length: int = 4000,
        limit: int = 5,
    ) -> str:
        """
        构建文档上下文

        搜索相关文档，并把它们拼接成一个文本。
        这个文本会作为上下文传给 AI，让 AI 能"看到"你的知识库。

        参数：
            query: 用户的问题
            max_length: 上下文最大长度（避免 Token 超限）
            limit: 最多使用几篇文档

        返回：
            格式化的文档上下文

        示例输出：
            "以下是从知识库中找到的相关文档：

            === 文档1: FastAPI 学习笔记 ===
            类型: note | 标签: python, fastapi
            内容: FastAPI 是一个现代的 Python Web 框架...

            === 文档2: Python 异步编程 ===
            类型: article | 标签: python, async
            内容: 异步编程是一种并发编程方式..."
        """
        documents = await self.search(query, limit=limit)

        if not documents:
            return ""

        # 拼接文档
        lines = ["以下是从知识库中找到的相关文档：\n"]
        current_length = len(lines[0])

        for i, doc in enumerate(documents, 1):
            # 文档头部信息
            tags_str = ", ".join(doc.tags) if doc.tags else "无"
            header = f"=== 文档{i}: {doc.title} ==="
            meta = f"类型: {doc.doc_type} | 标签: {tags_str}"

            # 内容截取（避免单个文档太长）
            content = doc.content[:2000]
            if len(doc.content) > 2000:
                content += "...（内容已截取）"

            block = f"{header}\n{meta}\n内容: {content}\n"

            # 检查长度限制
            if current_length + len(block) > max_length:
                break

            lines.append(block)
            current_length += len(block)

        return "\n".join(lines)
