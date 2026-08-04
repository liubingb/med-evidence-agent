"""基于版本化 golden set 的确定性本地检索评估。"""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from med_evidence_agent.bm25 import BM25Index, BM25SearchHit
from med_evidence_agent.corpus import (
    CHUNKING_VERSION,
    CORPUS_SCHEMA_VERSION,
    TEXT_CLEANING_VERSION,
    EvidenceChunk,
)
from med_evidence_agent.golden_set import (
    GOLDEN_SET_SCHEMA_VERSION,
    GoldenCase,
    GoldenCaseKind,
)
from med_evidence_agent.hybrid_search import (
    DEFAULT_RRF_K,
    MAX_RRF_K,
    RRF_VERSION,
    HybridSearchHit,
    reciprocal_rank_fusion,
)
from med_evidence_agent.vector_search import (
    EmbeddingMetadata,
    EmbeddingProvider,
    ExactVectorIndex,
    HashingEmbeddingProvider,
    VectorSearchHit,
)

RETRIEVAL_EVAL_SCHEMA_VERSION = "retrieval-eval-v1"
HIT_AT_K_VALUES = (1, 3)
MAX_RETRIEVAL_EVAL_CHUNKS = 100


class RetrievalRoute(StrEnum):
    """本地检索评估支持的固定路线。"""

    BM25 = "bm25"
    VECTOR = "vector"
    HYBRID = "hybrid"


class RetrievalRankedHit(BaseModel):
    """不含查询或正文的稳定 chunk 排名。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rank: int = Field(ge=1)
    chunk_id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)


class RetrievalRouteCaseResult(BaseModel):
    """一条 case 在单条检索路线上的排名与命中状态。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    first_relevant_rank: int | None = Field(default=None, ge=1)
    hit_at_1: bool
    hit_at_3: bool
    rankings: tuple[RetrievalRankedHit, ...] = Field(max_length=MAX_RETRIEVAL_EVAL_CHUNKS)


class RetrievalRoutesCaseResult(BaseModel):
    """一条 case 的三路检索结果。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    bm25: RetrievalRouteCaseResult
    vector: RetrievalRouteCaseResult
    hybrid: RetrievalRouteCaseResult


class RetrievalCaseResult(BaseModel):
    """只以稳定 ID 表示的逐 case 评估结果。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=1)
    expected_source_ids: tuple[str, ...] = Field(min_length=1)
    routes: RetrievalRoutesCaseResult


class RetrievalMetrics(BaseModel):
    """单条检索路线的聚合排名质量指标。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    hit_at_1: float = Field(ge=0.0, le=1.0)
    hit_at_3: float = Field(ge=0.0, le=1.0)
    mrr: float = Field(ge=0.0, le=1.0)


class RetrievalMetricsByRoute(BaseModel):
    """BM25、exact vector 与 hybrid 的同口径指标。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    bm25: RetrievalMetrics
    vector: RetrievalMetrics
    hybrid: RetrievalMetrics


class RetrievalFailureCase(BaseModel):
    """预期来源未进入某路线 Top-3 的稳定失败项。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=1)
    route: RetrievalRoute
    expected_source_ids: tuple[str, ...] = Field(min_length=1)
    first_relevant_rank: int | None = Field(default=None, ge=1)
    failure: Literal["expected_source_not_in_top_3"] = "expected_source_not_in_top_3"


class RetrievalCorpusMetadata(BaseModel):
    """用于解释和复现指标的语料版本 metadata。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["evidence-corpus-v1"] = CORPUS_SCHEMA_VERSION
    cleaning_version: Literal["nfkc-whitespace-v1"] = TEXT_CLEANING_VERSION
    chunking_version: Literal["character-window-v1"] = CHUNKING_VERSION
    chunk_count: int = Field(ge=1, le=MAX_RETRIEVAL_EVAL_CHUNKS)


class RetrievalFusionMetadata(BaseModel):
    """用于复现 hybrid 排名的融合 metadata。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal["reciprocal-rank-fusion-v1"] = RRF_VERSION
    rrf_k: int = Field(ge=1, le=MAX_RRF_K)


class RetrievalEvalReport(BaseModel):
    """不包含查询正文或答案正文的版本化检索评估报告。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["retrieval-eval-v1"] = RETRIEVAL_EVAL_SCHEMA_VERSION
    golden_set_schema_version: Literal["golden-set-v1"] = GOLDEN_SET_SCHEMA_VERSION
    evaluated_case_count: int = Field(ge=1)
    ranking_depth: int = Field(ge=1, le=MAX_RETRIEVAL_EVAL_CHUNKS)
    corpus: RetrievalCorpusMetadata
    embedding: EmbeddingMetadata
    fusion: RetrievalFusionMetadata
    metrics: RetrievalMetricsByRoute
    cases: tuple[RetrievalCaseResult, ...] = Field(min_length=1)
    failures: tuple[RetrievalFailureCase, ...]


class RetrievalEvalError(ValueError):
    """评估输入或资源边界不允许生成完整、可比的排名指标。"""


def calculate_retrieval_metrics(
    first_relevant_ranks: Sequence[int | None],
) -> RetrievalMetrics:
    """根据每条 case 的首个相关排名计算 Hit@1、Hit@3 和 MRR。"""
    ranks = list(first_relevant_ranks)
    if not ranks:
        raise RetrievalEvalError("检索指标至少需要一条 case")
    if any(rank is not None and rank < 1 for rank in ranks):
        raise RetrievalEvalError("相关来源 rank 必须大于等于 1")

    case_count = len(ranks)
    return RetrievalMetrics(
        hit_at_1=sum(rank is not None and rank <= 1 for rank in ranks) / case_count,
        hit_at_3=sum(rank is not None and rank <= 3 for rank in ranks) / case_count,
        mrr=sum(0.0 if rank is None else 1.0 / rank for rank in ranks) / case_count,
    )


