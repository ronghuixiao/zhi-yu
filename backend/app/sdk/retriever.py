"""
文档检索模块（改进版 — 混合检索 + 重排序）

=== 改进内容 ===
1. 向量检索：用 embedding 做语义搜索（理解意思）
2. 关键词检索：用 SQL 的 ILIKE 做精确匹配（找关键词）
3. 混合合并：两种结果合并去重
4. 重排序：用交叉编码器或 LLM 对结果重新排序

=== 为什么需要混合检索？ ===
单独用一种方法都有盲区：

向量检索的优势：
- "缓存策略" 能匹配到 "Redis 的过期机制"（语义相关）
- 理解意思，不只是匹配关键词

向量检索的劣势：
- 专有名词可能匹配不准（"FastAPI" 可能匹配到 "Flask"）
- 短查询效果不如长查询

关键词检索的优势：
- 精确匹配，"Redis" 一定找到包含 "Redis" 的文档
- 快，有数据库索引

关键词检索的劣势：
- "缓存" 找不到 "过期机制"（没有语义理解）

混合检索 = 两者取长补短。

=== 重排序（Reranking）===
两种检索的结果合并后，可能有重复或排序不准。
重排序的目的是用更精细的方法重新排列结果。

方案：
1. 简单方案：用原始分数加权合并（我们用这个）
2. 进阶方案：用交叉编码器（Cross-Encoder）重新打分
3. LLM 方案：让 LLM 判断哪个结果最相关

=== 面试考点 ===
Q: RAG 中检索阶段的优化方法有哪些？
A: 1. 混合检索（向量+关键词）
   2. 查询改写（Query Rewriting）：把用户问题改写成更适合搜索的形式
   3. 重排序（Reranking）：对检索结果重新排序
   4. 分块策略（Chunking）：文档怎么切分影响检索效果
   5. 元数据过滤：先按分类/标签过滤，再做向量搜索
"""

from typing import List, Optional
from datetime import datetime

from sqlmodel import select, or_
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.document import Document
from app.sdk.embedding import (
    embedding_client, cosine_similarity,
    bytes_to_float_list, float_list_to_bytes,
)


