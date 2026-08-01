"""完全离线、可替换 embedding provider 的 exact vector retrieval。"""

from __future__ import annotations

import hashlib
import math
from collections import Counter
from collections.abc import Sequence
from typing import Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from med_evidence_agent.bm25 import tokenize_for_bm25
from med_evidence_agent.corpus import EvidenceChunk, clean_evidence_text

HASH_EMBEDDING_VERSION = "token-hashing-l2-v1"
MAX_VECTOR_INDEX_CHUNKS = 100_000
MAX_VECTOR_QUERY_CHARS = 1_000
MAX_VECTOR_SEARCH_LIMIT = 100
MAX_EMBEDDING_BATCH_SIZE = 512
MIN_EMBEDDING_DIMENSIONS = 8
MAX_EMBEDDING_DIMENSIONS = 4_096
_UNIT_NORM_TOLERANCE = 1e-6


class EmbeddingMetadata(BaseModel):
    """绑定文档与查询 embedding 兼容性的稳定 metadata。"""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    provider: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=200)
    version: str = Field(min_length=1, max_length=100)
    dimensions: int = Field(
        ge=MIN_EMBEDDING_DIMENSIONS,
        le=MAX_EMBEDDING_DIMENSIONS,
    )
    normalization: Literal["l2"] = "l2"


@runtime_checkable
class EmbeddingProvider(Protocol):
    """文档与查询必须共享同一 metadata 和向量空间的同步 provider 合同。"""

    @property
    def metadata(self) -> EmbeddingMetadata: ...

    def embed_documents(self, texts: Sequence[str]) -> Sequence[Sequence[float]]: ...

    def embed_query(self, text: str) -> Sequence[float]: ...


class EmbeddingProviderError(RuntimeError):
    """隐藏 provider 内部细节的稳定 embedding 失败。"""


class EmbeddingContractError(ValueError):
    """provider 输出不符合版本、维度、数值或归一化合同。"""


