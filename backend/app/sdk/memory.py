"""
记忆管理模块

=== 这个文件做什么？ ===
管理 AI 精灵的长期记忆——让它能"记住"和你相关的事情。

=== 记忆系统的工作流程 ===
1. 对话结束后，AI 从对话中提取关键信息
2. 把这些信息存入 memories 表
3. 下次对话时，根据用户的问题检索相关记忆
4. 把记忆作为上下文传给 AI
5. AI 就能"记住"之前的事情了

=== 记忆检索策略 ===
当前方案：关键词匹配（简单但有效）
- 用户问"我的学习进度" → 检索 key 包含"学习"的记忆
- 用户问"我的目标" → 检索 type="goal" 的记忆

进阶方案（后续迭代）：
- 向量检索：把记忆和问题都转成向量，计算相似度
- 混合检索：关键词 + 向量，两者结合

=== 面试时怎么讲？ ===
"我实现了一个基于关键词的记忆系统：
- 记忆存储在 PostgreSQL 中，有类型和重要程度
- 检索时根据用户问题匹配关键词
- 未来可以升级为向量检索（Embedding + pgvector）"
"""

from typing import List, Optional
from datetime import datetime

from sqlmodel import select, or_
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.memory import Memory


class MemoryManager:
    """
    记忆管理器

    负责记忆的增删改查和上下文构建。
    """

    def __init__(self, user_id: str, session: AsyncSession):
        """
        初始化

        参数：
            user_id: 用户 ID（每个用户的记忆是隔离的）
            session: 数据库会话
        """
        self.user_id = user_id
        self.session = session

    async def remember(
        self,
        key: str,
        value: str,
        memory_type: str = "fact",
        importance: int = 3,
    ) -> Memory:
        """
        保存一条新记忆

        参数：
            key: 关键词（用于检索）
            value: 记忆内容
            memory_type: 类型（fact/preference/summary/goal）
            importance: 重要程度（1-5）

        用途：
            1. 用户主动告诉 AI 某件事
            2. AI 从对话中自动提取
            3. 系统自动记录（如学习进度）
        """
        memory = Memory(
            user_id=self.user_id,
            key=key,
            value=value,
            memory_type=memory_type,
            importance=importance,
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
        检索相关记忆

        根据查询关键词，在记忆中搜索匹配的内容。
        优先返回重要程度高的记忆。

        参数：
            query: 查询关键词
            memory_type: 可选，按类型过滤
            limit: 最多返回几条

        返回：
            匹配的记忆列表，按重要程度倒序

        检索逻辑：
            1. 在 key（关键词）和 value（内容）中搜索
            2. 可选：按类型过滤
            3. 按重要程度排序（重要的排前面）
            4. 限制返回数量
        """
        conditions = [Memory.user_id == self.user_id]

        # 关键词匹配
        search_pattern = f"%{query}%"
        conditions.append(
            or_(
                Memory.key.ilike(search_pattern),
                Memory.value.ilike(search_pattern),
            )
        )

        # 按类型过滤
        if memory_type:
            conditions.append(Memory.memory_type == memory_type)

        statement = (
            select(Memory)
            .where(*conditions)
            .order_by(Memory.importance.desc())
            .limit(limit)
        )

        result = await self.session.exec(statement)
        memories = list(result.all())

        # 更新最后使用时间
        for memory in memories:
            memory.last_used_at = datetime.utcnow()

        await self.session.flush()
        return memories

    async def get_context(self, query: str, max_length: int = 2000) -> str:
        """
        获取记忆上下文

        把检索到的记忆拼接成一个文本，作为 AI 的上下文。
        这是 RAG 中"增强"的核心——把相关信息注入到 AI 的输入中。

        参数：
            query: 用户的问题
            max_length: 上下文最大长度（避免 Token 超限）

        返回：
            格式化的记忆文本

        示例输出：
            "以下是关于这个用户的记忆：
            - [fact/重要性3] 学习方向：用户正在学习 FastAPI
            - [goal/重要性5] 职业目标：3个月内找到后端开发工作
            - [preference/重要性2] 学习习惯：每天早上学习1小时"
        """
        memories = await self.recall(query, limit=10)

        if not memories:
            return ""

        # 拼接记忆
        lines = ["以下是关于这个用户的记忆（按重要程度排序）："]
        current_length = len(lines[0])

        for memory in memories:
            line = f"- [{memory.memory_type}/重要性{memory.importance}] {memory.key}：{memory.value}"

            # 检查长度限制
            if current_length + len(line) > max_length:
                break

            lines.append(line)
            current_length += len(line) + 1  # +1 换行符

        return "\n".join(lines)

    async def forget(self, memory_id: str) -> bool:
        """
        删除一条记忆

        用途：
        1. 用户主动删除过时的记忆
        2. 系统清理低价值记忆
        """
        statement = select(Memory).where(
            Memory.id == memory_id,
            Memory.user_id == self.user_id,
        )
        result = await self.session.exec(statement)
        memory = result.first()

        if not memory:
            return False

        await self.session.delete(memory)
        await self.session.flush()
        return True

    async def list_memories(
        self,
        memory_type: Optional[str] = None,
        limit: int = 50,
    ) -> List[Memory]:
        """
        列出所有记忆

        用途：设置页面展示所有记忆，让用户管理
        """
        conditions = [Memory.user_id == self.user_id]
        if memory_type:
            conditions.append(Memory.memory_type == memory_type)

        statement = (
            select(Memory)
            .where(*conditions)
            .order_by(Memory.importance.desc(), Memory.created_at.desc())
            .limit(limit)
        )

        result = await self.session.exec(statement)
        return list(result.all())
