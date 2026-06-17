"""
数据库会话管理模块

=== 核心概念：什么是数据库会话（Session）？ ===
想象你去图书馆借书：
1. 你先去前台"登记"（创建 session）
2. 你可以借书、还书、查询（执行数据库操作）
3. 最后你要"签退"（关闭 session）

在 Web 应用中：
- 每个请求都会创建一个 session
- 请求处理完后 session 自动关闭
- 这样每个请求都有独立的"数据库连接"，互不干扰

=== 什么是 async session？ ===
普通 session：发出 SQL 后，程序傻等数据库返回
async session：发出 SQL 后，程序可以去处理其他请求，数据库返回后再继续
这就是"异步"的好处——同样的服务器能处理更多并发请求
"""

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlmodel import SQLModel

from app.core.config import settings

# 创建异步数据库引擎
# 参数解释：
# - settings.DATABASE_URL: 数据库连接地址
# - echo=settings.DEBUG: 开发模式下打印所有 SQL 语句（方便调试）
# - future=True: 使用 SQLAlchemy 2.0 风格
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    future=True,
)

# 创建异步会话工厂
# async_sessionmaker 就像一个"会话生产机器"
# 每次调用 session_factory() 就生产一个新的数据库会话
# expire_on_commit=False: 提交后不自动过期对象（避免访问已提交数据时重新查询）
session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_session():
    """
    获取数据库会话的依赖函数

    这是一个"生成器函数"，用 yield 而不是 return
    为什么？因为 FastAPI 的 Depends 系统支持生成器：
    1. yield 之前的代码在请求开始时执行（创建 session）
    2. yield 的值传给路由函数使用
    3. yield 之后的代码在请求结束后执行（关闭 session）

    这样就实现了"自动管理 session 的生命周期"
    """
    async with session_factory() as session:
        try:
            yield session
            # 如果没有异常，提交事务
            await session.commit()
        except Exception:
            # 如果有异常，回滚事务（撤销所有未提交的更改）
            await session.rollback()
            raise
        finally:
            # 无论成功还是失败，都关闭 session
            await session.close()


async def init_db():
    """
    初始化数据库

    这个函数会在应用启动时调用
    它会根据 SQLModel 中定义的模型创建所有表

    注意：生产环境应该用 Alembic 迁移，而不是自动建表
    这里只是为了开发方便（快速启动，不用手动建表）
    """
    # 导入所有模型 → 这样 SQLModel.metadata 知道有哪些表
    # 如果不导入，SQLModel 就不知道有这些表，create_all 就不会创建它们
    from app.models import User, Document, Conversation, Message, Memory  # noqa: F401

    async with engine.begin() as conn:
        # create_all: 如果表不存在就创建，已存在就跳过
        # run_sync: 因为 SQLAlchemy 的 create_all 是同步的，需要包装成异步
        await conn.run_sync(SQLModel.metadata.create_all)
