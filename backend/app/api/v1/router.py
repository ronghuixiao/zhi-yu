"""路由汇总"""

from fastapi import APIRouter
from app.api.v1.endpoints import auth, documents, search, chat, categories, quiz, logs

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["认证"])
api_router.include_router(documents.router, prefix="/documents", tags=["文档管理"])
api_router.include_router(search.router, prefix="/search", tags=["搜索"])
api_router.include_router(chat.router, prefix="/chat", tags=["AI 对话"])
api_router.include_router(categories.router, prefix="/categories", tags=["分类浏览"])
api_router.include_router(quiz.router, prefix="/quiz", tags=["复习测验"])
api_router.include_router(logs.router, prefix="/logs", tags=["可观测日志"])
