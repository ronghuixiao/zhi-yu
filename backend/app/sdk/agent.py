"""
Agent 主类 — 个人知识助手的核心

=== 这个文件做什么？ ===
把 LLM、记忆、文档检索组合成一个完整的 AI Agent。
这是整个 SDK 的"大脑"，协调各个组件完成对话。

=== Agent 对话的完整流程 ===
当用户发来一条消息时，Agent 会：

1. 【记忆检索】根据用户的问题，从长期记忆中找到相关信息
   例：用户问"我的学习进度" → 找到记忆"正在学习 FastAPI"

2. 【文档检索】从知识库中找到相关文档
   例：用户问"Redis 怎么用" → 找到文档"Redis 学习笔记"

3. 【构建上下文】把记忆和文档拼接成上下文文本
   "以下是关于这个用户的记忆：...
    以下是从知识库中找到的相关文档：..."

4. 【构建系统提示词】告诉 AI 它是谁、用户是谁、怎么回答
   "你是小知，一个友善的知识助手。你了解用户的背景和学习情况..."

5. 【调用 LLM】把上下文 + 用户消息发给 Claude

6. 【保存对话】把用户消息和 AI 回复存入数据库

7. 【提取记忆】从对话中提取值得记住的信息（可选，异步）

这就是 RAG + Memory 的完整流程。

=== 设计模式：组合模式（Composition）===
Agent 不继承 LLM、Memory、Retriever，而是"拥有"它们：
    agent.llm = LLMClient()
    agent.memory = MemoryManager()
    agent.retriever = DocumentRetriever()

这种设计的好处：
1. 每个组件独立，可以单独测试
2. 可以轻松替换组件（比如换一个 LLM 实现）
3. 职责清晰，每个类只做一件事

=== 面试时怎么讲？ ===
"我设计了一个基于 RAG 模式的个人知识助手 Agent：
- 采用组合模式，把 LLM、记忆、文档检索三个组件解耦
- 对话时先检索相关记忆和文档，构建上下文
- 然后把上下文注入到 prompt 中，让 AI 基于用户的知识库回答
- 对话结束后自动提取关键信息存入长期记忆
- 支持普通和流式两种输出模式"
"""

from typing import AsyncIterator, Optional, List
from datetime import datetime

from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.user import User
from app.models.conversation import Conversation, Message
from app.sdk.llm import LLMClient
from app.sdk.memory import MemoryManager
from app.sdk.retriever import DocumentRetriever


