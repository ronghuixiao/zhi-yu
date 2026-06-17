"""
LLM 调用封装（支持 Ollama 本地模型 + Claude API）

=== 架构设计 ===
支持两种后端：
1. Ollama（本地部署，零成本）— 日常对话用
2. Claude API（云端，按量付费）— 深度分析用

通过配置 LLM_PROVIDER 来切换：
- "ollama" → 用服务器上的 Ollama 模型
- "claude" → 用 Claude API

=== Ollama 是什么？ ===
一个在本地运行大模型的工具。
在你的服务器上通过 Docker 部署，暴露 API 端口 11434。
模型在本地运行，不经过任何外部 API，零成本。

=== 调用流程 ===
1. 构建消息列表（统一格式）
2. 根据配置选择调用 Ollama 或 Claude
3. 解析响应，提取文本和 Token 使用量
"""

from typing import AsyncIterator, Optional, List
import httpx
from app.core.config import settings


class LLMClient:
    """
    LLM 客户端（支持 Ollama 和 Claude）

    统一接口，上层代码不需要关心用的是哪个模型。
    """

    def __init__(self):
        self.provider = settings.LLM_PROVIDER  # "ollama" 或 "claude"
        self.ollama_url = settings.OLLAMA_URL  # Ollama API 地址
        self.ollama_model = settings.OLLAMA_MODEL  # Ollama 模型名

    async def chat(
        self,
        messages: List[dict],
        system: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: int = 4096,
    ) -> dict:
        """
        普通对话（非流式）

        返回格式统一：
        {
            "content": "AI 的回复文本",
            "input_tokens": 输入 Token 数,
            "output_tokens": 输出 Token 数,
            "model": "使用的模型名"
        }
        """
        if self.provider == "ollama":
            return await self._ollama_chat(messages, system, model)
        else:
            return await self._claude_chat(messages, system, model, max_tokens)

    async def chat_stream(
        self,
        messages: List[dict],
        system: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: int = 4096,
    ) -> AsyncIterator[dict]:
        """
        流式对话

        每次 yield 一个小数据块：
        {"type": "text", "content": "你"}
        {"type": "done", "input_tokens": 10, "output_tokens": 5}
        """
        if self.provider == "ollama":
            async for chunk in self._ollama_stream(messages, system, model):
                yield chunk
        else:
            async for chunk in self._claude_stream(messages, system, model, max_tokens):
                yield chunk

    # ==================== Ollama 实现 ====================

    async def _ollama_chat(
        self, messages: List[dict], system: Optional[str], model: Optional[str]
    ) -> dict:
        """
        Ollama 普通对话

        Ollama API 格式：
        POST http://localhost:11434/api/chat
        {
            "model": "qwen2.5:1.5b",
            "messages": [{"role": "user", "content": "你好"}],
            "stream": false
        }
        """
        model_name = model or self.ollama_model

        # 构建 Ollama 格式的消息
        ollama_messages = []
        if system:
            ollama_messages.append({"role": "system", "content": system})
        ollama_messages.extend(messages)

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{self.ollama_url}/api/chat",
                    json={
                        "model": model_name,
                        "messages": ollama_messages,
                        "stream": False,
                    },
                )
                response.raise_for_status()
                data = response.json()

                return {
                    "content": data["message"]["content"],
                    "input_tokens": data.get("prompt_eval_count", 0),
                    "output_tokens": data.get("eval_count", 0),
                    "model": model_name,
                }
        except Exception as e:
            print(f"[LLM] Ollama 调用失败: {e}")
            raise

    async def _ollama_stream(
        self, messages: List[dict], system: Optional[str], model: Optional[str]
    ) -> AsyncIterator[dict]:
        """
        Ollama 流式对话

        Ollama 的流式返回格式（每行一个 JSON）：
        {"message": {"content": "你"}, "done": false}
        {"message": {"content": "好"}, "done": false}
        {"done": true, "prompt_eval_count": 10, "eval_count": 5}
        """
        model_name = model or self.ollama_model

        ollama_messages = []
        if system:
            ollama_messages.append({"role": "system", "content": system})
        ollama_messages.extend(messages)

        total_input = 0
        total_output = 0

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream(
                    "POST",
                    f"{self.ollama_url}/api/chat",
                    json={
                        "model": model_name,
                        "messages": ollama_messages,
                        "stream": True,
                    },
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                        import json
                        try:
                            data = json.loads(line)
                        except json.JSONDecodeError:
                            continue

                        if data.get("done"):
                            total_input = data.get("prompt_eval_count", 0)
                            total_output = data.get("eval_count", 0)
                        else:
                            content = data.get("message", {}).get("content", "")
                            if content:
                                yield {"type": "text", "content": content}

            yield {
                "type": "done",
                "input_tokens": total_input,
                "output_tokens": total_output,
                "model": model_name,
            }
        except Exception as e:
            print(f"[LLM] Ollama 流式调用失败: {e}")
            raise

    # ==================== Claude API 实现 ====================

    async def _claude_chat(
        self, messages: List[dict], system: Optional[str], model: Optional[str], max_tokens: int
    ) -> dict:
        """Claude API 普通对话"""
        import anthropic

        api_key = settings.ANTHROPIC_API_KEY
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY 未配置")

        client = anthropic.AsyncAnthropic(api_key=api_key)
        model_name = model or settings.AI_MODEL_DAILY

        response = await client.messages.create(
            model=model_name,
            max_tokens=max_tokens,
            system=system or "",
            messages=messages,
        )

        content = ""
        for block in response.content:
            if block.type == "text":
                content += block.text

        return {
            "content": content,
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
            "model": response.model,
        }

    async def _claude_stream(
        self, messages: List[dict], system: Optional[str], model: Optional[str], max_tokens: int
    ) -> AsyncIterator[dict]:
        """Claude API 流式对话"""
        import anthropic

        api_key = settings.ANTHROPIC_API_KEY
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY 未配置")

        client = anthropic.AsyncAnthropic(api_key=api_key)
        model_name = model or settings.AI_MODEL_DAILY

        total_input = 0
        total_output = 0

        async with client.messages.stream(
            model=model_name,
            max_tokens=max_tokens,
            system=system or "",
            messages=messages,
        ) as stream:
            async for text in stream.text_stream:
                yield {"type": "text", "content": text}
            final_message = await stream.get_final_message()
            total_input = final_message.usage.input_tokens
            total_output = final_message.usage.output_tokens

        yield {
            "type": "done",
            "input_tokens": total_input,
            "output_tokens": total_output,
            "model": model_name,
        }

    # ==================== 工具方法 ====================

    async def summarize(self, text: str, max_length: int = 200) -> str:
        """生成摘要"""
        result = await self.chat(
            messages=[{"role": "user", "content": f"请用中文总结以下内容，不超过{max_length}个字：\n\n{text}"}],
            max_tokens=500,
        )
        return result["content"]

    async def extract_memory(self, conversation_text: str) -> List[dict]:
        """从对话中提取记忆"""
        system_prompt = """你是一个记忆提取助手。分析对话，提取值得长期记住的信息。
返回 JSON 数组，每个元素包含 key、value、type（fact/preference/summary/goal）。
只提取重要信息，没有值得记住的返回 []。
示例：[{"key": "学习方向", "value": "正在学习 FastAPI", "type": "fact"}]"""

        result = await self.chat(
            messages=[{"role": "user", "content": f"对话内容：\n{conversation_text}"}],
            system=system_prompt,
            max_tokens=1000,
        )

        import json
        try:
            content = result["content"].strip()
            if content.startswith("```"):
                content = content.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            return json.loads(content)
        except (json.JSONDecodeError, IndexError):
            return []
