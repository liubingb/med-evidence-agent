import math
from collections.abc import Sequence
from pathlib import Path

import pytest

import med_evidence_agent.vector_search as vector_search_module
from med_evidence_agent.corpus import (
    EvidenceChunk,
    build_corpus,
    load_evidence_records_json,
)
from med_evidence_agent.models import EvidenceRecord
from med_evidence_agent.vector_search import (
    EmbeddingContractError,
    EmbeddingMetadata,
    EmbeddingProviderError,
    ExactVectorIndex,
    HashingEmbeddingProvider,
)

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_RECORDS_PATH = ROOT / "data" / "public_evidence_records.json"


def make_chunks(count: int = 2) -> list[EvidenceChunk]:
    records = [
        EvidenceRecord(
            source_id=f"PMID-{12_345_678 + index}",
            source_url=f"https://pubmed.ncbi.nlm.nih.gov/{12_345_678 + index}/",
            source="pubmed",
            title=f"Public evidence topic {index}",
            abstract=None,
            published_date="2026-Aug-01",
        )
        for index in range(count)
    ]
    return build_corpus(records)


class FakeEmbeddingProvider:
    def __init__(
        self,
        document_vectors: Sequence[Sequence[float]],
        query_vector: Sequence[float],
    ) -> None:
        self._metadata = EmbeddingMetadata(
            provider="fake",
            model="fixed-test-vectors",
            version="v1",
            dimensions=8,
        )
        self.document_vectors = list(document_vectors)
        self.query_vector = query_vector
        self.batch_sizes: list[int] = []
        self._offset = 0

    @property
    def metadata(self) -> EmbeddingMetadata:
        return self._metadata

    def embed_documents(self, texts: Sequence[str]) -> list[Sequence[float]]:
        self.batch_sizes.append(len(texts))
        start = self._offset
        self._offset += len(texts)
        return self.document_vectors[start : self._offset]

    def embed_query(self, text: str) -> Sequence[float]:
        return self.query_vector


def unit_vector(index: int) -> tuple[float, ...]:
    return tuple(1.0 if position == index else 0.0 for position in range(8))


def test_hashing_vector_search_hits_expected_public_source_deterministically() -> None:
    chunks = build_corpus(load_evidence_records_json(PUBLIC_RECORDS_PATH))
    query = "structured exercise insulin resistance type 2 diabetes"

    first = ExactVectorIndex(chunks, HashingEmbeddingProvider()).search(query, limit=3)
    second = ExactVectorIndex(chunks, HashingEmbeddingProvider()).search(query, limit=3)

    assert first == second
    assert first[0].rank == 1
    assert first[0].chunk.source_id == "PMID-30553010"
    assert first[0].score > first[1].score


def test_exact_cosine_ranking_preserves_source_and_stabilizes_ties() -> None:
    chunks = list(reversed(make_chunks()))
    tied = tuple(1 / math.sqrt(2) if index < 2 else 0.0 for index in range(8))
    provider = FakeEmbeddingProvider([tied, tied], unit_vector(0))

    hits = ExactVectorIndex(chunks, provider).search("public query", limit=2)

    assert [hit.chunk.chunk_id for hit in hits] == sorted(chunk.chunk_id for chunk in chunks)
    assert [hit.rank for hit in hits] == [1, 2]
    assert all(hit.score == pytest.approx(1 / math.sqrt(2)) for hit in hits)
    assert hits[0].chunk.source_url is not None


def test_index_batches_document_embeddings_within_bound() -> None:
    chunks = make_chunks(3)
    provider = FakeEmbeddingProvider([unit_vector(0)] * 3, unit_vector(0))

    index = ExactVectorIndex(chunks, provider, batch_size=2)

    assert provider.batch_sizes == [2, 1]
    assert [record.chunk for record in index.records] == chunks
    assert all(record.metadata == index.metadata for record in index.records)