class DocumentRetriever:
    """
    文档检索器（支持混合检索）

    检索流程：
    1. 并行执行向量检索和关键词检索
    2. 合并结果，去重
    3. 重排序（加权分数）
    4. 返回 Top-K
    """

    def __init__(self, user_id: str, session: AsyncSession):
        self.user_id = user_id
        self.session = session

    async def _keyword_search(
        self, query: str, limit: int = 10
    ) -> List[tuple[Document, float]]:
        """
        关键词检索

        用 SQL 的 ILIKE 在标题和内容中搜索。
        返回 (文档, 相关性分数) 的列表。
        分数计算：标题匹配 > 内容匹配
        """
        search_pattern = f"%{query}%"

        statement = (
            select(Document)
            .where(
                Document.user_id == self.user_id,
                or_(
                    Document.title.ilike(search_pattern),
                    Document.content.ilike(search_pattern),
                ),
            )
            .order_by(Document.updated_at.desc())
            .limit(limit)
        )

        result = await self.session.exec(statement)
        documents = list(result.all())

        # 计算关键词相关性分数
        scored = []
        for doc in documents:
            score = 0.0
            query_lower = query.lower()

            # 标题匹配权重更高
            if query_lower in doc.title.lower():
                score += 0.6

            # 内容匹配
            if query_lower in doc.content.lower():
                score += 0.4

            # 标签匹配
            if any(query_lower in tag.lower() for tag in doc.tags):
                score += 0.3

            # 分类匹配
            if query_lower in (doc.category or "").lower():
                score += 0.2

            scored.append((doc, min(score, 1.0)))

        return scored

    async def _vector_search(
        self, query: str, limit: int = 10
    ) -> List[tuple[Document, float]]:
        """
        向量检索

        1. 把查询文本转成向量
        2. 遍历所有文档的向量，计算余弦相似度
        3. 返回最相似的 Top-K

        === 性能说明 ===
        当前实现是暴力搜索（遍历所有文档），适合几千篇文档的规模。
        如果文档量到了几万、几十万，需要升级：
        1. pgvector 的 IVFFlat/HNSW 索引
        2. 专门的向量数据库（Milvus、Qdrant）

        但对于个人知识库（通常几千篇），暴力搜索完全够用。
        """
        # 获取查询的 embedding
        query_embedding = await embedding_client.get_embedding(query)

        # 如果查询向量是零向量（没有 API Key），跳过向量搜索
        if all(v == 0.0 for v in query_embedding):
            return []

        # 获取该用户所有有 embedding 的文档
        statement = select(Document).where(
            Document.user_id == self.user_id,
            Document.embedding.isnot(None),
        )
        result = await self.session.exec(statement)
        documents = list(result.all())

        # 计算每个文档和查询的相似度
        scored = []
        for doc in documents:
            doc_embedding = bytes_to_float_list(doc.embedding)
            similarity = cosine_similarity(query_embedding, doc_embedding)
            if similarity > 0.3:  # 过滤掉太不相关的
                scored.append((doc, similarity))

        # 按相似度排序
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:limit]

    async def hybrid_search(
        self,
        query: str,
        limit: int = 10,
        doc_type: Optional[str] = None,
        category: Optional[str] = None,
    ) -> List[Document]:
        """
        混合检索（核心方法）

        流程：
        1. 并行执行向量检索和关键词检索
        2. 合并结果（同一文档取较高分数）
        3. 加权重排序
        4. 过滤（类型、分类）
        5. 返回 Top-K

        分数权重：
        - 向量分数 × 0.6（语义相关性更重要）
        - 关键词分数 × 0.4（精确匹配作为补充）
        """
        import asyncio

        # 并行执行两种检索
        keyword_results, vector_results = await asyncio.gather(
            self._keyword_search(query, limit=limit * 2),
            self._vector_search(query, limit=limit * 2),
        )

        # 合并结果：用 doc.id 作为 key，取较高分数
        merged: dict[str, tuple[Document, float]] = {}

        for doc, score in keyword_results:
            merged[doc.id] = (doc, score * 0.4)  # 关键词权重 0.4

        for doc, score in vector_results:
            if doc.id in merged:
                # 两种检索都找到了，加权合并
                existing_score = merged[doc.id][1]
                merged[doc.id] = (doc, existing_score + score * 0.6)
            else:
                merged[doc.id] = (doc, score * 0.6)

        # 按总分排序
        results = sorted(merged.values(), key=lambda x: x[1], reverse=True)

        # 应用过滤
        filtered = []
        for doc, score in results:
            if doc_type and doc.doc_type != doc_type:
                continue
            if category and (doc.category or "") != category:
                continue
            filtered.append(doc)

        return filtered[:limit]

    async def build_context(
        self,
        query: str,
        max_length: int = 4000,
        limit: int = 5,
    ) -> str:
        """
        构建文档上下文（供 Agent 使用）

        检索相关文档并拼接成上下文文本。
        """
        documents = await self.hybrid_search(query, limit=limit)

        if not documents:
            return ""

        lines = ["以下是从知识库中找到的相关文档：\n"]
        current_length = len(lines[0])

        for i, doc in enumerate(documents, 1):
            tags_str = ", ".join(doc.tags) if doc.tags else "无"
            header = f"=== 文档{i}: {doc.title} ==="
            meta = f"类型: {doc.doc_type} | 分类: {doc.category or '未分类'} | 标签: {tags_str}"

            content = doc.content[:2000]
            if len(doc.content) > 2000:
                content += "...（内容已截取）"

            block = f"{header}\n{meta}\n内容: {content}\n"

            if current_length + len(block) > max_length:
                break

            lines.append(block)
            current_length += len(block)

        return "\n".join(lines)
