"""
依赖注入模块

=== 这个文件做什么？ ===
定义 FastAPI 的"依赖"——可复用的组件，自动注入到路由函数中。

=== 什么是依赖注入（Dependency Injection）？ ===
想象你去餐厅吃饭：
- 你只需要说"我要一份牛排"（声明依赖）
- 厨房会帮你准备食材、烹饪、装盘（自动注入）
- 你不需要自己去买菜、开火、洗碗

FastAPI 的 Depends 就是这个机制：
- 路由函数声明需要什么（比如"当前用户"）
- FastAPI 自动调用依赖函数，把结果传给路由函数
- 路由函数直接用就行，不用关心怎么获取的

=== 这个文件的依赖 ===
1. get_current_user: 从请求中提取 Token，验证并返回当前用户
   - 路由函数只需要写: current_user: User = Depends(get_current_user)
   - FastAPI 自动处理 Token 验证、错误返回等

=== 面试考点 ===
Q: 为什么用依赖注入而不是直接在路由里写逻辑？
A: 1. 复用性：多个路由都需要认证，写一次就行
   2. 可测试性：测试时可以轻松替换依赖（mock）
   3. 关注点分离：路由只关心业务逻辑，认证逻辑独立管理
"""

from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import decode_access_token
from app.db.session import get_session
from app.models.user import User

# HTTPBearer: FastAPI 内置的安全方案
# 它会自动从请求头 Authorization: Bearer <token> 中提取 Token
# auto_error=True: 如果没有 Token，自动返回 401 错误
security_scheme = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
    session: AsyncSession = Depends(get_session),
) -> User:
    """
    获取当前登录用户的依赖函数

    这是整个认证系统的核心！

    工作流程：
    1. 从请求头取出 Token（HTTPBearer 自动完成）
    2. 解码 Token，提取用户 ID
    3. 从数据库查询用户
    4. 返回用户对象

    用法（在路由函数中）：
        @router.get("/me")
        async def get_me(current_user: User = Depends(get_current_user)):
            return current_user

    错误处理：
    - Token 无效或过期 → 401 Unauthorized
    - 用户不存在 → 401 Unauthorized（不能用 404，会泄露用户是否存在）
    """
    # 从 Token 中提取用户 ID
    # credentials.credentials 就是 Token 字符串
    payload = decode_access_token(credentials.credentials)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token 无效或已过期",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 从 payload 中取出用户 ID
    # 我们生成 Token 时把用户 ID 放在 "sub" 字段
    user_id: Optional[str] = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token 中缺少用户信息",
        )

    # 从数据库查询用户
    from sqlmodel import select
    statement = select(User).where(User.id == user_id)
    result = await session.exec(statement)
    user = result.first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在",
        )

    return user