class KnowledgeAgent:
    """
    个人知识助手 Agent

    这是整个 SDK 的核心类，协调 LLM、记忆、文档检索完成智能对话。
    """

    def __init__(self, user: User, session: AsyncSession):
        """
        初始化 Agent

        参数：
            user: 当前用户对象
            session: 数据库会话

        每个用户有自己的 Agent 实例，
        这样记忆和文档检索都是用户隔离的。
        """
        self.user = user
        self.session = session

        # 初始化三个核心组件
        self.llm = LLMClient()
        self.memory = MemoryManager(user.id, session)
        self.retriever = DocumentRetriever(user.id, session)

        # 用户可配置的 AI 精灵名字和性格
        self.agent_name = user.agent_name or "小知"
        self.agent_personality = user.agent_personality or "友善、耐心、乐于助人的知识助手"

    def _build_system_prompt(self, memory_context: str, doc_context: str) -> str:
        """
        构建系统提示词

        系统提示词告诉 AI：
        1. 它是谁（名字、性格）
        2. 用户是谁（从记忆中了解）
        3. 有什么背景信息（记忆 + 文档）
        4. 应该怎么回答（行为规则）

        这是 Prompt Engineering 的核心——好的提示词能让 AI 更准确、更有用。

        参数：
            memory_context: 记忆上下文（关于用户的信息）
            doc_context: 文档上下文（知识库中的相关内容）

        返回：
            完整的系统提示词
        """
        parts = [
            f"你是 {self.agent_name}，一个{self.agent_personality}。",
            "",
            "你的职责：",
            "1. 帮助用户管理知识库（笔记、文章、学习记录）",
            "2. 基于用户的知识库回答问题",
            "3. 记住用户的重要信息，提供个性化的帮助",
            "4. 帮助用户整理思路、总结知识",
            "",
        ]

        # 添加记忆上下文
        if memory_context:
            parts.append(memory_context)
            parts.append("")

        # 添加文档上下文
        if doc_context:
            parts.append(doc_context)
            parts.append("")

        # 行为规则
        parts.extend([
            "回答规则：",
            "- 优先使用知识库中的信息回答",
            "- 如果知识库中没有相关信息，用你的通用知识回答，并建议用户记录",
            "- 回答要简洁、有条理",
            "- 适当使用 Markdown 格式（标题、列表、代码块）",
            "- 如果用户的问题涉及之前的对话，参考记忆中的信息",
        ])

        return "\n".join(parts)

    async def _load_conversation_history(
        self, conversation_id: str, max_messages: int = 20
    ) -> List[dict]:
        """
        加载对话历史

        从数据库中取出最近的 N 条消息，构建消息列表。
        这是"短期记忆"——当前对话的上下文。

        为什么限制数量？
        1. Claude API 有上下文长度限制
        2. 太多历史消息会增加 Token 消耗
        3. 太老的消息通常不那么相关
        """
        from sqlmodel import select

        statement = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(max_messages)
        )
        result = await self.session.exec(statement)
        messages = list(result.all())
        messages.reverse()  # 按时间正序

        return [{"role": msg.role, "content": msg.content} for msg in messages]

    async def _save_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        model_used: Optional[str] = None,
        input_tokens: int = 0,
        output_tokens: int = 0,
    ) -> Message:
        """
        保存消息到数据库

        每次对话都要保存，用途：
        1. 下次对话时加载历史（上下文连续性）
        2. 用户可以回顾对话
        3. 成本统计
        """
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            model_used=model_used,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )
        self.session.add(message)
        await self.session.flush()
        return message

    async def chat(
        self,
        message: str,
        conversation_id: str,
    ) -> dict:
        """
        普通对话（非流式）

        完整的对话流程：
        1. 检索记忆
        2. 检索文档
        3. 构建上下文和系统提示词
        4. 加载对话历史
        5. 添加用户消息
        6. 调用 LLM
        7. 保存 AI 回复
        8. 返回结果

        参数：
            message: 用户的消息
            conversation_id: 对话 ID

        返回：
            {
                "content": "AI 的回复",
                "model": "使用的模型",
                "input_tokens": 100,
                "output_tokens": 50
            }
        """
        # --- 1. 检索记忆 ---
        memory_context = await self.memory.get_context(message)

        # --- 2. 检索文档 ---
        doc_context = await self.retriever.build_context(message)

        # --- 3. 构建系统提示词 ---
        system_prompt = self._build_system_prompt(memory_context, doc_context)

        # --- 4. 加载对话历史 ---
        history = await self._load_conversation_history(conversation_id)

        # --- 5. 添加当前用户消息 ---
        history.append({"role": "user", "content": message})

        # 保存用户消息
        await self._save_message(conversation_id, "user", message)

        # --- 6. 调用 LLM ---
        result = await self.llm.chat(
            messages=history,
            system=system_prompt,
        )

        # --- 7. 保存 AI 回复 ---
        await self._save_message(
            conversation_id,
            "assistant",
            result["content"],
            model_used=result["model"],
            input_tokens=result["input_tokens"],
            output_tokens=result["output_tokens"],
        )

        return result

    async def stream_chat(
        self,
        message: str,
        conversation_id: str,
    ) -> AsyncIterator[dict]:
        """
        流式对话

        和 chat() 流程一样，但使用流式输出。
        每次 yield 一个小数据块，前端可以实时显示。

        流程差异：
        - 调用 LLM 时用 chat_stream() 而不是 chat()
        - 边接收边拼接完整回复
        - 流结束后一次性保存完整回复
        """
        # --- 1-4. 和普通对话一样 ---
        memory_context = await self.memory.get_context(message)
        doc_context = await self.retriever.build_context(message)
        system_prompt = self._build_system_prompt(memory_context, doc_context)
        history = await self._load_conversation_history(conversation_id)
        history.append({"role": "user", "content": message})

        await self._save_message(conversation_id, "user", message)

        # --- 5. 流式调用 LLM ---
        full_content = ""  # 拼接完整回复
        model_used = None
        input_tokens = 0
        output_tokens = 0

        async for chunk in self.llm.chat_stream(
            messages=history,
            system=system_prompt,
        ):
            if chunk["type"] == "text":
                full_content += chunk["content"]
                yield chunk  # 实时返回给前端
            elif chunk["type"] == "done":
                model_used = chunk["model"]
                input_tokens = chunk["input_tokens"]
                output_tokens = chunk["output_tokens"]
                yield chunk  # 返回完成信号

        # --- 6. 保存完整回复 ---
        await self._save_message(
            conversation_id,
            "assistant",
            full_content,
            model_used=model_used,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    async def create_conversation(self, title: str = "新对话") -> Conversation:
        """
        创建新对话

        每次开始新话题时调用。
        """
        conversation = Conversation(
            user_id=self.user.id,
            title=title,
        )
        self.session.add(conversation)
        await self.session.flush()
        return conversation

    async def auto_title(self, conversation_id: str) -> str:
        """
        自动生成对话标题

        取对话的前几条消息，让 AI 生成一个简短的标题。
        """
        history = await self._load_conversation_history(conversation_id, max_messages=4)

        if not history:
            return "新对话"

        # 让 AI 总结对话主题
        conversation_text = "\n".join(
            [f"{msg['role']}: {msg['content']}" for msg in history]
        )

        title = await self.llm.summarize(conversation_text, max_length=30)
        return title or "新对话"