def evaluate_local_retrieval(
    cases: Sequence[GoldenCase],
    chunks: Sequence[EvidenceChunk],
    *,
    embedding_provider: EmbeddingProvider | None = None,
    rrf_k: int = DEFAULT_RRF_K,
) -> RetrievalEvalReport:
    """在同一完整固定语料上评估三条检索路线。"""
    local_cases = [case for case in cases if case.kind is GoldenCaseKind.LOCAL_RETRIEVAL]
    if not local_cases:
        raise RetrievalEvalError("golden set 不包含 local_retrieval case")
    if len({case.case_id for case in local_cases}) != len(local_cases):
        raise RetrievalEvalError("local_retrieval case_id 不能重复")

    materialized_chunks = list(chunks)
    if not materialized_chunks:
        raise RetrievalEvalError("本地检索评估需要非空语料")
    if len(materialized_chunks) > MAX_RETRIEVAL_EVAL_CHUNKS:
        raise RetrievalEvalError(f"完整排名评估不能超过 {MAX_RETRIEVAL_EVAL_CHUNKS} 个 chunk")
    if len({chunk.chunk_id for chunk in materialized_chunks}) != len(materialized_chunks):
        raise RetrievalEvalError("本地检索评估语料包含重复 chunk_id")
    if not 1 <= rrf_k <= MAX_RRF_K:
        raise RetrievalEvalError(f"rrf_k 必须在 1 到 {MAX_RRF_K} 之间")

    provider = embedding_provider or HashingEmbeddingProvider()
    try:
        bm25_index = BM25Index(materialized_chunks)
        vector_index = ExactVectorIndex(materialized_chunks, provider)
    except Exception as error:
        raise RetrievalEvalError("本地检索评估索引构建失败") from error

    ranking_depth = len(materialized_chunks)
    case_results: list[RetrievalCaseResult] = []
    failures: list[RetrievalFailureCase] = []
    for case in local_cases:
        try:
            bm25_hits = bm25_index.search(case.query, limit=ranking_depth)
            vector_hits = vector_index.search(case.query, limit=ranking_depth)
            hybrid_hits = reciprocal_rank_fusion(
                bm25_hits,
                vector_hits,
                limit=ranking_depth,
                rrf_k=rrf_k,
            )
        except Exception as error:
            raise RetrievalEvalError("本地检索评估查询失败") from error

        routes = RetrievalRoutesCaseResult(
            bm25=_evaluate_route(case.expected_source_ids, bm25_hits),
            vector=_evaluate_route(case.expected_source_ids, vector_hits),
            hybrid=_evaluate_route(case.expected_source_ids, hybrid_hits),
        )
        case_results.append(
            RetrievalCaseResult(
                case_id=case.case_id,
                expected_source_ids=case.expected_source_ids,
                routes=routes,
            )
        )
        for route in RetrievalRoute:
            route_result = getattr(routes, route.value)
            if not route_result.hit_at_3:
                failures.append(
                    RetrievalFailureCase(
                        case_id=case.case_id,
                        route=route,
                        expected_source_ids=case.expected_source_ids,
                        first_relevant_rank=route_result.first_relevant_rank,
                    )
                )

    return RetrievalEvalReport(
        evaluated_case_count=len(case_results),
        ranking_depth=ranking_depth,
        corpus=RetrievalCorpusMetadata(chunk_count=ranking_depth),
        embedding=vector_index.metadata,
        fusion=RetrievalFusionMetadata(rrf_k=rrf_k),
        metrics=RetrievalMetricsByRoute(
            bm25=_metrics_for_route(case_results, RetrievalRoute.BM25),
            vector=_metrics_for_route(case_results, RetrievalRoute.VECTOR),
            hybrid=_metrics_for_route(case_results, RetrievalRoute.HYBRID),
        ),
        cases=tuple(case_results),
        failures=tuple(failures),
    )


def _evaluate_route(
    expected_source_ids: Sequence[str],
    hits: Sequence[BM25SearchHit] | Sequence[VectorSearchHit] | Sequence[HybridSearchHit],
) -> RetrievalRouteCaseResult:
    expected = set(expected_source_ids)
    first_relevant_rank = next(
        (hit.rank for hit in hits if hit.chunk.source_id in expected),
        None,
    )
    return RetrievalRouteCaseResult(
        first_relevant_rank=first_relevant_rank,
        hit_at_1=first_relevant_rank is not None and first_relevant_rank <= HIT_AT_K_VALUES[0],
        hit_at_3=first_relevant_rank is not None and first_relevant_rank <= HIT_AT_K_VALUES[1],
        rankings=tuple(
            RetrievalRankedHit(
                rank=hit.rank,
                chunk_id=hit.chunk.chunk_id,
                source_id=hit.chunk.source_id,
            )
            for hit in hits
        ),
    )


def _metrics_for_route(
    case_results: Sequence[RetrievalCaseResult],
    route: RetrievalRoute,
) -> RetrievalMetrics:
    return calculate_retrieval_metrics(
        [getattr(case.routes, route.value).first_relevant_rank for case in case_results]
    )
