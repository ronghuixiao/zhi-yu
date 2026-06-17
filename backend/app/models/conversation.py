"""
对话记录数据模型

=== 这个文件做什么？ ===
定义"对话"和"消息"在数据库中的结构。

=== 为什么需要存储对话历史？ ===
1. 上下文连续性：AI 需要知道之前聊了什么，才能给出连贯的回答
2. 历史回顾：你可以翻看以前和 AI 的对话
3. 记忆提取：从对话中提取关键信息存入长期记忆
4. 成本控制：记录每次调用消耗了多少 Token

=== 对话 vs 消息的关系 ===
一个对话（Conversation）包含多条消息（Message）
这是典型的一对多关系：
- 对话：1对多 → 消息
- 用户：1对多 → 对话

消息的角色（role）有三种：
- user: 你发的消息
- assistant: AI 回复的消息
- system: 系统消息（比如 AI 的人设提示词）

=== Token 是什么？ ===
Token 是大语言模型处理文本的最小单位。
- 1 个中文字 ≈ 1-2 个 Token
- 1 个英文单词 ≈ 1 个 Token
- 模型按 Token 计费，所以我们要记录消耗量
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import Text, Integer


class Conversation(SQLModel, table=True):
    """
    对话表

    每次和 AI 开始新的话题，就创建一个新的对话。
    对话可以有标题（自动生成或手动设置）。
    """

    __tablename__ = "conversations"

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
        max_length=36,
        description="对话唯一标识"
    )

    # 外键：每个对话属于一个用户
    user_id: str = Field(
        index=True,
        max_length=36,
        description="所属用户 ID"
    )

    # 对话标题
    # 可以由 AI 自动生成（根据对话内容总结），也可以手动修改
    title: str = Field(
        default="新对话",
        max_length=200,
        description="对话标题"
    )

    # 时间戳
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="创建时间"
    )

    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="最后更新时间"
    )


class Message(SQLModel, table=True):
    """
    消息表

    存储对话中的每一条消息。
    包括用户的消息、AI 的回复、系统提示词。
    """

    __tablename__ = "messages"

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
        max_length=36,
        description="消息唯一标识"
    )

    # 外键：每条消息属于一个对话
    conversation_id: str = Field(
        index=True,
        max_length=36,
        description="所属对话 ID"
    )

    # 消息角色：user / assistant / system
    # 这个字段告诉 API 这条消息是谁发的
    role: str = Field(
        max_length=20,
        description="消息角色：user（用户）/ assistant（AI）/ system（系统）"
    )

    # 消息内容：用 Text 类型支持长文本
    content: str = Field(
        sa_column=Column(Text),
        description="消息内容"
    )

    # --- 成本追踪 ---
    # 记录这次 API 调用用了哪个模型、消耗了多少 Token
    # 用途：
    # 1. 成本统计：看看这个月花了多少钱
    # 2. 性能分析：哪个模型效果好、哪个贵
    # 3. 调试：出了问题可以追溯用了什么模型
    model_used: Optional[str] = Field(
        default=None,
        max_length=50,
        description="使用的模型名称"
    )

    # 输入 Token 数（你发给 AI 的文本长度）
    input_tokens: int = Field(
        default=0,
        sa_column=Column(Integer, default=0),
        description="输入 Token 数量"
    )

    # 输出 Token 数（AI 回复的文本长度）
    output_tokens: int = Field(
        default=0,
        sa_column=Column(Integer, default=0),
        description="输出 Token 数量"
    )

    # 时间戳
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="消息发送时间"
    )
