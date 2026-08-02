"""基于排名而非原始分数量纲的确定性 RRF hybrid fusion。"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field, model_validator

from med_evidence_agent.bm25 import BM25SearchHit
from med_evidence_agent.corpus import EvidenceChunk
from med_evidence_agent.vector_search import VectorSearchHit

RRF_VERSION = "reciprocal-rank-fusion-v1"
DEFAULT_RRF_K = 60
MAX_RRF_K = 1_000
MAX_FUSION_INPUT_HITS = 100
MAX_HYBRID_SEARCH_LIMIT = 100


class HybridSearchHit(BaseModel):
    """保留完整来源和各检索路线排名的一次融合命中。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rank: int = Field(ge=1)
    score: float = Field(gt=0)
    bm25_rank: int | None = Field(default=None, ge=1)
    vector_rank: int | None = Field(default=None, ge=1)
    chunk: EvidenceChunk

    @model_validator(mode="after")
    def require_contributing_route(self) -> HybridSearchHit:
        if self.bm25_rank is None and self.vector_rank is None:
            raise ValueError("hybrid 命中必须来自至少一个检索路线")
        return self


def reciprocal_rank_fusion(
    bm25_hits: Sequence[BM25SearchHit],
    vector_hits: Sequence[VectorSearchHit],
    *,
    limit: int = 5,
    rrf_k: int = DEFAULT_RRF_K,
) -> list[HybridSearchHit]:
    """合并 BM25 与 vector 排名，重复 chunk 只保留一个融合结果。

    每条路线对 chunk 的贡献为 ``1 / (rrf_k + route_rank)``。不同量纲的
    BM25 与 cosine 原始分数不会直接参与融合；融合同分时按 ``chunk_id``
    稳定排序。
    """
    if not 1 <= limit <= MAX_HYBRID_SEARCH_LIMIT:
        raise ValueError(f"limit 必须在 1 到 {MAX_HYBRID_SEARCH_LIMIT} 之间")
    if not 1 <= rrf_k <= MAX_RRF_K:
        raise ValueError(f"rrf_k 必须在 1 到 {MAX_RRF_K} 之间")

    normalized_bm25 = _validate_route_hits("BM25", bm25_hits)
    normalized_vector = _validate_route_hits("vector", vector_hits)

    chunks: dict[str, EvidenceChunk] = {}
    scores: dict[str, float] = {}
    bm25_ranks: dict[str, int] = {}
    vector_ranks: dict[str, int] = {}

    for route_hits, route_ranks in (
        (normalized_bm25, bm25_ranks),
        (normalized_vector, vector_ranks),
    ):
        for hit in route_hits:
            chunk_id = hit.chunk.chunk_id
            existing_chunk = chunks.get(chunk_id)
            if existing_chunk is not None and existing_chunk != hit.chunk:
                raise ValueError("不同检索路线对同一 chunk_id 返回了不一致的来源内容")
            chunks[chunk_id] = hit.chunk
            route_ranks[chunk_id] = hit.rank
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1 / (rrf_k + hit.rank)

    ranked_chunk_ids = sorted(scores, key=lambda chunk_id: (-scores[chunk_id], chunk_id))
    return [
        HybridSearchHit(
            rank=rank,
            score=scores[chunk_id],
            bm25_rank=bm25_ranks.get(chunk_id),
            vector_rank=vector_ranks.get(chunk_id),
            chunk=chunks[chunk_id],
        )
        for rank, chunk_id in enumerate(ranked_chunk_ids[:limit], start=1)
    ]


def _validate_route_hits(
    route_name: str,
    hits: Sequence[BM25SearchHit] | Sequence[VectorSearchHit],
) -> list[BM25SearchHit | VectorSearchHit]:
    materialized = list(hits)
    if len(materialized) > MAX_FUSION_INPUT_HITS:
        raise ValueError(f"{route_name} 融合输入不能超过 {MAX_FUSION_INPUT_HITS} 条")

    ranks = sorted(hit.rank for hit in materialized)
    if ranks != list(range(1, len(materialized) + 1)):
        raise ValueError(f"{route_name} 融合输入 rank 必须从 1 连续且不重复")
    chunk_ids = [hit.chunk.chunk_id for hit in materialized]
    if len(chunk_ids) != len(set(chunk_ids)):
        raise ValueError(f"{route_name} 融合输入包含重复 chunk_id")
    return sorted(materialized, key=lambda hit: hit.rank)