@pytest.mark.parametrize(
    ("document_vector", "message"),
    [
        ((1.0,), "维度"),
        ((math.nan,) + (0.0,) * 7, "NaN"),
        ((math.inf,) + (0.0,) * 7, "Infinity"),
        ((0.0,) * 8, "L2"),
        ((2.0,) + (0.0,) * 7, "L2"),
    ],
)
def test_index_rejects_invalid_document_vectors(
    document_vector: Sequence[float],
    message: str,
) -> None:
    provider = FakeEmbeddingProvider([document_vector], unit_vector(0))

    with pytest.raises(EmbeddingContractError, match=message):
        ExactVectorIndex(make_chunks(1), provider)


def test_index_rejects_missing_document_vector() -> None:
    provider = FakeEmbeddingProvider([], unit_vector(0))

    with pytest.raises(EmbeddingContractError, match="数量"):
        ExactVectorIndex(make_chunks(1), provider)


@pytest.mark.parametrize(
    ("query_vector", "message"),
    [
        ((1.0,), "维度"),
        ((math.nan,) + (0.0,) * 7, "NaN"),
        ((0.0,) * 8, "L2"),
    ],
)
def test_search_rejects_invalid_query_vectors(
    query_vector: Sequence[float],
    message: str,
) -> None:
    provider = FakeEmbeddingProvider([unit_vector(0)], query_vector)
    index = ExactVectorIndex(make_chunks(1), provider)

    with pytest.raises(EmbeddingContractError, match=message):
        index.search("public query")


def test_search_rejects_provider_metadata_change() -> None:
    provider = FakeEmbeddingProvider([unit_vector(0)], unit_vector(0))
    index = ExactVectorIndex(make_chunks(1), provider)
    provider._metadata = provider.metadata.model_copy(update={"version": "v2"})

    with pytest.raises(EmbeddingContractError, match="metadata"):
        index.search("public query")


class FailingEmbeddingProvider(FakeEmbeddingProvider):
    def embed_documents(self, texts: Sequence[str]) -> list[Sequence[float]]:
        raise RuntimeError("provider internal detail")

    def embed_query(self, text: str) -> Sequence[float]:
        raise RuntimeError("provider internal detail")


def test_provider_failures_are_mapped_without_internal_message() -> None:
    document_failure = FailingEmbeddingProvider([], unit_vector(0))
    with pytest.raises(EmbeddingProviderError, match="文档 embedding 失败") as caught:
        ExactVectorIndex(make_chunks(1), document_failure)
    assert "internal" not in str(caught.value)

    query_failure = FakeEmbeddingProvider([unit_vector(0)], unit_vector(0))
    index = ExactVectorIndex(make_chunks(1), query_failure)
    query_failure.embed_query = FailingEmbeddingProvider([], unit_vector(0)).embed_query
    with pytest.raises(EmbeddingProviderError, match="查询 embedding 失败") as caught:
        index.search("public query")
    assert "internal" not in str(caught.value)


@pytest.mark.parametrize(
    ("query", "limit"),
    [("", 1), ("   ", 1), ("valid", 0), ("valid", 101)],
)
def test_search_rejects_invalid_query_or_limit(query: str, limit: int) -> None:
    provider = FakeEmbeddingProvider([unit_vector(0)], unit_vector(0))
    index = ExactVectorIndex(make_chunks(1), provider)

    with pytest.raises(ValueError):
        index.search(query, limit=limit)


def test_empty_index_returns_no_hits_without_calling_provider() -> None:
    provider = FailingEmbeddingProvider([], unit_vector(0))

    assert ExactVectorIndex([], provider).search("public evidence") == []


def test_index_rejects_duplicate_chunks_and_invalid_batch_size() -> None:
    chunk = make_chunks(1)[0]
    provider = FakeEmbeddingProvider([unit_vector(0)] * 2, unit_vector(0))

    with pytest.raises(ValueError, match="重复 chunk_id"):
        ExactVectorIndex([chunk, chunk], provider)
    with pytest.raises(ValueError, match="batch_size"):
        ExactVectorIndex([chunk], provider, batch_size=0)


def test_index_enforces_chunk_resource_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(vector_search_module, "MAX_VECTOR_INDEX_CHUNKS", 1)
    provider = FakeEmbeddingProvider([unit_vector(0)] * 2, unit_vector(0))

    with pytest.raises(ValueError, match="向量索引不能超过"):
        ExactVectorIndex(make_chunks(2), provider)
