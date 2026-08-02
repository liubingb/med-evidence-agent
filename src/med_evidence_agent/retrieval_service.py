"""从版本化本地语料提供有界、可复用的 hybrid 检索服务。"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from med_evidence_agent.bm25 import BM25Index, tokenize_for_bm25
from med_evidence_agent.corpus import (
    CORPUS_SCHEMA_VERSION,
    CorpusFormatError,
    EvidenceChunk,
    read_corpus_jsonl,
)
from med_evidence_agent.hybrid_search import (
    DEFAULT_RRF_K,
    MAX_HYBRID_SEARCH_LIMIT,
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
)


class HybridRetrievalQuery(BaseModel):
    """本地检索服务唯一接受的查询输入。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(min_length=1, max_length=1_000)
    limit: int = Field(default=5, ge=1, le=MAX_HYBRID_SEARCH_LIMIT)

    @field_validator("query")
    @classmethod
    def require_searchable_text(cls, value: str) -> str:
        if not tokenize_for_bm25(value):
            raise ValueError("query 必须至少包含一个字母或数字")
        return value


class HybridRetrievalResult(BaseModel):
    """一次成功查询的版本 metadata 与带来源融合命中。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    query: HybridRetrievalQuery
    corpus_schema_version: Literal["evidence-corpus-v1"] = CORPUS_SCHEMA_VERSION
    embedding: EmbeddingMetadata
    fusion_version: Literal["reciprocal-rank-fusion-v1"] = RRF_VERSION
    rrf_k: int = Field(ge=1, le=MAX_RRF_K)
    hits: list[HybridSearchHit] = Field(max_length=MAX_HYBRID_SEARCH_LIMIT)


class RetrievalServiceError(RuntimeError):
    """可记录为稳定状态且不泄漏路径或 provider 细节的服务错误。"""

    status: ClassVar[str] = "retrieval_service_error"

    def to_record(self) -> dict[str, Any]:
        return {"status": self.status, "error_type": type(self).__name__}


class CorpusUnavailableError(RetrievalServiceError):
    """配置的本地语料不存在或无法读取。"""

    status = "corpus_unavailable"

    def __init__(self) -> None:
        super().__init__("本地证据语料不可用")


class CorpusInvalidError(RetrievalServiceError):
    """本地语料不符合版本化 JSONL 合同。"""

    status = "corpus_invalid"

    def __init__(self, *, line_number: int | None = None) -> None:
        super().__init__("本地证据语料不符合版本化合同")
        self.line_number = line_number

    def to_record(self) -> dict[str, Any]:
        record = super().to_record()
        if self.line_number is not None:
            record["line_number"] = self.line_number
        return record


class RetrievalIndexBuildError(RetrievalServiceError):
    """语料有效但无法建立可查询的 BM25/vector 索引。"""

    status = "retrieval_index_build_failed"

    def __init__(self) -> None:
        super().__init__("本地检索索引构建失败")


class RetrievalIndexQueryError(RetrievalServiceError):
    """已构建索引在查询期失效或不再兼容。"""

    status = "retrieval_index_query_failed"

    def __init__(self) -> None:
        super().__init__("本地检索索引查询失败")


class HybridRetrievalService:
    """加载一份固定语料，在同一 chunk 集合上执行 BM25、vector 与 RRF。"""

    def __init__(
        self,
        chunks: Sequence[EvidenceChunk],
        *,
        embedding_provider: EmbeddingProvider | None = None,
        rrf_k: int = DEFAULT_RRF_K,
    ) -> None:
        if not 1 <= rrf_k <= MAX_RRF_K:
            raise ValueError(f"rrf_k 必须在 1 到 {MAX_RRF_K} 之间")

        materialized = list(chunks)
        if not materialized:
            raise RetrievalIndexBuildError

        provider = embedding_provider or HashingEmbeddingProvider()
        try:
            bm25_index = BM25Index(materialized)
            vector_index = ExactVectorIndex(materialized, provider)
        except Exception as error:
            raise RetrievalIndexBuildError from error

        self._bm25_index = bm25_index
        self._vector_index = vector_index
        self._rrf_k = rrf_k

    @classmethod
    def from_corpus_jsonl(
        cls,
        path: str | Path,
        *,
        embedding_provider: EmbeddingProvider | None = None,
        rrf_k: int = DEFAULT_RRF_K,
    ) -> HybridRetrievalService:
        """读取版本化 JSONL，并把文件和格式故障映射为稳定状态。"""
        try:
            chunks = read_corpus_jsonl(path)
        except CorpusFormatError as error:
            raise CorpusInvalidError(line_number=error.line_number) from error
        except UnicodeError as error:
            raise CorpusInvalidError from error
        except OSError as error:
            raise CorpusUnavailableError from error
        return cls(
            chunks,
            embedding_provider=embedding_provider,
            rrf_k=rrf_k,
        )

    def search(self, request: HybridRetrievalQuery) -> HybridRetrievalResult:
        """执行同一语料上的两路 top-k，并返回 RRF 融合结果。"""
        try:
            bm25_hits = self._bm25_index.search(request.query, limit=request.limit)
            vector_hits = self._vector_index.search(request.query, limit=request.limit)
            hybrid_hits = reciprocal_rank_fusion(
                bm25_hits,
                vector_hits,
                limit=request.limit,
                rrf_k=self._rrf_k,
            )
        except Exception as error:
            raise RetrievalIndexQueryError from error

        return HybridRetrievalResult(
            query=request,
            embedding=self._vector_index.metadata,
            rrf_k=self._rrf_k,
            hits=hybrid_hits,
        )
