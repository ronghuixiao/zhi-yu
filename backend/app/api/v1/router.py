"""
路由汇总

=== 这个文件做什么？ ===
把所有模块的路由组织在一起，统一设置前缀和标签。

=== 路由组织结构 ===
/api/v1/
├── /auth/          → 认证接口（注册、登录）
├── /documents/     → 文档管理（CRUD）
├── /search/        → 搜索接口
├── /chat/          → AI 对话
└── /memories/      → 记忆管理（后面加）

=== API 版本控制 ===
为什么有 /v1/？
- 当 API 有重大变更时，可以发布 /v2/，不影响使用 /v1/ 的客户端
- 客户端可以逐步迁移到新版本
"""

from fastapi import APIRouter

from app.api.v1.endpoints import auth, documents, search, chat

# 创建总路由
api_router = APIRouter()

# 注册各模块的路由
# prefix: URL 前缀
# tags: API 文档中的分组标签（显示在 Swagger UI 中）
api_router.include_router(
    auth.router,
    prefix="/auth",
    tags=["认证"],
)

api_router.include_router(
    documents.router,
    prefix="/documents",
    tags=["文档管理"],
)

api_router.include_router(
    search.router,
    prefix="/search",
    tags=["搜索"],
)

api_router.include_router(
    chat.router,
    prefix="/chat",
    tags=["AI 对话"],
)
