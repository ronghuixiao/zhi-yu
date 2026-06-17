"""
用户相关的请求/响应模型（Schema）

=== 这个文件做什么？ ===
定义 API 接收和返回的数据格式。

=== Schema vs Model 的区别 ===
- Model（models/user.py）：定义数据库表结构
- Schema（这个文件）：定义 API 的请求/响应格式

为什么要分开？
1. 数据库可能有敏感字段（hashed_password），不能返回给前端
2. 创建用户时需要的字段（password）和数据库存储的不一样（hashed_password）
3. 响应格式可能和数据库结构不同（比如不返回密码）

=== Pydantic 的作用 ===
Pydantic 会自动验证数据：
- 类型不对 → 报错（比如 email 传了数字）
- 缺少必填字段 → 报错
- 多余的字段 → 自动忽略（默认行为）

FastAPI 用这些 Schema 来：
1. 验证请求体（Body）
2. 序列化响应（把 Python 对象转成 JSON）
3. 生成 API 文档（字段名、类型、描述都会显示在 Swagger UI 中）
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


# === 请求模型（前端发给后端的数据）===

class UserRegister(BaseModel):
    """
    注册请求体

    用户注册时需要提供：
    - username: 用户名（2-50个字符）
    - email: 邮箱
    - password: 密码（6-100个字符，不能太短）
    """
    username: str = Field(
        min_length=2,
        max_length=50,
        description="用户名",
        examples=["zhangsan"]
    )
    email: str = Field(
        max_length=100,
        description="邮箱地址",
        examples=["zhangsan@example.com"]
    )
    password: str = Field(
        min_length=6,
        max_length=100,
        description="密码",
        examples=["mypassword123"]
    )


class UserLogin(BaseModel):
    """
    登录请求体

    登录可以用用户名或邮箱，所以我们两个字段都接受
    """
    username: str = Field(
        description="用户名或邮箱",
        examples=["zhangsan"]
    )
    password: str = Field(
        description="密码",
        examples=["mypassword123"]
    )


class UserUpdate(BaseModel):
    """
    更新用户信息请求体

    所有字段都是可选的——只传需要修改的字段
    """
    username: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=50,
        description="新用户名"
    )
    email: Optional[str] = Field(
        default=None,
        max_length=100,
        description="新邮箱"
    )
    agent_name: Optional[str] = Field(
        default=None,
        max_length=50,
        description="AI 精灵的新名字"
    )
    agent_personality: Optional[str] = Field(
        default=None,
        max_length=500,
        description="AI 精灵的新性格"
    )


# === 响应模型（后端返回给前端的数据）===

class UserResponse(BaseModel):
    """
    用户信息响应体

    注意：不包含 hashed_password！
    密码永远不能通过 API 返回给前端。
    """
    id: str
    username: str
    email: str
    agent_name: Optional[str] = None
    agent_personality: Optional[str] = None
    created_at: datetime

    class Config:
        # 告诉 Pydantic：即使输入是 SQLModel 对象，也能转成 JSON
        # 这是 Pydantic V1 的写法，V2 用 model_config
        from_attributes = True


class TokenResponse(BaseModel):
    """
    登录成功响应体

    返回 JWT Token 和用户信息
    前端拿到 Token 后，存在 localStorage 或 Cookie 中
    之后每次请求都在请求头带上：Authorization: Bearer <token>
    """
    access_token: str = Field(description="JWT Token")
    token_type: str = Field(default="bearer", description="Token 类型")
    user: UserResponse = Field(description="用户信息")
