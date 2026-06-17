"""
Embedding 模块 — 文本向量化

=== 这个文件做什么？ ===
把文本转换成向量（一组数字），用于语义搜索。

=== 什么是 Embedding？ ===
Embedding 是把文本映射到高维空间的技术。
相似的文本在这个空间中距离近，不相似的距离远。

例如：
- "Redis 缓存" 和 "Redis 性能优化" → 向量距离近（相关）
- "Redis 缓存" 和 "今天天气" → 向量距离远（不相关）

=== 向量化时机：保存时 vs 查询时 ===
文档保存时 → 生成 embedding → 存入数据库（一次性开销）
用户查询时 → 生成 query embedding → 和数据库中的向量比较（每次查询）

为什么保存时向量化？
- 文档只保存一次，但可能被查询很多次
- 如果查询时才向量化，每次查询都要调用 API，成本高
- 保存时向量化 = 一次成本，反复使用

=== 成本估算（OpenAI text-embedding-3-small）===
- 每百万 Token 约 $0.02（约 ¥0.14）
- 一篇 1000 字的文档 ≈ 500 Token
- 1000 篇文档 ≈ 500K Token ≈ ¥0.07
- 基本可以忽略不计

=== 向量维度 ===
- OpenAI text-embedding-3-small: 1536 维
- 每个维度是 float32（4 字节）
- 一篇文档的向量 = 1536 × 4 = 6144 字节 ≈ 6KB
- 1000 篇文档 ≈ 6MB 向量数据
- 存储成本也很低

=== 面试考点 ===
Q: Embedding 和 one-hot 编码有什么区别？
A: one-hot 是稀疏的、高维的、没有语义信息的（"猫"=[1,0,0,...]）
   Embedding 是稠密的、低维的、有语义信息的（"猫"=[0.2,-0.5,0.8,...]）
   Embedding 能捕捉语义相似性，one-hot 不能。
"""

import struct
import asyncio
from typing import List, Optional
import httpx
from app.core.config import settings


# === 向量维度 ===
# OpenAI text-embedding-3-small 的维度
EMBEDDING_DIMENSION = 1536


def float_list_to_bytes(embedding: List[float]) -> bytes:
    """
    把浮点数列表转成二进制 bytes

    为什么要转成二进制？
    - JSON 存储：1536 个数字的 JSON 字符串约 15KB
    - 二进制存储：1536 × 4 = 6KB
    - 节省 60% 存储空间，查询时解析也更快

    struct.pack 的格式：
    - 'f' = float32（4 字节浮点数）
    - '1536f' = 1536 个 float32
    - '<' = 小端序（Little Endian）
    """
    return struct.pack(f'<{len(embedding)}f', *embedding)


def bytes_to_float_list(data: bytes) -> List[float]:
    """
    把二进制 bytes 转回浮点数列表

    和 float_list_to_bytes 是反操作
    """
    return list(struct.unpack(f'<{len(data) // 4}f', data))


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """
    计算两个向量的余弦相似度

    === 什么是余弦相似度？ ===
    衡量两个向量方向的相似程度：
    - 1.0 = 完全相同方向（语义相同）
    - 0.0 = 垂直（无关）
    - -1.0 = 完全相反（语义相反）

    公式：cos(θ) = (A·B) / (|A| × |B|)

    为什么不直接算距离（欧几里得）？
    - 余弦相似度只看方向，不受向量长度影响
    - 文本长度不同，向量的"长度"也不同
    - 余弦相似度更稳定

    === 面试考点 ===
    Q: 怎么在百万级向量中快速找到最相似的？
    A: 暴力搜索 O(n) 太慢，用 ANN（近似最近邻）算法：
       - HNSW：基于图的索引，查询快
       - IVF：基于聚类的索引
       - pgvector 支持这两种
    """
    dot_product = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(x * x for x in b) ** 0.5

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot_product / (norm_a * norm_b)


class EmbeddingClient:
    """
    Embedding 客户端

    封装了文本向量化的逻辑。
    当前使用 OpenAI 的 API，以后可以切换到本地模型。

    === 为什么用 OpenAI 而不是 Claude？ ===
    Claude（Anthropic）没有提供 Embedding API。
    OpenAI 的 Embedding API 便宜且效果好。

    === 本地模型方案（后续可选）===
    如果不想花钱，可以用本地模型：
    - BGE-M3（中文效果好，1024 维）
    - GTE（阿里的模型）
    - all-MiniLM-L6-v2（轻量级，384 维）
    本地模型需要 GPU，但免费。
    """

    def __init__(self):
        # OpenAI Embedding API 地址
        self.api_url = "https://api.openai.com/v1/embeddings"
        self.model = "text-embedding-3-small"
        self.dimension = EMBEDDING_DIMENSION

    async def get_embedding(self, text: str) -> List[float]:
        """
        获取单个文本的 embedding

        参数：
            text: 要向量化的文本（最长约 8000 Token）

        返回：
            浮点数列表（1536 维）

        错误处理：
            - API 调用失败 → 返回零向量（不阻塞主流程）
            - 文本为空 → 返回零向量
        """
        if not text or not text.strip():
            return [0.0] * self.dimension

        # 检查是否有 OpenAI API Key
        openai_key = getattr(settings, 'OPENAI_API_KEY', None)
        if not openai_key:
            # 没有 API Key，返回零向量
            # 后续可以切换到本地模型
            return [0.0] * self.dimension

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.api_url,
                    headers={
                        "Authorization": f"Bearer {openai_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.model,
                        "input": text[:8000],  # 截断避免超限
                        "dimensions": self.dimension,
                    },
                    timeout=30.0,
                )
                response.raise_for_status()
                data = response.json()
                return data["data"][0]["embedding"]
        except Exception as e:
            print(f"[Embedding] 获取 embedding 失败: {e}")
            return [0.0] * self.dimension

    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        批量获取 embedding（更高效）

        OpenAI API 支持批量请求，一次最多处理 2048 个文本。
        批量比逐个快得多。
        """
        if not texts:
            return []

        openai_key = getattr(settings, 'OPENAI_API_KEY', None)
        if not openai_key:
            return [[0.0] * self.dimension for _ in texts]

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.api_url,
                    headers={
                        "Authorization": f"Bearer {openai_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.model,
                        "input": [t[:8000] for t in texts],
                        "dimensions": self.dimension,
                    },
                    timeout=60.0,
                )
                response.raise_for_status()
                data = response.json()
                # 按 index 排序（API 可能乱序返回）
                sorted_data = sorted(data["data"], key=lambda x: x["index"])
                return [item["embedding"] for item in sorted_data]
        except Exception as e:
            print(f"[Embedding] 批量获取 embedding 失败: {e}")
            return [[0.0] * self.dimension for _ in texts]


# 全局实例
embedding_client = EmbeddingClient()
