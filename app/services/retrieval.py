"""混合检索服务 — Milvus原生BM25 + 稠密向量搜索，RRF融合排序。"""

import asyncio
import logging

from pymilvus import AnnSearchRequest, WeightedRanker

from app.infra.llm import get_embeddings
from app.infra.milvus import get_collection

logger = logging.getLogger(__name__)

RRF_K = 60  # RRF排序常数（保留，兼容旧逻辑）
DENSE_WEIGHT = 0.7   # 稠密向量权重
SPARSE_WEIGHT = 0.3  # BM25稀疏向量权重


# ── Milvus helpers (sync → async via to_thread) ──────────────────────────────


async def _milvus_insert(
    text: str,
    embedding: list[float],
    api_id: str,
    api_name: str,
    category: str | None,
) -> None:
    """向Milvus插入单条文档。稀疏向量(BM25)由Milvus自动生成，只需提供稠密向量。"""

    def _do():
        col = get_collection()
        col.insert(
            [
                [api_id],           # 主键
                [text],             # 原文（BM25分词源）
                [embedding],        # 稠密向量
                # 稀疏向量由BM25 Function自动生成
                [api_id],           # 业务api_id
                [api_name],
                [category or ""],
            ]
        )
        col.flush()

    await asyncio.to_thread(_do)


def _validate_api_id(api_id: str) -> None:
    """校验 api_id 格式，防止 Milvus filter 注入。只允许字母数字和连字符。"""
    import re
    if not re.fullmatch(r'[a-zA-Z0-9_\-]+', api_id):
        raise ValueError(f"非法 api_id: {api_id!r}")


async def _milvus_delete_by_api_id(api_id: str) -> None:
    """根据api_id删除Milvus中对应的全部向量。"""
    _validate_api_id(api_id)

    def _do():
        col = get_collection()
        col.delete(f'api_id == "{api_id}"')
        col.flush()

    await asyncio.to_thread(_do)


# ── Hybrid search ────────────────────────────────────────────────────────────


async def hybrid_search(
    query: str,
    top_k: int = 3,
    category_filter: str | None = None,
) -> list[dict]:
    """Milvus混合检索：BM25稀疏 + 稠密向量双路召回，RRF重排序。返回top_k结果。

    Args:
        category_filter: 可选的业务分类过滤，如 "sales"、"contract"。
                         传入后仅在匹配该 category 的文档中搜索。
    """

    # 校验 category_filter 格式，防止 Milvus expr 注入
    safe_filter = None
    if category_filter:
        import re
        if re.fullmatch(r'[a-zA-Z0-9_\-]+', category_filter):
            safe_filter = category_filter
        else:
            logger.warning("非法 category_filter: %s，已忽略", category_filter)

    def _do():
        # 1. 将查询文本编码为稠密向量
        embeddings = get_embeddings()
        dense_vector = embeddings.embed_query(query)

        # 2. 构建稠密和稀疏两个检索请求
        dense_req = AnnSearchRequest(
            data=[dense_vector],
            anns_field="embedding",
            param={"metric_type": "COSINE", "params": {"nprobe": 16}},
            limit=top_k * 2,
        )

        sparse_req = AnnSearchRequest(
            data=[query],
            anns_field="sparse_embedding",
            param={"metric_type": "BM25"},
            limit=top_k * 2,
        )

        # 3. 双路混合检索 + 加权融合（输出0~1相似度分）
        col = get_collection()
        search_kwargs = dict(
            reqs=[dense_req, sparse_req],
            rerank=WeightedRanker(DENSE_WEIGHT, SPARSE_WEIGHT),
            limit=top_k,
            output_fields=["api_id", "api_name", "category", "text"],
        )
        if safe_filter:
            search_kwargs["expr"] = f'category == "{safe_filter}"'

        results = col.hybrid_search(**search_kwargs)

        # 4. 提取结果
        hits = []
        for hit in results[0]:
            hits.append(
                {
                    "api_id": hit.entity.get("api_id"),
                    "api_name": hit.entity.get("api_name"),
                    "category": hit.entity.get("category"),
                    "text": hit.entity.get("text"),
                    "score": hit.score,
                }
            )
        return hits

    return await asyncio.to_thread(_do)
