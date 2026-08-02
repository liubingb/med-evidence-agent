from collections.abc import Sequence
from pathlib import Path

import pytest
from pydantic import ValidationError

from med_evidence_agent.corpus import build_corpus, write_corpus_jsonl
from med_evidence_agent.models import EvidenceRecord
from med_evidence_agent.retrieval_service import (
    CorpusInvalidError,
    CorpusUnavailableError,
    HybridRetrievalQuery,
    HybridRetrievalService,
    RetrievalIndexBuildError,
    RetrievalIndexQueryError,
)
from med_evidence_agent.vector_search import EmbeddingMetadata, HashingEmbeddingProvider

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_CORPUS_PATH = ROOT / "data" / "corpus" / "pubmed_evidence.jsonl"


def make_chunks():
    return build_corpus(
        [
            EvidenceRecord(
                source_id="PMID-12345678",
                source_url="https://pubmed.ncbi.nlm.nih.gov/12345678/",
                source="pubmed",
                title="Public exercise evidence",
                abstract="Exercise and insulin resistance in type 2 diabetes.",
                published_date="2026-Aug-02",
            )
        ]
    )


def test_service_loads_committed_corpus_and_returns_stable_hybrid_hits() -> None:
    service = HybridRetrievalService.from_corpus_jsonl(COMMITTED_CORPUS_PATH)
    request = HybridRetrievalQuery(
        query="structured exercise insulin resistance type 2 diabetes",
        limit=3,
    )

    first = service.search(request)
    second = service.search(request)

    assert first == second
    assert first.query == request
    assert first.corpus_schema_version == "evidence-corpus-v1"
    assert first.embedding.version == "token-hashing-l2-v1"
    assert first.fusion_version == "reciprocal-rank-fusion-v1"
    assert first.rrf_k == 60
    assert first.hits[0].chunk.source_id == "PMID-30553010"
    assert first.hits[0].bm25_rank == 1
    assert first.hits[0].vector_rank == 1
    assert str(first.hits[0].chunk.source_url).startswith("https://pubmed.ncbi.nlm.nih.gov/")


def test_valid_query_with_no_bm25_match_still_returns_vector_results() -> None:
    service = HybridRetrievalService(make_chunks())

    result = service.search(HybridRetrievalQuery(query="unmatchedtoken", limit=1))

    assert len(result.hits) == 1
    assert result.hits[0].bm25_rank is None
    assert result.hits[0].vector_rank == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"query": "   ", "limit": 1},
        {"query": "---", "limit": 1},
        {"query": "public evidence", "limit": 0},
        {"query": "public evidence", "limit": 101},
        {"query": "public evidence", "unexpected": True},
    ],
)
def test_query_contract_rejects_empty_unsearchable_bounded_or_extra_input(payload) -> None:
    with pytest.raises(ValidationError):
        HybridRetrievalQuery.model_validate(payload)


def test_missing_corpus_maps_to_safe_unavailable_status(tmp_path: Path) -> None:
    missing_path = tmp_path / "private-name-must-not-leak.jsonl"

    with pytest.raises(CorpusUnavailableError) as caught:
        HybridRetrievalService.from_corpus_jsonl(missing_path)

    assert caught.value.status == "corpus_unavailable"
    assert caught.value.to_record() == {
        "status": "corpus_unavailable",
        "error_type": "CorpusUnavailableError",
    }
    assert str(missing_path) not in str(caught.value)


def test_invalid_corpus_maps_to_safe_status_and_line_number(tmp_path: Path) -> None:
    path = tmp_path / "broken.jsonl"
    path.write_text("not-json\n", encoding="utf-8")

    with pytest.raises(CorpusInvalidError) as caught:
        HybridRetrievalService.from_corpus_jsonl(path)

    assert caught.value.to_record() == {
        "status": "corpus_invalid",
        "error_type": "CorpusInvalidError",
        "line_number": 1,
    }
    assert "not-json" not in str(caught.value)


def test_non_utf8_corpus_maps_to_invalid_status(tmp_path: Path) -> None:
    path = tmp_path / "non-utf8.jsonl"
    path.write_bytes(b"\xff\n")

    with pytest.raises(CorpusInvalidError) as caught:
        HybridRetrievalService.from_corpus_jsonl(path)

    assert caught.value.status == "corpus_invalid"
    assert caught.value.line_number is None


def test_empty_corpus_maps_to_index_build_failure(tmp_path: Path) -> None:
    path = tmp_path / "empty.jsonl"
    write_corpus_jsonl(path, [])

    with pytest.raises(RetrievalIndexBuildError) as caught:
        HybridRetrievalService.from_corpus_jsonl(path)

    assert caught.value.to_record() == {
        "status": "retrieval_index_build_failed",
        "error_type": "RetrievalIndexBuildError",
    }


class FailingDocumentProvider(HashingEmbeddingProvider):
    def embed_documents(self, texts: Sequence[str]):
        raise RuntimeError("provider private detail")


def test_provider_build_failure_maps_to_safe_index_status() -> None:
    with pytest.raises(RetrievalIndexBuildError) as caught:
        HybridRetrievalService(make_chunks(), embedding_provider=FailingDocumentProvider())

    assert caught.value.status == "retrieval_index_build_failed"
    assert "private detail" not in str(caught.value)


class MutableMetadataProvider(HashingEmbeddingProvider):
    def __init__(self) -> None:
        super().__init__()
        self.changed = False

    @property
    def metadata(self) -> EmbeddingMetadata:
        metadata = super().metadata
        if self.changed:
            return metadata.model_copy(update={"version": "incompatible-v2"})
        return metadata


def test_query_time_index_failure_maps_to_safe_status() -> None:
    provider = MutableMetadataProvider()
    service = HybridRetrievalService(make_chunks(), embedding_provider=provider)
    provider.changed = True

    with pytest.raises(RetrievalIndexQueryError) as caught:
        service.search(HybridRetrievalQuery(query="public evidence"))

    assert caught.value.to_record() == {
        "status": "retrieval_index_query_failed",
        "error_type": "RetrievalIndexQueryError",
    }
    assert "metadata" not in str(caught.value)


def test_invalid_rrf_configuration_is_rejected_before_index_build() -> None:
    with pytest.raises(ValueError, match="rrf_k"):
        HybridRetrievalService(make_chunks(), rrf_k=0)
