import json

import pytest

from med_evidence_agent.models import EvidenceRecord, EvidenceSearchResult, EvidenceSource
from med_evidence_agent.online_rag import (
    ONLINE_RAG_CANDIDATE_LIMIT,
    ONLINE_RAG_TOP_K,
    OnlinePubMedRagService,
)
from med_evidence_agent.public_tools import build_online_pubmed_rag_registry
from med_evidence_agent.retrieval_service import (
    HybridRetrievalService,
    RetrievalIndexQueryError,
)
from med_evidence_agent.tool_calling import SEARCH_PUBMED_RAG_TOOL_NAME
from med_evidence_agent.tool_errors import OnlineEvidenceRetrievalError


def _record(index: int, *, text: str | None = None) -> EvidenceRecord:
    return EvidenceRecord(
        source_id=f"PMID-{10_000_000 + index}",
        source_url=f"https://pubmed.ncbi.nlm.nih.gov/{10_000_000 + index}/",
        source=EvidenceSource.PUBMED,
        title=f"Public evidence record {index}",
        abstract=text or f"General public medical evidence abstract number {index}.",
        published_date="2026",
    )


class StubPubMedClient:
    def __init__(self, result: EvidenceSearchResult) -> None:
        self.result = result
        self.calls: list[tuple[str, int]] = []

    async def search(self, query: str, *, limit: int) -> EvidenceSearchResult:
        self.calls.append((query, limit))
        return self.result


async def test_online_rag_fetches_ten_candidates_and_returns_only_top_five_chunks() -> None:
    query = "structured exercise blood pressure evidence"
    records = [
        _record(
            index,
            text=(
                "Structured exercise lowers blood pressure in hypertension." if index == 3 else None
            ),
        )
        for index in range(1, 11)
    ]
    client = StubPubMedClient(
        EvidenceSearchResult(query=query, total_available=87, records=records)
    )

    result = await OnlinePubMedRagService(client).search(query)
    payload = result.model_dump(mode="json")

    assert client.calls == [(query, ONLINE_RAG_CANDIDATE_LIMIT)]
    assert result.candidate_record_count == 10
    assert result.candidate_chunk_count == 10
    assert len(result.hits) == ONLINE_RAG_TOP_K
    assert result.hits[0].chunk.source_id == "PMID-10000003"
    assert result.embedding is not None
    assert result.fusion_version == "reciprocal-rank-fusion-v1"
    assert "records" not in payload
    assert {hit.chunk.source_id for hit in result.hits}.issubset(
        {record.source_id for record in records}
    )


async def test_online_rag_empty_search_does_not_build_an_index() -> None:
    query = "rare public evidence"
    client = StubPubMedClient(EvidenceSearchResult(query=query, total_available=0, records=[]))

    result = await OnlinePubMedRagService(client).search(query)

    assert result.candidate_record_count == 0
    assert result.candidate_chunk_count == 0
    assert result.embedding is None
    assert result.fusion_version is None
    assert result.hits == []


async def test_online_rag_registry_maps_index_failure_without_leaking_query() -> None:
    private_marker = "private-query-marker"
    duplicate = _record(1, text=private_marker)
    client = StubPubMedClient(
        EvidenceSearchResult(
            query=private_marker,
            total_available=2,
            records=[duplicate, duplicate],
        )
    )
    registry = build_online_pubmed_rag_registry(OnlinePubMedRagService(client))

    with pytest.raises(OnlineEvidenceRetrievalError) as caught:
        await registry.execute(
            SEARCH_PUBMED_RAG_TOOL_NAME,
            json.dumps({"query": private_marker}),
        )

    assert caught.value.to_record() == {
        "status": "online_rag_index_build_failed",
        "error_type": "OnlineEvidenceRetrievalError",
        "tool_name": SEARCH_PUBMED_RAG_TOOL_NAME,
    }
    assert private_marker not in str(caught.value)
    assert private_marker not in json.dumps(caught.value.to_record())


async def test_online_rag_registry_maps_query_failure_without_leaking_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_marker = "private-query-marker"
    client = StubPubMedClient(
        EvidenceSearchResult(
            query=private_marker,
            total_available=1,
            records=[_record(1)],
        )
    )

    def fail_query(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise RetrievalIndexQueryError

    monkeypatch.setattr(HybridRetrievalService, "search", fail_query)
    registry = build_online_pubmed_rag_registry(OnlinePubMedRagService(client))

    with pytest.raises(OnlineEvidenceRetrievalError) as caught:
        await registry.execute(
            SEARCH_PUBMED_RAG_TOOL_NAME,
            json.dumps({"query": private_marker}),
        )

    assert caught.value.to_record() == {
        "status": "online_rag_query_failed",
        "error_type": "OnlineEvidenceRetrievalError",
        "tool_name": SEARCH_PUBMED_RAG_TOOL_NAME,
    }
    assert private_marker not in str(caught.value)
    assert private_marker not in json.dumps(caught.value.to_record())
