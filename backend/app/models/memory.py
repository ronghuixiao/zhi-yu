"""
Agent 记忆数据模型

=== 这个文件做什么？ ===
定义 AI 精灵的"长期记忆"在数据库中的结构。

=== 什么是 Agent 记忆？ ===
AI 模型本身没有记忆——每次对话都是从零开始。
所以我们需要自己实现记忆系统，让 AI 能"记住"和你相关的事情。

记忆分为两种：
1. 短期记忆：当前对话的上下文（存在对话历史中，不需要这个表）
2. 长期记忆：跨对话的持久信息（存在这个表中）

=== 记忆类型 ===
- fact: 事实（你告诉 AI 的客观信息）
  例："我在学习 FastAPI"、"我的目标是成为后端工程师"
- preference: 偏好（你的喜好和习惯）
  例："喜欢简洁的代码风格"、"每天早上学习"
- summary: 总结（AI 从对话中提取的关键信息）
  例："用户最近在研究 RAG 技术，遇到了文档分块的问题"
- goal: 目标（你的人生/学习目标）
  例："3 个月内找到后端开发工作"

=== 记忆如何使用？ ===
每次对话开始时：
1. 根据用户的问题，检索相关的记忆
2. 把记忆作为上下文传给 AI
3. AI 就能"记住"你之前说过的所有事情

这就是 RAG（检索增强生成）在记忆系统中的应用。
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import Text, Integer


class Memory(SQLModel, table=True):
    """
    Agent 记忆表

    存储 AI 精灵从对话中提取的长期记忆。
    每条记忆都有类型、重要程度和关键词，方便检索。
    """

    __tablename__ = "memories"

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
        max_length=36,
        description="记忆唯一标识"
    )

    # 外键：每条记忆属于一个用户
    user_id: str = Field(
        index=True,
        max_length=36,
        description="所属用户 ID"
    )

    # 记忆的关键词（用于检索）
    # 例如："Python 学习"、"职业目标"
    key: str = Field(
        max_length=100,
        index=True,
        description="记忆关键词（用于检索）"
    )

    # 记忆的详细内容
    # 例如："用户正在学习 FastAPI，已经掌握了基础路由和数据库操作"
    value: str = Field(
        sa_column=Column(Text),
        description="记忆的详细内容"
    )

    # 记忆类型：fact / preference / summary / goal
    memory_type: str = Field(
        default="fact",
        max_length=20,
        index=True,
        description="记忆类型：fact/preference/summary/goal"
    )

    # 重要程度：1-5
    # 5: 非常重要（职业目标、核心偏好）
    # 3: 一般重要（学习进度、项目状态）
    # 1: 不太重要（临时想法、闲聊内容）
    # 用途：检索时优先返回重要程度高的记忆
    importance: int = Field(
        default=3,
        sa_column=Column(Integer, default=3),
        description="重要程度（1-5）"
    )

    # 时间戳
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="记忆创建时间"
    )

    # 最后一次被使用（检索到）的时间
    # 用途：清理长期没被用到的记忆（可能已经过时了）
    last_used_at: Optional[datetime] = Field(
        default=None,
        description="最后一次被检索到的时间"
    )
