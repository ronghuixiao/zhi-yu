"""
Agent 记忆数据模型（改进版）

=== 改进内容 ===
1. 去掉 importance 打分——所有记忆权重相同
2. AI 对每条记忆同等对待，不搞"重要程度"区分
3. 记忆就是记忆，不需要人为判断哪个更重要

=== 设计理念 ===
为什么去掉打分？
- 打分是主观的，AI 判断不准，用户也不想去打分
- 记忆的价值在于"被检索到"，而不是"被打高分"
- 混合检索（向量+关键词）+ 重排序本身就解决了"哪个更相关"的问题
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import Text


class Memory(SQLModel, table=True):
    """
    Agent 记忆表

    存储 AI 从对话中提取的长期记忆。
    所有权重相同，通过检索相关性来决定使用哪些。
    """

    __tablename__ = "memories"

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
        max_length=36,
    )

    user_id: str = Field(index=True, max_length=36, description="所属用户 ID")

    # 记忆的关键词
    key: str = Field(max_length=100, index=True, description="记忆关键词")

    # 记忆的详细内容
    value: str = Field(sa_column=Column(Text), description="记忆内容")

    # 记忆类型
    memory_type: str = Field(
        default="fact",
        max_length=20,
        index=True,
        description="类型：fact/preference/summary/goal"
    )

    # 向量（用于语义检索）
    embedding: Optional[bytes] = Field(
        default=None, description="记忆向量"
    )

    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_used_at: Optional[datetime] = Field(default=None)


class ToolCallLog(SQLModel, table=True):
    """
    工具调用日志表（可观测性）

    === 为什么需要这个？ ===
    AI Agent 不应该是黑盒。
    每次 AI 做出决策（检索文档、调用工具、生成回复），
    我们都要记录下来，让用户知道 AI 到底做了什么。

    记录的内容：
    - 什么时候调用了什么工具
    - 输入了什么参数
    - 返回了什么结果
    - 消耗了多少 Token
    - 耗时多久

    这样用户可以：
    1. 审计 AI 的行为（有没有乱来）
    2. 调试问题（为什么 AI 给了错误答案）
    3. 优化成本（哪个环节消耗 Token 最多）
    """

    __tablename__ = "tool_call_logs"

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
        max_length=36,
    )

    user_id: str = Field(index=True, max_length=36)
    conversation_id: Optional[str] = Field(default=None, index=True, max_length=36)

    # 工具名称
    tool_name: str = Field(
        max_length=50,
        index=True,
        description="工具名称：search_docs/recall_memory/generate_reply/..."
    )

    # 输入参数（JSON 格式）
    # 用 Text 类型，不限长度，存储完整的输入数据
    input_data: Optional[str] = Field(
        default=None,
        sa_column=Column(Text),
        description="输入参数（JSON，完整记录）"
    )

    # 输出结果（JSON 格式）
    # 存储完整的输出，包括检索到的记忆原文、文档内容、AI 回复等
    output_data: Optional[str] = Field(
        default=None,
        sa_column=Column(Text),
        description="输出结果（JSON，完整记录）"
    )

    # 耗时（毫秒）
    duration_ms: int = Field(default=0, description="耗时（毫秒）")

    # Token 消耗
    tokens_used: int = Field(default=0, description="Token 消耗")

    # 状态
    status: str = Field(
        default="success",
        max_length=20,
        description="状态：success/error/timeout"
    )

    # 错误信息（如果失败）
    error_message: Optional[str] = Field(
        default=None,
        sa_column=Column(Text),
        description="错误信息"
    )

    created_at: datetime = Field(default_factory=datetime.utcnow)
