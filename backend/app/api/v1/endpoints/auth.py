"""
认证接口 — 注册、登录、获取用户信息

=== 这个文件做什么？ ===
实现用户认证相关的 API 接口。

=== RESTful API 设计规范 ===
- POST /api/v1/auth/register → 注册新用户
- POST /api/v1/auth/login → 用户登录
- GET  /api/v1/auth/me → 获取当前用户信息（需要登录）

命名规范：
- 用名词（auth）而不是动词（doLogin）
- 用 HTTP 方法表示动作：
  - POST = 创建（注册、登录）
  - GET = 读取（获取用户信息）
  - PUT = 更新
  - DELETE = 删除

=== HTTP 状态码 ===
- 200: 成功
- 201: 创建成功（注册）
- 400: 请求格式错误（比如缺少字段）
- 401: 未认证（Token 无效或没有 Token）
- 409: 冲突（用户名或邮箱已存在）
- 500: 服务器内部错误
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select

from app.core.security import hash_password, verify_password, create_access_token
from app.core.deps import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.schemas.user import UserRegister, UserLogin, UserResponse, TokenResponse

# APIRouter: 路由组，把相关的接口组织在一起
# prefix 和 tags 在 router.py 中统一设置
router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    body: UserRegister,
    session: AsyncSession = Depends(get_session),
):
    """
    用户注册

    流程：
    1. 检查用户名是否已存在
    2. 检查邮箱是否已存在
    3. 加密密码
    4. 创建用户
    5. 生成 Token 并返回

    请求体示例：
        {
            "username": "zhangsan",
            "email": "zhangsan@example.com",
            "password": "mypassword123"
        }

    响应体示例：
        {
            "access_token": "eyJhbGciOiJIUzI1NiIs...",
            "token_type": "bearer",
            "user": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "username": "zhangsan",
                "email": "zhangsan@example.com",
                ...
            }
        }

    Depends(get_session) 是什么？
        FastAPI 会自动调用 get_session() 获取数据库会话
        路由函数结束后，会话自动关闭（commit 或 rollback）
    """

    # --- 1. 检查用户名是否已存在 ---
    statement = select(User).where(User.username == body.username)
    result = await session.exec(statement)
    if result.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="用户名已被注册"
        )

    # --- 2. 检查邮箱是否已存在 ---
    statement = select(User).where(User.email == body.email)
    result = await session.exec(statement)
    if result.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="邮箱已被注册"
        )

    # --- 3. 创建用户 ---
    user = User(
        username=body.username,
        email=body.email,
        hashed_password=hash_password(body.password),
        # agent_name 和 agent_personality 使用默认值
    )

    # --- 4. 保存到数据库 ---
    session.add(user)
    await session.flush()
    # flush: 把更改发送到数据库（但还没 commit）
    # 这样 user.id 就会被填充（由数据库生成）
    # commit 在 get_session 的 yield 之后自动执行

    # --- 5. 生成 Token ---
    access_token = create_access_token(data={"sub": user.id})

    # --- 6. 返回 Token 和用户信息 ---
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
        # model_validate: 把 SQLModel 对象转成 Pydantic 对象
        # 这样可以排除 hashed_password 等敏感字段
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    body: UserLogin,
    session: AsyncSession = Depends(get_session),
):
    """
    用户登录

    流程：
    1. 根据用户名查找用户
    2. 验证密码
    3. 生成 Token 并返回

    安全考虑：
    - 错误信息故意模糊："用户名或密码错误"（不说具体哪个错了）
    - 这样攻击者无法通过错误信息判断用户名是否存在
    """

    # --- 1. 查找用户 ---
    # 支持用用户名或邮箱登录
    statement = select(User).where(
        (User.username == body.username) | (User.email == body.username)
    )
    result = await session.exec(statement)
    user = result.first()

    # --- 2. 验证密码 ---
    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误"
        )

    # --- 3. 生成 Token ---
    access_token = create_access_token(data={"sub": user.id})

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
):
    """
    获取当前用户信息

    这是一个"受保护的接口"——必须登录才能访问。
    Depends(get_current_user) 会自动：
    1. 从请求头取出 Token
    2. 验证 Token
    3. 查询用户
    4. 把用户对象传给 current_user

    如果 Token 无效，get_current_user 会直接抛出 401 错误，
    这个函数根本不会执行。
    """
    return UserResponse.model_validate(current_user)
