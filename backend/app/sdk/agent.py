"""
Agent 主类（全链路可观测版）

=== 可观测性设计 ===
每次对话，Agent 会记录完整的决策链路：

1. recall_memory（检索记忆）
   - 输入：用户的查询
   - 输出：检索到的每条记忆的 key、value、type

2. search_docs（检索文档）
   - 输入：用户的查询
   - 输出：检索到的每篇文档的 title、category、匹配分数

3. build_context（构建上下文）
   - 输出：完整的系统提示词（发给 LLM 的 prompt）

4. generate_reply（生成回复）
   - 输入：完整的 messages 列表
   - 输出：AI 的完整回复、使用的模型、Token 消耗

5. extract_memory（提取记忆）
   - 输出：从对话中提取的新记忆

用户通过日志可以看到：
- AI 检索到了哪些记忆和文档（为什么给我这个答案？）
- 发给 LLM 的完整 prompt（AI 看到了什么？）
- AI 的完整回复
- 每一步的耗时和 Token 消耗
"""

import json
import time
import asyncio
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
    """个人知识助手 Agent（全链路可观测）"""

    def __init__(self, user: User, session: AsyncSession):
        self.user = user
        self.session = session
        self.llm = LLMClient()
        self.memory = MemoryManager(user.id, session)
        self.retriever = DocumentRetriever(user.id, session)
        self.agent_name = user.agent_name or "小知"
        self.agent_personality = user.agent_personality or "友善、耐心、乐于助人的知识助手"

    async def _log(
        self,
        tool_name: str,
        conversation_id: Optional[str] = None,
        input_data: Optional[dict] = None,
        output_data: Optional[dict] = None,
        duration_ms: int = 0,
        tokens_used: int = 0,
        status: str = "success",
        error_message: Optional[str] = None,
    ):
        """
        记录工具调用日志（完整记录，不截断）

        input_data 和 output_data 用 dict 存储结构化数据。
        完整记录每次调用的输入输出，让用户能看到 AI 的完整决策过程。
        """
        log = ToolCallLog(
            user_id=self.user.id,
            conversation_id=conversation_id,
            tool_name=tool_name,
            input_data=json.dumps(input_data, ensure_ascii=False, indent=2) if input_data else None,
            output_data=json.dumps(output_data, ensure_ascii=False, indent=2) if output_data else None,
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
        """
        普通对话 — 全链路可观测

        每一步都记录完整的输入输出，用户可以看到 AI 的完整决策过程。
        """
        start_time = time.time()

        # ==========================================
        # 步骤 1：检索记忆
        # ==========================================
        mem_start = time.time()
        memories = await self.memory.recall(message, limit=10)
        memory_context = await self.memory.get_context(message)
        mem_duration = int((time.time() - mem_start) * 1000)

        # 记录：检索到了哪些记忆（完整内容）
        await self._log(
            "recall_memory",
            conversation_id=conversation_id,
            input_data={"query": message, "limit": 10},
            output_data={
                "found_count": len(memories),
                "memories": [
                    {
                        "key": m.key,
                        "value": m.value,
                        "type": m.memory_type,
                    }
                    for m in memories
                ],
                "context_built": memory_context[:1000] if memory_context else "",
            },
            duration_ms=mem_duration,
        )

        # ==========================================
        # 步骤 2：检索文档
        # ==========================================
        doc_start = time.time()
        # 先获取检索到的文档列表（用于日志）
        retrieved_docs = await self.retriever.hybrid_search(message, limit=5)
        doc_context = await self.retriever.build_context(message)
        doc_duration = int((time.time() - doc_start) * 1000)

        # 记录：检索到了哪些文档（标题、分类、匹配信息）
        await self._log(
            "search_docs",
            conversation_id=conversation_id,
            input_data={"query": message, "search_type": "hybrid"},
            output_data={
                "found_count": len(retrieved_docs),
                "documents": [
                    {
                        "id": d.id,
                        "title": d.title,
                        "category": d.category,
                        "doc_type": d.doc_type,
                        "tags": d.tags,
                        "content_preview": d.content[:200],
                    }
                    for d in retrieved_docs
                ],
                "context_built": doc_context[:1000] if doc_context else "",
            },
            duration_ms=doc_duration,
        )

        # ==========================================
        # 步骤 3：构建上下文 + 加载历史
        # ==========================================
        system_prompt = self._build_system_prompt(memory_context, doc_context)
        history = await self._load_conversation_history(conversation_id)
        history.append({"role": "user", "content": message})
        await self._save_message(conversation_id, "user", message)

        # 记录：完整的系统提示词（用户可以看到 AI 的"大脑"里装了什么）
        await self._log(
            "build_context",
            conversation_id=conversation_id,
            input_data={
                "system_prompt": system_prompt,
                "history_length": len(history),
                "user_message": message,
            },
            output_data={
                "total_prompt_length": len(system_prompt) + sum(len(m["content"]) for m in history),
            },
        )

        # ==========================================
        # 步骤 4：调用 LLM 生成回复
        # ==========================================
        llm_start = time.time()
        result = await self.llm.chat(messages=history, system=system_prompt)
        llm_duration = int((time.time() - llm_start) * 1000)

        # 记录：LLM 调用详情
        await self._log(
            "generate_reply",
            conversation_id=conversation_id,
            input_data={
                "model": result["model"],
                "messages_count": len(history),
                "system_prompt_preview": system_prompt[:500],
            },
            output_data={
                "reply": result["content"],
                "input_tokens": result["input_tokens"],
                "output_tokens": result["output_tokens"],
            },
            duration_ms=llm_duration,
            tokens_used=result["input_tokens"] + result["output_tokens"],
        )

        # ==========================================
        # 步骤 5：保存回复
        # ==========================================
        await self._save_message(
            conversation_id, "assistant", result["content"],
            model_used=result["model"],
            input_tokens=result["input_tokens"], output_tokens=result["output_tokens"],
        )

        # ==========================================
        # 步骤 6：异步提取记忆
        # ==========================================
        asyncio.create_task(
            self._extract_and_save_memory(message, result["content"], conversation_id)
        )

        # 记录：总耗时
        total_duration = int((time.time() - start_time) * 1000)
        await self._log(
            "total_pipeline",
            conversation_id=conversation_id,
            input_data={"user_message": message},
            output_data={
                "total_duration_ms": total_duration,
                "steps": ["recall_memory", "search_docs", "build_context", "generate_reply"],
                "reply_length": len(result["content"]),
            },
            duration_ms=total_duration,
            tokens_used=result["input_tokens"] + result["output_tokens"],
        )

        return result

    async def _extract_and_save_memory(
        self, user_message: str, ai_reply: str, conversation_id: str
    ):
        """从对话中提取记忆（异步执行，带日志）"""
        try:
            start_time = time.time()
            conversation_text = f"用户: {user_message}\nAI: {ai_reply}"
            memories = await self.llm.extract_memory(conversation_text)

            extracted = []
            for mem in memories:
                await self.memory.remember(
                    key=mem.get("key", ""),
                    value=mem.get("value", ""),
                    memory_type=mem.get("type", "fact"),
                )
                extracted.append(mem)

            await self._log(
                "extract_memory",
                conversation_id=conversation_id,
                input_data={"conversation_preview": conversation_text[:500]},
                output_data={
                    "extracted_count": len(extracted),
                    "memories": extracted,
                },
                duration_ms=int((time.time() - start_time) * 1000),
            )
        except Exception as e:
            await self._log(
                "extract_memory",
                conversation_id=conversation_id,
                status="error",
                error_message=str(e),
            )

    async def stream_chat(self, message: str, conversation_id: str) -> AsyncIterator[dict]:
        """流式对话（同样带全链路日志）"""
        start_time = time.time()

        # 步骤 1：检索记忆
        mem_start = time.time()
        memories = await self.memory.recall(message, limit=10)
        memory_context = await self.memory.get_context(message)
        await self._log(
            "recall_memory",
            conversation_id=conversation_id,
            input_data={"query": message},
            output_data={
                "found_count": len(memories),
                "memories": [{"key": m.key, "value": m.value, "type": m.memory_type} for m in memories],
            },
            duration_ms=int((time.time() - mem_start) * 1000),
        )

        # 步骤 2：检索文档
        doc_start = time.time()
        retrieved_docs = await self.retriever.hybrid_search(message, limit=5)
        doc_context = await self.retriever.build_context(message)
        await self._log(
            "search_docs",
            conversation_id=conversation_id,
            input_data={"query": message, "search_type": "hybrid"},
            output_data={
                "found_count": len(retrieved_docs),
                "documents": [{"id": d.id, "title": d.title, "category": d.category} for d in retrieved_docs],
            },
            duration_ms=int((time.time() - doc_start) * 1000),
        )

        # 步骤 3：构建上下文
        system_prompt = self._build_system_prompt(memory_context, doc_context)
        history = await self._load_conversation_history(conversation_id)
        history.append({"role": "user", "content": message})
        await self._save_message(conversation_id, "user", message)

        await self._log(
            "build_context",
            conversation_id=conversation_id,
            input_data={"system_prompt": system_prompt, "history_length": len(history)},
        )

        # 步骤 4：流式调用 LLM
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

        await self._log(
            "generate_reply",
            conversation_id=conversation_id,
            input_data={"model": model_used, "messages_count": len(history)},
            output_data={"reply": full_content, "input_tokens": input_tokens, "output_tokens": output_tokens},
            duration_ms=int((time.time() - start_time) * 1000),
            tokens_used=input_tokens + output_tokens,
        )

        await self._save_message(
            conversation_id, "assistant", full_content,
            model_used=model_used, input_tokens=input_tokens, output_tokens=output_tokens,
        )

        asyncio.create_task(
            self._extract_and_save_memory(message, full_content, conversation_id)
        )

    async def create_conversation(self, title: str = "新对话") -> Conversation:
        conversation = Conversation(user_id=self.user.id, title=title)
        self.session.add(conversation)
        await self.session.flush()
        return conversation

    # ==================== AI 自动分类 ====================

    async def classify_document(self, title: str, content: str) -> str:
        """AI 自动判断文档分类"""
        system_prompt = """你是一个文档分类助手。根据文档的标题和内容，判断它属于哪个分类。

分类规则：
1. 用 / 分隔的层级路径
2. 大类可以是：技术、读书、工作、生活、思考、项目 等
3. 小类根据内容具体判断
4. 只返回分类路径，不要其他内容

示例输出：
技术/后端/Redis
技术/前端/React
读书/技术书籍/《设计模式》"""

        result = await self.llm.chat(
            messages=[{"role": "user", "content": f"标题：{title}\n\n内容：\n{content[:2000]}"}],
            system=system_prompt, max_tokens=100,
        )
        category = result["content"].strip().strip('"\'').strip()
        return category if category else "未分类"

    async def save_document_with_embedding(self, document: Document, auto_classify: bool = True):
        """保存文档时：自动分类 + 生成 embedding"""
        if auto_classify and document.category == "未分类":
            try:
                document.category = await self.classify_document(document.title, document.content)
            except Exception:
                pass

        try:
            text_to_embed = f"{document.title}\n\n{document.content[:3000]}"
            embedding = await embedding_client.get_embedding(text_to_embed)
            if not all(v == 0.0 for v in embedding):
                document.embedding = float_list_to_bytes(embedding)
        except Exception as e:
            print(f"[Agent] 生成 embedding 失败: {e}")

        await self._update_category_count(document.category)
        await self.session.flush()

    async def _update_category_count(self, category_path: str):
        """更新分类统计"""
        statement = select(Category).where(
            Category.user_id == self.user.id, Category.path == category_path
        )
        result = await self.session.exec(statement)
        category = result.first()
        if category:
            category.document_count += 1
        else:
            self.session.add(Category(user_id=self.user.id, path=category_path, document_count=1))

    # ==================== 复习测验 ====================

    async def generate_quiz(self, category: Optional[str] = None, count: int = 5) -> List[dict]:
        """生成复习测验题"""
        conditions = [Document.user_id == self.user.id]
        if category:
            conditions.append(Document.category == category)
        statement = select(Document).where(*conditions).order_by(Document.updated_at.desc()).limit(20)
        result = await self.session.exec(statement)
        documents = list(result.all())
        if not documents:
            return []

        docs_text = "\n\n".join([f"[{i+1}] {doc.title}:\n{doc.content[:500]}" for i, doc in enumerate(documents[:10])])
        system_prompt = f"""你是一个知识测验出题助手。根据以下文档内容，生成 {count} 道复习题。
返回 JSON 数组：[{{"question": "...", "reference_answer": "...", "source_doc_index": 1}}]
只返回 JSON。"""

        result = await self.llm.chat(
            messages=[{"role": "user", "content": f"文档内容：\n{docs_text}"}],
            system=system_prompt, max_tokens=2000,
        )
        try:
            content = result["content"].strip()
            if content.startswith("```"):
                content = content.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            questions = json.loads(content)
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
        """评判用户的复习答案"""
        system_prompt = """评判用户的回答是否正确。返回 JSON：{"score": 0-10, "feedback": "...", "correct_points": [...], "missing_points": [...]}"""
        prompt = f"问题：{question}\n参考答案：{reference_answer}\n用户回答：{user_answer}"
        result = await self.llm.chat(
            messages=[{"role": "user", "content": prompt}],
            system=system_prompt, max_tokens=500,
        )
        try:
            content = result["content"].strip()
            if content.startswith("```"):
                content = content.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            return json.loads(content)
        except (json.JSONDecodeError, IndexError):
            return {"score": 0, "feedback": "评判失败", "correct_points": [], "missing_points": []}
