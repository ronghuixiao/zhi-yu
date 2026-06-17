"""
文档/笔记数据模型

=== 这个文件做什么？ ===
定义"文档"在数据库中的结构。
文档是知识库的核心——你学到的每一条知识都以文档的形式存储。

=== 文档类型设计 ===
我们支持多种文档类型，满足不同场景：
- note: 短笔记（快速记录一个想法）
- article: 长文章（系统性的学习笔记）
- bookmark: 书签（收藏的链接和简要说明）
- idea: 灵感（突然冒出的想法）
- log: 日志（记录某次学习/实践的过程）

为什么要区分类型？因为不同类型有不同的处理方式：
- 笔记可以快速创建
- 文章需要富文本编辑器
- 书签需要 URL 验证
- 灵感需要随机回顾

=== 标签系统 ===
标签用 JSON 数组存储，而不是单独的表。
为什么？简单项目用 JSON 就够了，不需要复杂的多对多关系。
如果以后标签需要更多功能（标签统计、标签树），再迁移到单独的表。

PostgreSQL 原生支持 JSON 类型，查询 JSON 数组也很方便：
    SELECT * FROM documents WHERE tags @> '["python"]'
"""

import uuid
from datetime import datetime
from typing import Optional, List

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import JSON, Text


class Document(SQLModel, table=True):
    """
    文档表

    这是知识库的核心表，存储所有文档/笔记。

    设计考虑：
    1. 内容用 Text 类型（不限长度），支持长文章
    2. 标签用 JSON 数组（灵活，不需要额外的表）
    3. 支持全文搜索（PostgreSQL 的 tsvector）
    4. 支持隐私分级（is_public 控制是否对外展示）
    """

    __tablename__ = "documents"

    # --- 主键 ---
    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
        max_length=36,
        description="文档唯一标识"
    )

    # --- 外键：关联到用户 ---
    # 每个文档属于一个用户
    # index=True: 频繁按用户查询文档，需要索引
    user_id: str = Field(
        index=True,
        max_length=36,
        description="所属用户 ID"
    )

    # --- 文档内容 ---
    title: str = Field(
        max_length=200,
        description="文档标题"
    )

    # Text 类型：不限长度，适合长文章
    # sa_column=Column(Text): 使用 SQLAlchemy 的 Column 来指定类型
    content: str = Field(
        default="",
        sa_column=Column(Text, default=""),
        description="文档内容（支持 Markdown）"
    )

    # 文档类型：note/article/bookmark/idea/log
    doc_type: str = Field(
        default="note",
        max_length=20,
        index=True,
        description="文档类型：note/article/bookmark/idea/log"
    )

    # 标签：JSON 数组，存储多个标签
    # 例如: ["python", "fastapi", "学习笔记"]
    # sa_column=Column(JSON): 使用 JSON 类型
    tags: List[str] = Field(
        default=[],
        sa_column=Column(JSON, default=[]),
        description="标签列表"
    )

    # --- 隐私控制 ---
    # is_public: 控制文档是否对外展示
    # True: 在公开展示页面可以看到
    # False: 只有自己能看到
    is_public: bool = Field(
        default=False,
        description="是否公开（公开展示页面可见）"
    )

    # --- 搜索优化 ---
    # 摘要：文章的简短描述，用于列表展示和搜索结果
    # 如果不填，自动取内容的前 200 个字符
    summary: Optional[str] = Field(
        default=None,
        max_length=500,
        description="文档摘要（列表展示用）"
    )

    # --- 统计 ---
    # 阅读次数：记录文档被查看了多少次
    view_count: int = Field(
        default=0,
        description="阅读次数"
    )

    # --- 时间戳 ---
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="创建时间"
    )

    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="最后更新时间"
    )
