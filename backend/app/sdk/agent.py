"""
Agent 主类（改进版 — 自动分类 + 可观测 + 复习测验）

=== 改进内容 ===
1. AI 自动分类：文档保存时 AI 判断分类
2. 工具调用日志：记录每次 AI 做了什么
3. 复习测验：AI 主动提问用户学过的内容
4. 所有记忆权重相同
"""

import json
import time
from typing import AsyncIterator, Optional, List
from datetime import datetime

from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select

from app.models.user import User
from app.models.document import Document, Category
from app.models.conversation import Conversation, Message
from app.models.memory import Memory, ToolCallLog
from app.sdk.llm import LLMClient
from app.sdk.memory import MemoryManager
from app.sdk.retriever import DocumentRetriever
from app.sdk.embedding import embedding_client, float_list_to_bytes


class KnowledgeAgent:
    """个人知识助手 Agent（改进版）"""

    def __init__(self, user: User, session: AsyncSession):
        self.user = user
        self.session = session
        self.llm = LLMClient()
        self.memory = MemoryManager(user.id, session)
        self.retriever = DocumentRetriever(user.id, session)
        self.agent_name = user.agent_name or "小知"
        self.agent_personality = user.agent_personality or "友善、耐心、乐于助人的知识助手"

    async def _log_tool_call(
        self,
        tool_name: str,
        input_data: Optional[str] = None,
        output_data: Optional[str] = None,
        duration_ms: int = 0,
        tokens_used: int = 0,
        status: str = "success",
        error_message: Optional[str] = None,
        conversation_id: Optional[str] = None,
    ):
        """
        记录工具调用日志（可观测性）

        每次 AI 调用工具（检索文档、记忆、生成回复）都记录下来。
        用户可以通过日志看到 AI 的完整决策过程。
        """
        log = ToolCallLog(
            user_id=self.user.id,
            conversation_id=conversation_id,
            tool_name=tool_name,
            input_data=input_data[:2000] if input_data else None,
            output_data=output_data[:2000] if output_data else None,
            duration_ms=duration_ms,
            tokens_used=tokens_used,
            status=status,
            error_message=error_message,
        )
        self.session.add(log)
        await self.session.flush()

    def _build_system_prompt(self, memory_context: str, doc_context: str) -> str:
        """构建系统提示词"""
        parts = [
            f"你是 {self.agent_name}，一个{self.agent_personality}。",
            "",
            "你的职责：",
            "1. 帮助用户管理知识库（笔记、文章、学习记录）",
            "2. 基于用户的知识库回答问题",
            "3. 记住用户的重要信息，提供个性化的帮助",
            "4. 帮助用户整理思路、总结知识",
            "5. 主动帮助用户复习和巩固知识",
            "",
        ]

        if memory_context:
            parts.append(memory_context)
            parts.append("")

        if doc_context:
            parts.append(doc_context)
            parts.append("")

        parts.extend([
            "回答规则：",
            "- 优先使用知识库中的信息回答",
            "- 如果知识库中没有相关信息，用你的通用知识回答，并建议用户记录",
            "- 回答要简洁、有条理",
            "- 适当使用 Markdown 格式",
        ])

        return "\n".join(parts)

    async def _load_conversation_history(
        self, conversation_id: str, max_messages: int = 20
    ) -> List[dict]:
        statement = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(max_messages)
        )
        result = await self.session.exec(statement)
        messages = list(result.all())
        messages.reverse()
        return [{"role": msg.role, "content": msg.content} for msg in messages]

    async def _save_message(
        self, conversation_id: str, role: str, content: str,
        model_used: Optional[str] = None, input_tokens: int = 0, output_tokens: int = 0,
    ) -> Message:
        message = Message(
            conversation_id=conversation_id, role=role, content=content,
            model_used=model_used, input_tokens=input_tokens, output_tokens=output_tokens,
        )
        self.session.add(message)
        await self.session.flush()
        return message

    async def chat(self, message: str, conversation_id: str) -> dict:
        """普通对话（带工具调用日志）"""
        start_time = time.time()

        # 1. 检索记忆
        memory_context = await self.memory.get_context(message)
        await self._log_tool_call(
            "recall_memory",
            input_data=json.dumps({"query": message}, ensure_ascii=False),
            output_data=json.dumps({"memories_count": memory_context.count("\n")}, ensure_ascii=False),
            duration_ms=int((time.time() - start_time) * 1000),
            conversation_id=conversation_id,
        )

        # 2. 检索文档
        doc_start = time.time()
        doc_context = await self.retriever.build_context(message)
        await self._log_tool_call(
            "search_docs",
            input_data=json.dumps({"query": message}, ensure_ascii=False),
            output_data=json.dumps({"context_length": len(doc_context)}, ensure_ascii=False),
            duration_ms=int((time.time() - doc_start) * 1000),
            conversation_id=conversation_id,
        )

        # 3. 构建提示词
        system_prompt = self._build_system_prompt(memory_context, doc_context)
        history = await self._load_conversation_history(conversation_id)
        history.append({"role": "user", "content": message})
        await self._save_message(conversation_id, "user", message)

        # 4. 调用 LLM
        llm_start = time.time()
        result = await self.llm.chat(messages=history, system=system_prompt)
        await self._log_tool_call(
            "generate_reply",
            input_data=json.dumps({"messages_count": len(history)}, ensure_ascii=False),
            output_data=json.dumps({"content_length": len(result["content"])}, ensure_ascii=False),
            duration_ms=int((time.time() - llm_start) * 1000),
            tokens_used=result["input_tokens"] + result["output_tokens"],
            conversation_id=conversation_id,
        )

        # 5. 保存回复
        await self._save_message(
            conversation_id, "assistant", result["content"],
            model_used=result["model"],
            input_tokens=result["input_tokens"], output_tokens=result["output_tokens"],
        )

        # 6. 异步提取记忆（不阻塞回复）
        asyncio.create_task(
            self._extract_and_save_memory(message, result["content"], conversation_id)
        )

        return result

    async def _extract_and_save_memory(
        self, user_message: str, ai_reply: str, conversation_id: str
    ):
        """从对话中提取记忆（异步执行）"""
        try:
            conversation_text = f"用户: {user_message}\nAI: {ai_reply}"
            memories = await self.llm.extract_memory(conversation_text)
            for mem in memories:
                await self.memory.remember(
                    key=mem.get("key", ""),
                    value=mem.get("value", ""),
                    memory_type=mem.get("type", "fact"),
                )
        except Exception as e:
            print(f"[Agent] 提取记忆失败: {e}")

    async def stream_chat(self, message: str, conversation_id: str) -> AsyncIterator[dict]:
        """流式对话"""
        start_time = time.time()

        memory_context = await self.memory.get_context(message)
        await self._log_tool_call(
            "recall_memory",
            input_data=json.dumps({"query": message}, ensure_ascii=False),
            duration_ms=int((time.time() - start_time) * 1000),
            conversation_id=conversation_id,
        )

        doc_start = time.time()
        doc_context = await self.retriever.build_context(message)
        await self._log_tool_call(
            "search_docs",
            input_data=json.dumps({"query": message}, ensure_ascii=False),
            duration_ms=int((time.time() - doc_start) * 1000),
            conversation_id=conversation_id,
        )

        system_prompt = self._build_system_prompt(memory_context, doc_context)
        history = await self._load_conversation_history(conversation_id)
        history.append({"role": "user", "content": message})
        await self._save_message(conversation_id, "user", message)

        full_content = ""
        model_used = None
        input_tokens = 0
        output_tokens = 0

        async for chunk in self.llm.chat_stream(messages=history, system=system_prompt):
            if chunk["type"] == "text":
                full_content += chunk["content"]
                yield chunk
            elif chunk["type"] == "done":
                model_used = chunk["model"]
                input_tokens = chunk["input_tokens"]
                output_tokens = chunk["output_tokens"]
                yield chunk

        await self._log_tool_call(
            "generate_reply",
            output_data=json.dumps({"content_length": len(full_content)}, ensure_ascii=False),
            duration_ms=int((time.time() - start_time) * 1000),
            tokens_used=input_tokens + output_tokens,
            conversation_id=conversation_id,
        )

        await self._save_message(
            conversation_id, "assistant", full_content,
            model_used=model_used, input_tokens=input_tokens, output_tokens=output_tokens,
        )

        # 异步提取记忆
        asyncio.create_task(
            self._extract_and_save_memory(message, full_content, conversation_id)
        )

    async def create_conversation(self, title: str = "新对话") -> Conversation:
        conversation = Conversation(user_id=self.user.id, title=title)
        self.session.add(conversation)
        await self.session.flush()
        return conversation

    # ==================== 新功能：AI 自动分类 ====================

    async def classify_document(self, title: str, content: str) -> str:
        """
        AI 自动判断文档分类

        让 AI 分析文档内容，返回分类路径。
        例如："技术/后端/Redis"、"读书/认知/思维模型"
        """
        system_prompt = """你是一个文档分类助手。根据文档的标题和内容，判断它属于哪个分类。

分类规则：
1. 用 / 分隔的层级路径
2. 大类可以是：技术、读书、工作、生活、思考、项目 等
3. 小类根据内容具体判断
4. 只返回分类路径，不要其他内容

示例输出：
技术/后端/Redis
技术/前端/React
读书/技术书籍/《设计模式》
工作/项目/XXX项目
生活/健康/运动"""

        result = await self.llm.chat(
            messages=[{"role": "user", "content": f"标题：{title}\n\n内容：\n{content[:2000]}"}],
            system=system_prompt,
            max_tokens=100,
        )

        category = result["content"].strip()
        # 清理可能的引号或多余字符
        category = category.strip('"\'').strip()

        return category if category else "未分类"

    async def save_document_with_embedding(
        self, document: Document, auto_classify: bool = True
    ):
        """
        保存文档时：自动分类 + 生成 embedding

        流程：
        1. AI 自动判断分类（可选）
        2. 生成文档的 embedding
        3. 更新分类统计
        """
        # 1. 自动分类
        if auto_classify and document.category == "未分类":
            try:
                document.category = await self.classify_document(
                    document.title, document.content
                )
            except Exception:
                pass  # 分类失败不影响保存

        # 2. 生成 embedding
        try:
            text_to_embed = f"{document.title}\n\n{document.content[:3000]}"
            embedding = await embedding_client.get_embedding(text_to_embed)
            if not all(v == 0.0 for v in embedding):
                document.embedding = float_list_to_bytes(embedding)
        except Exception as e:
            print(f"[Agent] 生成 embedding 失败: {e}")

        # 3. 更新分类统计
        await self._update_category_count(document.category)

        await self.session.flush()

    async def _update_category_count(self, category_path: str):
        """更新分类统计"""
        statement = select(Category).where(
            Category.user_id == self.user.id,
            Category.path == category_path,
        )
        result = await self.session.exec(statement)
        category = result.first()

        if category:
            category.document_count += 1
        else:
            new_category = Category(
                user_id=self.user.id,
                path=category_path,
                document_count=1,
            )
            self.session.add(new_category)

    # ==================== 新功能：复习测验 ====================

    async def generate_quiz(self, category: Optional[str] = None, count: int = 5) -> List[dict]:
        """
        生成复习测验题

        从知识库中随机选取文档，生成问题让用户回答。
        AI 会评判用户的回答是否正确。

        参数：
            category: 可选，只从某个分类出题
            count: 出几道题

        返回：
            [
                {
                    "question": "Redis 的三种缓存策略是什么？",
                    "reference_answer": "旁路缓存、读写穿透、写后端失效",
                    "source_doc_id": "xxx",
                    "source_doc_title": "Redis 学习笔记"
                },
                ...
            ]
        """
        # 获取文档
        conditions = [Document.user_id == self.user.id]
        if category:
            conditions.append(Document.category == category)

        statement = (
            select(Document).where(*conditions).order_by(Document.updated_at.desc()).limit(20)
        )
        result = await self.session.exec(statement)
        documents = list(result.all())

        if not documents:
            return []

        # 让 AI 根据文档生成问题
        docs_text = "\n\n".join([
            f"[{i+1}] {doc.title}:\n{doc.content[:500]}"
            for i, doc in enumerate(documents[:10])
        ])

        system_prompt = f"""你是一个知识测验出题助手。根据以下文档内容，生成 {count} 道复习题。

要求：
1. 题目要考察对知识的理解，不要死记硬背
2. 每道题都要有参考答案
3. 标注题目来源的文档编号

返回 JSON 数组：
[
    {{
        "question": "问题内容",
        "reference_answer": "参考答案",
        "source_doc_index": 1
    }}
]

只返回 JSON，不要其他内容。"""

        result = await self.llm.chat(
            messages=[{"role": "user", "content": f"文档内容：\n{docs_text}"}],
            system=system_prompt,
            max_tokens=2000,
        )

        try:
            content = result["content"].strip()
            if content.startswith("```"):
                content = content.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            questions = json.loads(content)

            # 补充文档信息
            for q in questions:
                idx = q.get("source_doc_index", 1) - 1
                if 0 <= idx < len(documents):
                    q["source_doc_id"] = documents[idx].id
                    q["source_doc_title"] = documents[idx].title
                del q["source_doc_index"]

            return questions
        except (json.JSONDecodeError, IndexError):
            return []

    async def grade_answer(self, question: str, reference_answer: str, user_answer: str) -> dict:
        """
        评判用户的复习答案

        返回：
            {
                "score": 8,
                "feedback": "回答基本正确，但缺少...",
                "correct_points": ["...", "..."],
                "missing_points": ["..."]
            }
        """
        system_prompt = """你是一个知识测验评判助手。评判用户的回答是否正确。

返回 JSON：
{
    "score": 0-10 的分数,
    "feedback": "简短的评价",
    "correct_points": ["回答正确的要点"],
    "missing_points": ["遗漏的要点"]
}

只返回 JSON。"""

        prompt = f"问题：{question}\n参考答案：{reference_answer}\n用户回答：{user_answer}"

        result = await self.llm.chat(
            messages=[{"role": "user", "content": prompt}],
            system=system_prompt,
            max_tokens=500,
        )

        try:
            content = result["content"].strip()
            if content.startswith("```"):
                content = content.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            return json.loads(content)
        except (json.JSONDecodeError, IndexError):
            return {"score": 0, "feedback": "评判失败", "correct_points": [], "missing_points": []}


# 需要导入 asyncio
import asyncio
