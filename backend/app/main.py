"""
LifeTrail 后端入口文件

=== 这个文件做什么？ ===
这是整个后端应用的起点。就像一家公司的前台：
1. 接待所有来访者（接收 HTTP 请求）
2. 把来访者引导到正确的部门（路由分发）
3. 提供一些公共服务（CORS、异常处理、生命周期管理）

=== FastAPI 的核心概念 ===
- 路由（Route）：URL 和处理函数的映射关系
  比如 GET /api/articles 对应 get_articles() 函数
- 中间件（Middleware）：在请求到达路由之前/之后执行的代码
  比如 CORS 中间件检查请求是否来自允许的域名
- 依赖注入（Dependency Injection）：FastAPI 的杀手锏
  路由函数需要什么资源（数据库、认证），声明一下就行，FastAPI 自动提供
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.db.session import init_db


# === 生命周期管理 ===
# FastAPI 支持"启动时"和"关闭时"执行特定代码
# 比如：启动时连接数据库，关闭时断开连接
# asynccontextmanager 让我们可以用 async with 的方式管理生命周期

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理器

    yield 之前的代码 = 启动时执行
    yield 之后的代码 = 关闭时执行

    这种设计的好处：
    - 启动时初始化资源（数据库连接、Redis 连接）
    - 运行时处理请求
    - 关闭时清理资源（释放连接池、保存状态）
    """
    # === 启动阶段 ===
    print(f"🚀 {settings.APP_NAME} v{settings.APP_VERSION} 正在启动...")

    # 初始化数据库（创建表等）
    await init_db()
    print("✅ 数据库初始化完成")

    # 这里 yield 把控制权交给 FastAPI，让它开始处理请求
    yield

    # === 关闭阶段 ===
    print(f"🛑 {settings.APP_NAME} 正在关闭...")
    # 这里可以添加清理代码，比如关闭连接池


# === 创建 FastAPI 应用实例 ===
# 这是最核心的一行代码，创建了整个应用
app = FastAPI(
    title=settings.APP_NAME,           # API 文档的标题
    version=settings.APP_VERSION,       # API 版本号
    description="人生迹 - 伴随一生的个人知识库系统",  # API 文档描述
    lifespan=lifespan,                  # 指定生命周期管理器
    # 这些信息会显示在自动生成的 API 文档中
    # 访问 http://localhost:8000/docs 就能看到
)


# === CORS 中间件配置 ===
# 什么是 CORS？
# 浏览器的安全机制：默认不允许前端（localhost:3000）访问后端（localhost:8000）
# 因为它们的"源"（域名+端口）不同，这叫"同源策略"
# CORS 就是告诉浏览器："这些源是允许访问我的"
#
# 如果不配置 CORS，前端调用 API 时会报错：
# "Access to XMLHttpRequest at 'http://localhost:8000/api/articles'
#  from origin 'http://localhost:3000' has been blocked by CORS policy"
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,    # 允许哪些源访问
    allow_credentials=True,                  # 允许携带 Cookie
    allow_methods=["*"],                     # 允许所有 HTTP 方法（GET/POST/PUT/DELETE）
    allow_headers=["*"],                     # 允许所有请求头
)


# === 根路由 ===
# 这是最简单的一个路由，访问根路径时返回欢迎信息
# GET http://localhost:8000/ 会返回下面的 JSON
@app.get("/")
async def root():
    """
    根路由 - 健康检查用

    为什么需要这个？
    1. 验证服务是否正常运行
    2. 负载均衡器可以用它来检查服务健康状态
    3. 给第一次访问的人一个友好提示
    """
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "message": "欢迎使用人生迹 API 🌱",
        "docs": "/docs",           # Swagger UI 文档地址
        "redoc": "/redoc",         # ReDoc 文档地址（另一种风格）
    }


# === 注册路由 ===
# 后面我们会创建各个模块的路由文件，在这里注册
# 路由就像"分机号"，把不同的 URL 分发给不同的处理函数
#
# 示例（后面会取消注释）：
# from app.api.v1.router import api_router
# app.include_router(api_router, prefix="/api/v1")
# 这样所有 /api/v1/* 的请求都会被 api_router 处理


# === 直接运行入口 ===
# 当你执行 python app/main.py 时，会启动 uvicorn 服务器
# 但通常我们用 uvicorn 命令来启动（更灵活）
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",       # 指定应用位置：文件路径:变量名
        host="0.0.0.0",       # 监听所有网络接口（不只是 localhost）
        port=8000,             # 监听端口
        reload=settings.DEBUG, # 开发模式下开启热重载（改代码自动重启）
    )
