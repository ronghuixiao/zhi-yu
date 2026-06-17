"""
Embedding 模块（支持 Ollama 本地模型 + OpenAI API）

=== 向量化模型推荐（4核4G 服务器）===
- nomic-embed-text：274MB，768 维，效果好，推荐
- all-minilm：23MB，384 维，更轻量但效果稍差
- bge-small：133MB，384 维，中文效果不错

=== Ollama Embedding API ===
POST http://localhost:11434/api/embed
{
    "model": "nomic-embed-text",
    "input": "要向量化的文本"
}
返回：
{
    "embeddings": [[0.1, -0.2, ...]]  // 768 维浮点数
}
"""

import struct
from typing import List
import httpx
from app.core.config import settings


# === 向量维度 ===
# 取决于使用的模型
# nomic-embed-text: 768 维
# all-minilm: 384 维
# OpenAI text-embedding-3-small: 1536 维
EMBEDDING_DIMENSION = 768  # 默认 nomic-embed-text


def float_list_to_bytes(embedding: List[float]) -> bytes:
    """浮点数列表 → 二进制 bytes"""
    return struct.pack(f'<{len(embedding)}f', *embedding)


def bytes_to_float_list(data: bytes) -> List[float]:
    """二进制 bytes → 浮点数列表"""
    return list(struct.unpack(f'<{len(data) // 4}f', data))


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """计算余弦相似度"""
    dot_product = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(x * x for x in b) ** 0.5
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot_product / (norm_a * norm_b)


class EmbeddingClient:
    """
    Embedding 客户端（支持 Ollama 和 OpenAI）

    根据配置自动选择后端：
    - LLM_PROVIDER=ollama → 用 Ollama 的 nomic-embed-text
    - LLM_PROVIDER=claude → 用 OpenAI 的 text-embedding-3-small
    """

    def __init__(self):
        self.provider = settings.LLM_PROVIDER

    async def get_embedding(self, text: str) -> List[float]:
        """获取单个文本的 embedding"""
        if not text or not text.strip():
            return [0.0] * EMBEDDING_DIMENSION

        if self.provider == "ollama":
            return await self._ollama_embedding(text)
        else:
            return await self._openai_embedding(text)

    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """批量获取 embedding"""
        if not texts:
            return []

        if self.provider == "ollama":
            return await self._ollama_embeddings(texts)
        else:
            return await self._openai_embeddings(texts)

    # ==================== Ollama 实现 ====================

    async def _ollama_embedding(self, text: str) -> List[float]:
        """
        Ollama 单文本 embedding

        API: POST http://localhost:11434/api/embed
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{settings.OLLAMA_URL}/api/embed",
                    json={
                        "model": settings.OLLAMA_EMBEDDING_MODEL,
                        "input": text[:8000],
                    },
                )
                response.raise_for_status()
                data = response.json()
                embeddings = data.get("embeddings", [])
                if embeddings:
                    return embeddings[0]
                return [0.0] * EMBEDDING_DIMENSION
        except Exception as e:
            print(f"[Embedding] Ollama embedding 失败: {e}")
            return [0.0] * EMBEDDING_DIMENSION

    async def _ollama_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Ollama 批量 embedding"""
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"{settings.OLLAMA_URL}/api/embed",
                    json={
                        "model": settings.OLLAMA_EMBEDDING_MODEL,
                        "input": [t[:8000] for t in texts],
                    },
                )
                response.raise_for_status()
                data = response.json()
                return data.get("embeddings", [[0.0] * EMBEDDING_DIMENSION for _ in texts])
        except Exception as e:
            print(f"[Embedding] Ollama 批量 embedding 失败: {e}")
            return [[0.0] * EMBEDDING_DIMENSION for _ in texts]

    # ==================== OpenAI 实现 ====================

    async def _openai_embedding(self, text: str) -> List[float]:
        """OpenAI 单文本 embedding"""
        openai_key = getattr(settings, 'OPENAI_API_KEY', None)
        if not openai_key:
            return [0.0] * 1536

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={"Authorization": f"Bearer {openai_key}", "Content-Type": "application/json"},
                    json={"model": "text-embedding-3-small", "input": text[:8000], "dimensions": 1536},
                )
                response.raise_for_status()
                data = response.json()
                return data["data"][0]["embedding"]
        except Exception as e:
            print(f"[Embedding] OpenAI embedding 失败: {e}")
            return [0.0] * 1536

    async def _openai_embeddings(self, texts: List[str]) -> List[List[float]]:
        """OpenAI 批量 embedding"""
        openai_key = getattr(settings, 'OPENAI_API_KEY', None)
        if not openai_key:
            return [[0.0] * 1536 for _ in texts]

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={"Authorization": f"Bearer {openai_key}", "Content-Type": "application/json"},
                    json={"model": "text-embedding-3-small", "input": [t[:8000] for t in texts], "dimensions": 1536},
                )
                response.raise_for_status()
                data = response.json()
                sorted_data = sorted(data["data"], key=lambda x: x["index"])
                return [item["embedding"] for item in sorted_data]
        except Exception as e:
            print(f"[Embedding] OpenAI 批量 embedding 失败: {e}")
            return [[0.0] * 1536 for _ in texts]


# 全局实例
embedding_client = EmbeddingClient()
