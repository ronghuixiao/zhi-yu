"""
配置管理模块

=== 为什么要单独管理配置？ ===
1. 安全性：密码、密钥不能写死在代码里（代码会提交到 git）
2. 灵活性：不同环境（开发/测试/生产）用不同配置
3. 可维护性：所有配置集中在一个地方，改起来方便

=== Pydantic Settings 的工作方式 ===
1. 定义一个类，声明你需要哪些配置项和它们的类型
2. 它会自动从环境变量或 .env 文件中读取值
3. 如果类型不对（比如端口填了字母），启动时就会报错
"""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """
    应用配置类

    每个属性都是一个配置项，下面的 model_config 告诉 Pydantic：
    - 从 .env 文件读取配置
    - 忽略大小写（DATABASE_URL 和 database_url 都能识别）
    """

    # --- 应用基础配置 ---
    APP_NAME: str = "LifeTrail"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True  # 开发模式，生产环境要关掉

    # --- 数据库配置 ---
    # PostgreSQL 连接格式: postgresql+asyncpg://用户名:密码@主机:端口/数据库名
    # 生产环境的值从 .env 文件读取，这里只是默认值（本地开发用）
    DATABASE_URL: str = "postgresql+asyncpg://zhiyu:1234@localhost:5432/zhiyu"

    # 同步数据库 URL（用于 Alembic 迁移，迁移工具不支持异步驱动）
    DATABASE_URL_SYNC: str = "postgresql://zhiyu:1234@localhost:5432/zhiyu"

    # --- Redis 配置 ---
    # 格式: redis://:密码@主机:端口/数据库号
    # 如果 Redis 没密码: redis://localhost:6379/0
    # 如果 Redis 有密码: redis://:密码@localhost:6379/0
    REDIS_URL: str = "redis://:123321@localhost:6379/0"

    # --- JWT 认证配置 ---
    # SECRET_KEY: 用来签名 JWT 的密钥，必须保密！
    # 生产环境要用一个长的随机字符串，可以用 openssl rand -hex 32 生成
    SECRET_KEY: str = "your-super-secret-key-change-this-in-production"

    # ALGORITHM: JWT 的签名算法，HS256 是最常用的对称加密算法
    ALGORITHM: str = "HS256"

    # ACCESS_TOKEN_EXPIRE_MINUTES: Token 过期时间（分钟）
    # 30 天 = 30 * 24 * 60 = 43200 分钟
    # 为什么设这么长？这是个人项目，频繁登录体验不好
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 43200

    # --- AI 配置 ---
    # LLM 提供商：ollama（本地部署，零成本）或 claude（云端 API，按量付费）
    LLM_PROVIDER: str = "ollama"

    # Ollama 配置（本地模型）
    # Ollama API 地址（Docker 部署时用宿主机地址）
    OLLAMA_URL: str = "http://localhost:11434"
    # 对话模型（qwen2.5:1.5b 约 1GB，4G 内存可跑）
    OLLAMA_MODEL: str = "qwen2.5:1.5b"
    # 向量化模型（nomic-embed-text 约 274MB，768 维）
    OLLAMA_EMBEDDING_MODEL: str = "nomic-embed-text"

    # Claude API 密钥（当 LLM_PROVIDER=claude 时需要）
    ANTHROPIC_API_KEY: Optional[str] = None

    # OpenAI API 密钥（可选，用于 Embedding，当 LLM_PROVIDER=claude 时使用）
    OPENAI_API_KEY: Optional[str] = None

    # Claude 模型（当 LLM_PROVIDER=claude 时使用）
    AI_MODEL_DAILY: str = "claude-haiku-4-5-20251001"
    AI_MODEL_DEEP: str = "claude-sonnet-4-6"

    # --- 文件上传配置 ---
    UPLOAD_DIR: str = "./uploads"  # 上传文件存储目录
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 最大文件大小：10MB

    # --- CORS 配置 ---
    # CORS: 跨域资源共享，控制哪些前端域名可以访问你的 API
    # 开发时允许 localhost:3000（Next.js 默认端口）
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # model_config 告诉 Pydantic Settings 从哪里读取配置
    model_config = {
        "env_file": ".env",  # 从 .env 文件读取
        "env_file_encoding": "utf-8",
        "case_sensitive": False,  # 不区分大小写
    }


# 创建全局配置实例
# 在整个项目中，通过 from app.core.config import settings 来使用
settings = Settings()
