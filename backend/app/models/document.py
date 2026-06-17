"""
文档/笔记数据模型（改进版）

=== 改进内容 ===
1. 新增 category 字段：AI 自动分类或用户手动指定
2. 新增 embedding 字段：存储向量（pgvector），用于语义搜索
3. 去掉了 is_public（后面单独做公开功能）
4. 支持向量检索 + 关键词检索的混合搜索

=== 向量化策略 ===
文档保存时异步生成 embedding，存入数据库。
用 PostgreSQL 的 pgvector 扩展做向量检索。
不需要额外的向量数据库（Milvus 等），减少运维复杂度。

=== 分类系统 ===
分类是层级化的：大类 → 小类
比如：技术/后端/Redis、技术/前端/React、读书/技术书籍
AI 会自动判断文档属于哪个分类，用户也可以手动修改。
"""

import uuid
from datetime import datetime
from typing import Optional, List

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import Text, JSON, LargeBinary


class Document(SQLModel, table=True):
    """
    文档表

    核心改进：
    - category: 分类路径（如 "技术/后端/Redis"）
    - embedding: 向量数据（1536 维，用于语义搜索）
    """

    __tablename__ = "documents"

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
        max_length=36,
        description="文档唯一标识"
    )

    user_id: str = Field(
        index=True,
        max_length=36,
        description="所属用户 ID"
    )

    title: str = Field(
        max_length=200,
        description="文档标题"
    )

    content: str = Field(
        default="",
        sa_column=Column(Text, default=""),
        description="文档内容（支持 Markdown）"
    )

    doc_type: str = Field(
        default="note",
        max_length=20,
        index=True,
        description="文档类型：note/article/bookmark/idea/log"
    )

    # --- 分类系统 ---
    # 分类路径：用 / 分隔的层级结构
    # 例如："技术/后端/Redis"、"读书/认知/思维模型"
    # AI 会自动判断分类，用户也可以手动修改
    category: str = Field(
        default="未分类",
        max_length=200,
        index=True,
        description="分类路径（如 '技术/后端/Redis'）"
    )

    tags: List[str] = Field(
        default=[],
        sa_column=Column(JSON, default=[]),
        description="标签列表"
    )

    summary: Optional[str] = Field(
        default=None,
        max_length=500,
        description="文档摘要"
    )

    # --- 向量存储 ---
    # embedding: 文档内容的向量表示，用于语义搜索
    # 存储为 bytes（float32 数组的二进制形式）
    # 维度取决于使用的 embedding 模型：
    # - OpenAI text-embedding-3-small: 1536 维
    # - 本地模型（如 BGE）: 768 或 1024 维
    # 我们用 1536 维（兼容 OpenAI）
    embedding: Optional[bytes] = Field(
        default=None,
        sa_column=Column(LargeBinary, default=None),
        description="文档向量（float32 数组的二进制形式）"
    )

    view_count: int = Field(default=0, description="阅读次数")

    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="创建时间"
    )

    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="最后更新时间"
    )


class Category(SQLModel, table=True):
    """
    分类表

    记录用户所有的分类，方便浏览和管理。
    这个表的数据是从 documents 表中聚合出来的。
    比如用户有 3 篇文档的 category 是 "技术/后端/Redis"，
    这里就会有一条记录：path="技术/后端/Redis", count=3

    用途：
    1. 前端展示分类树（左侧导航）
    2. 按分类浏览文档
    3. 分类统计
    """

    __tablename__ = "categories"

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
        max_length=36,
    )

    user_id: str = Field(index=True, max_length=36, description="所属用户 ID")

    # 分类完整路径："技术/后端/Redis"
    path: str = Field(max_length=200, index=True, description="分类路径")

    # 该分类下的文档数量
    document_count: int = Field(default=0, description="文档数量")

    # 分类描述（AI 自动生成或用户填写）
    description: Optional[str] = Field(
        default=None, max_length=500, description="分类描述"
    )

    created_at: datetime = Field(default_factory=datetime.utcnow)