class VectorRecord(BaseModel):
    """把一个已验证向量绑定到稳定 chunk 身份和 embedding metadata。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    metadata: EmbeddingMetadata
    vector: tuple[float, ...]
    chunk: EvidenceChunk


class VectorSearchHit(BaseModel):
    """带稳定排名、cosine 分数和完整来源 chunk 的 exact search 命中。"""

    model_config = ConfigDict(extra="forbid")

    rank: int = Field(ge=1)
    score: float = Field(ge=-1.0, le=1.0)
    chunk: EvidenceChunk


class HashingEmbeddingProvider:
    """无需模型下载的确定性 token hashing embedding 基线。

    它用于建立和验收本地向量检索合同，不声称具备预训练语义模型的召回能力。
    """

    def __init__(self, *, dimensions: int = 256) -> None:
        self._metadata = EmbeddingMetadata(
            provider="local",
            model="unicode-token-hashing",
            version=HASH_EMBEDDING_VERSION,
            dimensions=dimensions,
        )

    @property
    def metadata(self) -> EmbeddingMetadata:
        return self._metadata

    def embed_documents(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        if len(texts) > MAX_EMBEDDING_BATCH_SIZE:
            raise ValueError(f"单次 embedding batch 不能超过 {MAX_EMBEDDING_BATCH_SIZE} 条")
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> tuple[float, ...]:
        return self._embed(text)

    def _embed(self, text: str) -> tuple[float, ...]:
        tokens = tokenize_for_bm25(text)
        if not tokens:
            raise ValueError("embedding 文本必须至少包含一个字母或数字")

        counts = Counter(tokens)
        vector = [0.0] * self.metadata.dimensions
        for token, count in counts.items():
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:8], "big") % self.metadata.dimensions
            vector[bucket] += 1.0 + math.log(count)
        return _l2_normalize(vector)


class ExactVectorIndex:
    """为小规模 ``EvidenceChunk`` 构建内存向量并执行 exhaustive cosine search。"""

    def __init__(
        self,
        chunks: Sequence[EvidenceChunk],
        provider: EmbeddingProvider,
        *,
        batch_size: int = 64,
    ) -> None:
        self.chunks = list(chunks)
        if len(self.chunks) > MAX_VECTOR_INDEX_CHUNKS:
            raise ValueError(f"向量索引不能超过 {MAX_VECTOR_INDEX_CHUNKS} 个 chunk")
        if len({chunk.chunk_id for chunk in self.chunks}) != len(self.chunks):
            raise ValueError("向量索引包含重复 chunk_id")
        if not 1 <= batch_size <= MAX_EMBEDDING_BATCH_SIZE:
            raise ValueError(f"batch_size 必须在 1 到 {MAX_EMBEDDING_BATCH_SIZE} 之间")

        self.provider = provider
        self.metadata = EmbeddingMetadata.model_validate(provider.metadata)
        self.records = self._build_records(batch_size)

    def search(self, query: str, *, limit: int = 5) -> list[VectorSearchHit]:
        """返回 exact cosine top-k，并以 ``chunk_id`` 稳定处理同分。"""
        if len(query) > MAX_VECTOR_QUERY_CHARS:
            raise ValueError(f"query 不能超过 {MAX_VECTOR_QUERY_CHARS} 个字符")
        if not clean_evidence_text(query):
            raise ValueError("query 不能为空")
        if not 1 <= limit <= MAX_VECTOR_SEARCH_LIMIT:
            raise ValueError(f"limit 必须在 1 到 {MAX_VECTOR_SEARCH_LIMIT} 之间")
        if not self.records:
            return []

        current_metadata = EmbeddingMetadata.model_validate(self.provider.metadata)
        if current_metadata != self.metadata:
            raise EmbeddingContractError("查询 embedding metadata 与索引不一致")

        try:
            raw_query_vector = self.provider.embed_query(query)
        except Exception as error:
            raise EmbeddingProviderError("查询 embedding 失败") from error
        query_vector = _validate_vector(
            raw_query_vector,
            metadata=self.metadata,
            context="查询",
        )

        scores = [
            (_dot_product(query_vector, record.vector), record.chunk) for record in self.records
        ]
        scores.sort(key=lambda item: (-item[0], item[1].chunk_id))
        return [
            VectorSearchHit(
                rank=rank,
                score=max(-1.0, min(1.0, score)),
                chunk=chunk,
            )
            for rank, (score, chunk) in enumerate(scores[:limit], start=1)
        ]

    def _build_records(self, batch_size: int) -> list[VectorRecord]:
        records: list[VectorRecord] = []
        for start in range(0, len(self.chunks), batch_size):
            batch = self.chunks[start : start + batch_size]
            try:
                raw_vectors = list(self.provider.embed_documents([chunk.text for chunk in batch]))
            except Exception as error:
                raise EmbeddingProviderError("文档 embedding 失败") from error
            if len(raw_vectors) != len(batch):
                raise EmbeddingContractError("文档 embedding 数量与输入 chunk 数量不一致")
            for chunk, raw_vector in zip(batch, raw_vectors, strict=True):
                records.append(
                    VectorRecord(
                        metadata=self.metadata,
                        vector=_validate_vector(
                            raw_vector,
                            metadata=self.metadata,
                            context=f"文档 {chunk.chunk_id}",
                        ),
                        chunk=chunk,
                    )
                )
        return records


def _validate_vector(
    raw_vector: Sequence[float],
    *,
    metadata: EmbeddingMetadata,
    context: str,
) -> tuple[float, ...]:
    try:
        values = tuple(float(value) for value in raw_vector)
    except (TypeError, ValueError) as error:
        raise EmbeddingContractError(f"{context} embedding 包含非数值") from error
    if len(values) != metadata.dimensions:
        raise EmbeddingContractError(
            f"{context} embedding 维度应为 {metadata.dimensions}，实际为 {len(values)}"
        )
    if not all(math.isfinite(value) for value in values):
        raise EmbeddingContractError(f"{context} embedding 包含 NaN 或 Infinity")
    norm = math.sqrt(sum(value * value for value in values))
    if not math.isclose(norm, 1.0, rel_tol=_UNIT_NORM_TOLERANCE, abs_tol=_UNIT_NORM_TOLERANCE):
        raise EmbeddingContractError(f"{context} embedding 必须使用 L2 归一化")
    return values


def _l2_normalize(vector: Sequence[float]) -> tuple[float, ...]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        raise ValueError("embedding 不能是零向量")
    return tuple(value / norm for value in vector)


def _dot_product(left: Sequence[float], right: Sequence[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))
