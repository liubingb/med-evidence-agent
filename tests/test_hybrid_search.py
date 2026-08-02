from pathlib import Path

import pytest

import med_evidence_agent.hybrid_search as hybrid_search_module
from med_evidence_agent.bm25 import BM25Index, BM25SearchHit
from med_evidence_agent.corpus import EvidenceChunk, build_corpus, load_evidence_records_json
from med_evidence_agent.hybrid_search import reciprocal_rank_fusion
from med_evidence_agent.models import EvidenceRecord
from med_evidence_agent.vector_search import (
    ExactVectorIndex,
    HashingEmbeddingProvider,
    VectorSearchHit,
)

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_RECORDS_PATH = ROOT / "data" / "public_evidence_records.json"


def make_chunks(count: int = 3) -> list[EvidenceChunk]:
    records = [
        EvidenceRecord(
            source_id=f"PMID-{23_456_780 + index}",
            source_url=f"https://pubmed.ncbi.nlm.nih.gov/{23_456_780 + index}/",
            source="pubmed",
            title=f"Public hybrid evidence {index}",
            abstract=None,
            published_date="2026-Aug-02",
        )
        for index in range(count)
    ]
    return build_corpus(records)


def bm25_hit(rank: int, chunk: EvidenceChunk, *, score: float = 1.0) -> BM25SearchHit:
    return BM25SearchHit(rank=rank, score=score, chunk=chunk)


def vector_hit(rank: int, chunk: EvidenceChunk, *, score: float = 0.5) -> VectorSearchHit:
    return VectorSearchHit(rank=rank, score=score, chunk=chunk)


def test_rrf_hits_expected_public_source_deterministically() -> None:
    chunks = build_corpus(load_evidence_records_json(PUBLIC_RECORDS_PATH))
    query = "structured exercise insulin resistance type 2 diabetes"
    bm25_hits = BM25Index(chunks).search(query, limit=3)
    vector_hits = ExactVectorIndex(chunks, HashingEmbeddingProvider()).search(query, limit=3)

    first = reciprocal_rank_fusion(bm25_hits, vector_hits, limit=3)
    second = reciprocal_rank_fusion(bm25_hits, vector_hits, limit=3)

    assert first == second
    assert first[0].chunk.source_id == "PMID-30553010"
    assert first[0].bm25_rank == 1
    assert first[0].vector_rank == 1


def test_rrf_merges_duplicate_chunks_and_records_route_ranks() -> None:
    first, second, third = make_chunks()

    hits = reciprocal_rank_fusion(
        [bm25_hit(1, first, score=100.0), bm25_hit(2, second, score=1.0)],
        [vector_hit(1, second, score=0.01), vector_hit(2, third, score=0.99)],
        limit=3,
    )

    assert [hit.chunk for hit in hits] == [second, first, third]
    assert hits[0].score == pytest.approx(1 / 62 + 1 / 61)
    assert (hits[0].bm25_rank, hits[0].vector_rank) == (2, 1)
    assert (hits[1].bm25_rank, hits[1].vector_rank) == (1, None)
    assert (hits[2].bm25_rank, hits[2].vector_rank) == (None, 2)


def test_rrf_supports_one_or_both_routes_being_empty() -> None:
    first, second = make_chunks(2)
    vector_hits = [vector_hit(1, second), vector_hit(2, first)]

    fused = reciprocal_rank_fusion([], vector_hits, limit=2)

    assert [hit.chunk for hit in fused] == [second, first]
    assert [hit.vector_rank for hit in fused] == [1, 2]
    assert all(hit.bm25_rank is None for hit in fused)
    assert reciprocal_rank_fusion([], []) == []


def test_rrf_stabilizes_equal_scores_by_chunk_id_and_preserves_source() -> None:
    first, second = reversed(make_chunks(2))

    hits = reciprocal_rank_fusion(
        [bm25_hit(1, first)],
        [vector_hit(1, second)],
        limit=2,
    )

    assert [hit.chunk.chunk_id for hit in hits] == sorted((first.chunk_id, second.chunk_id))
    assert hits[0].chunk.source_url is not None


@pytest.mark.parametrize(("limit", "rrf_k"), [(0, 60), (101, 60), (1, 0), (1, 1001)])
def test_rrf_rejects_invalid_parameters(limit: int, rrf_k: int) -> None:
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([], [], limit=limit, rrf_k=rrf_k)


def test_rrf_rejects_non_contiguous_or_duplicate_route_entries() -> None:
    first, second = make_chunks(2)

    with pytest.raises(ValueError, match="rank"):
        reciprocal_rank_fusion([bm25_hit(2, first)], [])
    with pytest.raises(ValueError, match="rank"):
        reciprocal_rank_fusion([bm25_hit(1, first), bm25_hit(1, second)], [])
    with pytest.raises(ValueError, match="重复 chunk_id"):
        reciprocal_rank_fusion([bm25_hit(1, first), bm25_hit(2, first)], [])


def test_rrf_rejects_conflicting_chunk_content_between_routes() -> None:
    chunk = make_chunks(1)[0]
    conflicting_chunk = chunk.model_copy(update={"title": "Conflicting public title"})

    with pytest.raises(ValueError, match="不一致"):
        reciprocal_rank_fusion([bm25_hit(1, chunk)], [vector_hit(1, conflicting_chunk)])


def test_rrf_enforces_per_route_resource_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    first, second = make_chunks(2)
    monkeypatch.setattr(hybrid_search_module, "MAX_FUSION_INPUT_HITS", 1)

    with pytest.raises(ValueError, match="不能超过"):
        reciprocal_rank_fusion([bm25_hit(1, first), bm25_hit(2, second)], [])
