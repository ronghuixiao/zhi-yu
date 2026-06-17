"""
用户数据模型

=== 这个文件做什么？ ===
定义"用户"在数据库中长什么样。
SQLModel 会根据这个类自动创建数据库表。

=== 核心概念：ORM（对象关系映射）===
ORM 让你用 Python 类来操作数据库，不用写 SQL：
- 类 = 表
- 类的属性 = 表的列
- 类的实例 = 表中的一行数据

比如：
    user = User(username="zhangsan", email="zhangsan@example.com")
    session.add(user)  →  INSERT INTO users (username, email) VALUES ('zhangsan', 'zhangsan@example.com')

=== 为什么用 UUID 而不是自增 ID？ ===
1. UUID 全球唯一，不会泄露用户数量（自增 ID 能猜到有多少用户）
2. 分布式系统友好（多个数据库不会冲突）
3. 安全性更好（不能通过 ID 遍历所有用户）
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import SQLModel, Field


class User(SQLModel, table=True):
    """
    用户表

    table=True 告诉 SQLModel：这是一个数据库表，不是普通的 Pydantic 模型

    字段设计原则：
    - id: 主键，UUID 格式
    - username: 用户名，唯一，用于登录和公开展示
    - email: 邮箱，唯一，用于登录和找回密码
    - hashed_password: 加密后的密码（永远不存明文！）
    - agent_name: AI 精灵的名字（个性化配置）
    - agent_personality: AI 精灵的性格描述
    - created_at: 注册时间
    - updated_at: 最后更新时间
    """

    # 表名：默认是类名的小写（user），可以自定义
    __tablename__ = "users"

    # --- 主键 ---
    # UUID 格式，用 Python 的 uuid.uuid4() 生成
    # default_factory 确保每次创建用户都生成新的 UUID
    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
        max_length=36,
        description="用户唯一标识（UUID）"
    )

    # --- 基本信息 ---
    # 用户名：用于登录和公开展示
    # unique=True: 数据库层面保证不重复
    # index=True: 创建索引，加快查询速度
    username: str = Field(
        unique=True,
        index=True,
        min_length=2,
        max_length=50,
        description="用户名（2-50个字符）"
    )

    # 邮箱：用于登录和通知
    email: str = Field(
        unique=True,
        index=True,
        max_length=100,
        description="邮箱地址"
    )

    # 加密后的密码
    # 这个字段不会出现在 API 响应中（用 Pydantic 的 exclude 控制）
    hashed_password: str = Field(
        max_length=255,
        description="加密后的密码"
    )

    # --- AI 精灵配置 ---
    # 用户可以给自己的 AI 精灵起名字、设定性格
    # Optional 表示可以为空
    agent_name: Optional[str] = Field(
        default="小知",
        max_length=50,
        description="AI 精灵的名字"
    )

    agent_personality: Optional[str] = Field(
        default="友善、耐心、乐于助人的知识助手",
        max_length=500,
        description="AI 精灵的性格描述"
    )

    # --- 时间戳 ---
    # datetime.utcnow: UTC 时间（全球统一，不受时区影响）
    # 前端显示时再转换为用户本地时间
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="注册时间"
    )

    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="最后更新时间"
    )
