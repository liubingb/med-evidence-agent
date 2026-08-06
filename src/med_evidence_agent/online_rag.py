"""请求级 PubMed 临时语料构建与 hybrid 检索。"""

from __future__ import annotations

from typing import Any, ClassVar, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from med_evidence_agent.corpus import build_corpus
from med_evidence_agent.hybrid_search import (
    MAX_RRF_K,
    RRF_VERSION,
    HybridSearchHit,
)
from med_evidence_agent.models import EvidenceSearchResult
from med_evidence_agent.retrieval_service import (
    HybridRetrievalQuery,
    HybridRetrievalService,
    RetrievalServiceError,
)
from med_evidence_agent.vector_search import EmbeddingMetadata

ONLINE_RAG_CANDIDATE_LIMIT = 10
ONLINE_RAG_TOP_K = 5


class PubMedSearcher(Protocol):
    """Online RAG 需要的最小 PubMed client 合同。"""

    async def search(self, query: str, *, limit: int) -> EvidenceSearchResult: ...


class OnlineRagResult(BaseModel):
    """一次请求内临时建索引和重排后的有界结果。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    query: str = Field(min_length=3, max_length=300)
    total_available: int = Field(ge=0)
    candidate_record_count: int = Field(ge=0, le=ONLINE_RAG_CANDIDATE_LIMIT)
    candidate_chunk_count: int = Field(ge=0)
    embedding: EmbeddingMetadata | None = None
    fusion_version: Literal["reciprocal-rank-fusion-v1"] | None = None
    rrf_k: int | None = Field(default=None, ge=1, le=MAX_RRF_K)
    hits: list[HybridSearchHit] = Field(max_length=ONLINE_RAG_TOP_K)


class OnlineRagError(RuntimeError):
    """在线候选已获取，但请求级临时检索无法安全完成。"""

    status: ClassVar[str] = "online_rag_failed"

    def to_record(self) -> dict[str, Any]:
        return {"status": self.status, "error_type": type(self).__name__}


class OnlineRagIndexBuildError(OnlineRagError):
    """临时语料切块或索引构建失败。"""

    status = "online_rag_index_build_failed"

    def __init__(self) -> None:
        super().__init__("请求级在线证据索引构建失败")


class OnlineRagQueryError(OnlineRagError):
    """临时索引在当前请求内查询失败。"""

    status = "online_rag_query_failed"

    def __init__(self) -> None:
        super().__init__("请求级在线证据检索失败")


class OnlinePubMedRagService:
    """在线取候选，并在每次调用内创建和释放 hybrid 索引。"""

    def __init__(self, pubmed_client: PubMedSearcher) -> None:
        self._pubmed_client = pubmed_client

    async def search(self, query: str) -> OnlineRagResult:
        """取十条候选，临时切块、BM25/vector 融合并返回 Top 5。"""
        search_result = await self._pubmed_client.search(
            query,
            limit=ONLINE_RAG_CANDIDATE_LIMIT,
        )
        if not search_result.records:
            return OnlineRagResult(
                query=search_result.query,
                total_available=search_result.total_available,
                candidate_record_count=0,
                candidate_chunk_count=0,
                hits=[],
            )

        try:
            chunks = build_corpus(search_result.records)
            retrieval_service = HybridRetrievalService(chunks)
        except (RetrievalServiceError, ValueError) as error:
            raise OnlineRagIndexBuildError from error

        try:
            retrieval_result = retrieval_service.search(
                HybridRetrievalQuery(
                    query=search_result.query,
                    limit=min(ONLINE_RAG_TOP_K, len(chunks)),
                )
            )
        except (RetrievalServiceError, ValueError) as error:
            raise OnlineRagQueryError from error

        return OnlineRagResult(
            query=search_result.query,
            total_available=search_result.total_available,
            candidate_record_count=len(search_result.records),
            candidate_chunk_count=len(chunks),
            embedding=retrieval_result.embedding,
            fusion_version=RRF_VERSION,
            rrf_k=retrieval_result.rrf_k,
            hits=retrieval_result.hits,
        )
