"""
LLM 调用封装

=== 这个文件做什么？ ===
封装和 Claude API 的所有交互。
上层代码不需要关心 API 的细节，只需要调用这个模块的方法。

=== 为什么要封装？ ===
1. 统一接口：如果以后要换模型（比如 GPT、DeepSeek），只改这一个文件
2. 错误处理：集中处理 API 错误、超时、限流等
3. 成本控制：统一管理 Token 使用量
4. 流式输出：封装 SSE（Server-Sent Events）逻辑

=== Claude API 调用流程 ===
1. 构建消息列表（role + content）
2. 设置系统提示词（AI 的人设）
3. 调用 API（普通模式或流式模式）
4. 解析响应，提取文本和 Token 使用量

=== 流式输出是什么？ ===
普通模式：等 AI 完整生成回复 → 一次性返回（可能要等 5-10 秒）
流式模式：AI 生成一个字就返回一个字（类似 ChatGPT 的打字效果）

技术实现：Server-Sent Events (SSE)
- 服务端持续发送小数据块
- 客户端逐个接收并显示
- 用户体验好（不用干等）
"""

from typing import AsyncIterator, Optional, List
import anthropic
from app.core.config import settings


class LLMClient:
    """
    Claude API 客户端

    封装了和 Claude 的所有交互。
    支持两种模式：
    1. 普通模式：等完整回复
    2. 流式模式：逐字返回
    """

    def __init__(self):
        """
        初始化 Claude 客户端

        anthropic.AsyncAnthropic 是异步客户端
        它会自动从环境变量 ANTHROPIC_API_KEY 读取密钥
        但我们显式传入，更清晰
        """
        self.client = anthropic.AsyncAnthropic(
            api_key=settings.ANTHROPIC_API_KEY,
        )

    async def chat(
        self,
        messages: List[dict],
        system: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: int = 4096,
    ) -> dict:
        """
        普通对话（非流式）

        参数：
            messages: 消息列表，格式 [{"role": "user", "content": "你好"}]
            system: 系统提示词（AI 的人设和行为规则）
            model: 模型名称（默认用配置中的日常模型）
            max_tokens: 最大输出 Token 数

        返回：
            {
                "content": "AI 的回复文本",
                "input_tokens": 输入 Token 数,
                "output_tokens": 输出 Token 数,
                "model": 实际使用的模型
            }

        消息格式说明：
            Claude API 的消息格式：
            [
                {"role": "user", "content": "你好"},
                {"role": "assistant", "content": "你好！有什么我能帮你的？"},
                {"role": "user", "content": "帮我总结一下 FastAPI 的特点"},
            ]
        """
        if model is None:
            model = settings.AI_MODEL_DAILY

        # 调用 Claude API
        response = await self.client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system or "",  # 系统提示词
            messages=messages,
        )

        # 解析响应
        # response.content 是一个列表，每个元素是一个内容块
        # 对于纯文本，只有一个元素，类型是 "text"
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

    async def chat_stream(
        self,
        messages: List[dict],
        system: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: int = 4096,
    ) -> AsyncIterator[dict]:
        """
        流式对话

        和 chat() 参数一样，但返回的是一个异步迭代器。
        每次迭代返回一个小数据块。

        返回的数据块格式：
            {"type": "text", "content": "你"}    ← 第一个字
            {"type": "text", "content": "好"}    ← 第二个字
            {"type": "text", "content": "！"}    ← 第三个字
            ...
            {"type": "done", "input_tokens": 10, "output_tokens": 5}  ← 结束

        用法（在 FastAPI 中）：
            async for chunk in client.chat_stream(messages):
                if chunk["type"] == "text":
                    yield f"data: {chunk['content']}\n\n"
                elif chunk["type"] == "done":
                    yield "data: [DONE]\n\n"

        面试考点：
            Q: 流式输出的原理是什么？
            A: 基于 Server-Sent Events (SSE) 协议：
               1. 服务端设置 Content-Type: text/event-stream
               2. 持续发送 "data: xxx\n\n" 格式的数据
               3. 客户端用 EventSource API 接收
               4. 好处：实时感强，不用等全部生成完
        """
        if model is None:
            model = settings.AI_MODEL_DAILY

        # 使用流式 API
        total_input = 0
        total_output = 0

        async with self.client.messages.stream(
            model=model,
            max_tokens=max_tokens,
            system=system or "",
            messages=messages,
        ) as stream:
            # 逐个接收文本块
            async for text in stream.text_stream:
                yield {"type": "text", "content": text}

            # 获取最终的使用统计
            final_message = await stream.get_final_message()
            total_input = final_message.usage.input_tokens
            total_output = final_message.usage.output_tokens

        # 发送完成信号
        yield {
            "type": "done",
            "input_tokens": total_input,
            "output_tokens": total_output,
            "model": model,
        }

    async def summarize(self, text: str, max_length: int = 200) -> str:
        """
        生成文本摘要

        用途：
        1. 文档自动摘要
        2. 对话标题自动生成
        3. 记忆压缩
        """
        result = await self.chat(
            messages=[{"role": "user", "content": f"请用中文总结以下内容，不超过{max_length}个字：\n\n{text}"}],
            max_tokens=500,
        )
        return result["content"]

    async def extract_memory(self, conversation_text: str) -> List[dict]:
        """
        从对话中提取记忆

        让 AI 分析对话内容，提取值得记住的信息。

        返回格式：
            [
                {"key": "学习方向", "value": "用户正在学习 FastAPI", "type": "fact", "importance": 3},
                {"key": "职业目标", "value": "想成为后端工程师", "type": "goal", "importance": 5},
            ]
        """
        system_prompt = """你是一个记忆提取助手。分析以下对话，提取值得长期记住的信息。

返回 JSON 数组，每个元素包含：
- key: 关键词（简短）
- value: 记忆内容（详细）
- type: 类型（fact/preference/summary/goal）
- importance: 重要程度（1-5）

只提取真正重要的信息，不要提取闲聊内容。
如果没有值得记住的信息，返回空数组 []。

示例输出：
[
    {"key": "学习方向", "value": "用户正在学习 FastAPI 框架", "type": "fact", "importance": 3},
    {"key": "职业目标", "value": "3个月内找到后端开发工作", "type": "goal", "importance": 5}
]"""

        result = await self.chat(
            messages=[{"role": "user", "content": f"对话内容：\n{conversation_text}"}],
            system=system_prompt,
            max_tokens=1000,
        )

        # 解析 JSON 响应
        import json
        try:
            # 尝试从响应中提取 JSON
            content = result["content"].strip()
            # 如果响应被包裹在 ```json ... ``` 中
            if content.startswith("```"):
                content = content.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            return json.loads(content)
        except (json.JSONDecodeError, IndexError):
            return []
