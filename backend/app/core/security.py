"""
安全模块 — JWT 和密码加密

=== 这个文件做什么？ ===
实现用户认证的两个核心功能：
1. 密码加密：用户注册时把明文密码变成不可逆的密文
2. JWT Token：用户登录后生成一个"通行证"，之后每次请求带上它

=== 密码加密流程 ===
注册时：
    明文密码 "123456"
        → bcrypt 加密
        → "$2b$12$LJ3m4ys3Lz0YBNourxZMie..."（存入数据库）

登录时：
    用户输入 "123456"
        → bcrypt 验证（和数据库中的密文比对）
        → 匹配成功 → 登录成功

为什么用 bcrypt 而不是 md5/sha256？
    bcrypt 故意算得很慢（约 100ms），让暴力破解不现实
    md5/sha256 太快了，1 秒能算几十亿次，不安全

=== JWT Token 流程 ===
登录成功后：
    服务端生成 Token（包含用户 ID、过期时间）
        → 用 SECRET_KEY 签名
        → 返回给客户端

客户端每次请求：
    把 Token 放在请求头：Authorization: Bearer <token>

服务端收到请求：
    取出 Token → 用 SECRET_KEY 验证签名 → 提取用户 ID → 知道是谁的请求

=== Token 结构 ===
JWT 由三部分组成，用 . 分隔：
    header.payload.signature

header: {"alg": "HS256", "typ": "JWT"}
payload: {"sub": "用户ID", "exp": 过期时间}
signature: 用 SECRET_KEY 对 header+payload 签名

任何一部分被篡改，签名验证就会失败。
"""

from datetime import datetime, timedelta
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings


# === 密码加密工具 ===
# CryptContext 是 passlib 的核心类，配置加密算法
# schemes=["bcrypt"]: 使用 bcrypt 算法
# deprecated="auto": 如果以后换了算法，旧密码自动标记为"需要升级"
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """
    把明文密码加密成密文

    用法：
        hashed = hash_password("123456")
        # 结果: "$2b$12$LJ3m4ys3Lz0YBNourxZMie..."

    注意：这个过程不可逆！
    你不能从密文反推出明文，只能验证："这个密文是不是 123456 加密出来的？"
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    验证明文密码和密文是否匹配

    用法：
        is_valid = verify_password("123456", "$2b$12$LJ3m4ys3...")
        # 结果: True 或 False
    """
    return pwd_context.verify(plain_password, hashed_password)


# === JWT Token 工具 ===

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    生成 JWT Token

    参数：
        data: 要编码到 Token 中的数据（通常是 {"sub": "用户ID"}）
        expires_delta: 过期时间间隔（默认用配置中的值）

    返回：
        JWT Token 字符串

    工作流程：
        1. 复制 data（避免修改原数据）
        2. 设置过期时间（当前时间 + 过期间隔）
        3. 用 SECRET_KEY 和 ALGORITHM 签名
        4. 返回 Token 字符串

    面试考点：
        Q: JWT 的 payload 是加密的吗？
        A: 不是！JWT 只是 Base64 编码，任何人都能解码看到内容。
           所以不要在 JWT 中放敏感信息（比如密码）。
           JWT 的安全性在于"签名"——如果内容被篡改，签名验证会失败。
    """
    to_encode = data.copy()

    # 设置过期时间
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire})

    # jwt.encode: 用密钥和算法生成 Token
    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM
    )
    return encoded_jwt


def decode_access_token(token: str) -> Optional[dict]:
    """
    解码并验证 JWT Token

    参数：
        token: JWT Token 字符串

    返回：
        解码后的数据字典，或 None（验证失败时）

    验证内容：
        1. 签名是否正确（没被篡改）
        2. 是否过期
        3. 格式是否正确

    面试考点：
        Q: Token 过期了怎么办？
        A: 两种方案：
           1. 简单方案：让用户重新登录（我们用这个）
           2. 复杂方案：用 Refresh Token 续期（大项目用）
    """
    try:
        # jwt.decode: 验证签名并解码
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        return payload
    except JWTError:
        # 验证失败（签名错误、过期、格式错误等）
        return None
