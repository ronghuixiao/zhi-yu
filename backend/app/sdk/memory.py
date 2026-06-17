"""
记忆管理模块（改进版）

=== 改进内容 ===
1. 去掉 importance 打分——所有记忆权重相同
2. 支持向量检索（语义搜索）
3. 混合检索：向量 + 关键词
"""

from typing import List, Optional
from datetime import datetime
import asyncio

from sqlmodel import select, or_
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.memory import Memory
from app.sdk.embedding import (
    embedding_client, cosine_similarity,
    bytes_to_float_list,
)


class MemoryManager:
    """记忆管理器（所有记忆权重相同）"""

    def __init__(self, user_id: str, session: AsyncSession):
        self.user_id = user_id
        self.session = session

    async def remember(
        self,
        key: str,
        value: str,
        memory_type: str = "fact",
    ) -> Memory:
        """
        保存一条新记忆

        同时生成向量 embedding（异步，不阻塞主流程）
        """
        # 生成 embedding
        embedding = await embedding_client.get_embedding(f"{key}: {value}")
        embedding_bytes = None
        if not all(v == 0.0 for v in embedding):
            from app.sdk.embedding import float_list_to_bytes
            embedding_bytes = float_list_to_bytes(embedding)

        memory = Memory(
            user_id=self.user_id,
            key=key,
            value=value,
            memory_type=memory_type,
            embedding=embedding_bytes,
        )
        self.session.add(memory)
        await self.session.flush()
        return memory

    async def recall(
        self,
        query: str,
        memory_type: Optional[str] = None,
        limit: int = 10,
    ) -> List[Memory]:
        """
        混合检索记忆（向量 + 关键词）

        所有权重相同，通过检索相关性来决定使用哪些。
        """
        # 关键词检索
        keyword_results = await self._keyword_search(query, memory_type, limit * 2)

        # 向量检索
        vector_results = await self._vector_search(query, memory_type, limit * 2)

        # 合并去重
        seen = set()
        merged = []
        for memory in keyword_results + vector_results:
            if memory.id not in seen:
                seen.add(memory.id)
                merged.append(memory)

        return merged[:limit]

    async def _keyword_search(
        self, query: str, memory_type: Optional[str], limit: int
    ) -> List[Memory]:
        conditions = [Memory.user_id == self.user_id]
        search_pattern = f"%{query}%"
        conditions.append(
            or_(Memory.key.ilike(search_pattern), Memory.value.ilike(search_pattern))
        )
        if memory_type:
            conditions.append(Memory.memory_type == memory_type)

        statement = select(Memory).where(*conditions).limit(limit)
        result = await self.session.exec(statement)
        return list(result.all())

    async def _vector_search(
        self, query: str, memory_type: Optional[str], limit: int
    ) -> List[Memory]:
        query_embedding = await embedding_client.get_embedding(query)
        if all(v == 0.0 for v in query_embedding):
            return []

        conditions = [
            Memory.user_id == self.user_id,
            Memory.embedding.isnot(None),
        ]
        if memory_type:
            conditions.append(Memory.memory_type == memory_type)

        statement = select(Memory).where(*conditions)
        result = await self.session.exec(statement)
        memories = list(result.all())

        scored = []
        for memory in memories:
            mem_embedding = bytes_to_float_list(memory.embedding)
            similarity = cosine_similarity(query_embedding, mem_embedding)
            if similarity > 0.3:
                scored.append((memory, similarity))

        scored.sort(key=lambda x: x[1], reverse=True)
        return [m for m, _ in scored[:limit]]

    async def get_context(self, query: str, max_length: int = 2000) -> str:
        """获取记忆上下文（供 Agent 使用）"""
        memories = await self.recall(query, limit=10)

        if not memories:
            return ""

        lines = ["以下是关于这个用户的记忆："]
        current_length = len(lines[0])

        for memory in memories:
            line = f"- [{memory.memory_type}] {memory.key}：{memory.value}"
            if current_length + len(line) > max_length:
                break
            lines.append(line)
            current_length += len(line) + 1

        return "\n".join(lines)

    async def forget(self, memory_id: str) -> bool:
        statement = select(Memory).where(
            Memory.id == memory_id, Memory.user_id == self.user_id
        )
        result = await self.session.exec(statement)
        memory = result.first()
        if not memory:
            return False
        await self.session.delete(memory)
        await self.session.flush()
        return True

    async def list_memories(
        self, memory_type: Optional[str] = None, limit: int = 50
    ) -> List[Memory]:
        conditions = [Memory.user_id == self.user_id]
        if memory_type:
            conditions.append(Memory.memory_type == memory_type)
        statement = (
            select(Memory).where(*conditions).order_by(Memory.created_at.desc()).limit(limit)
        )
        result = await self.session.exec(statement)
        return list(result.all())
