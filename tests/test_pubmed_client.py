import asyncio
import json
from typing import Any

import httpx
import pytest

from med_evidence_agent.models import EvidenceSource
from med_evidence_agent.public_tools import build_public_tool_registry
from med_evidence_agent.pubmed_client import (
    PubMedClient,
    PubMedHTTPError,
    PubMedNetworkError,
    PubMedResponseError,
    PubMedTimeoutError,
)
from med_evidence_agent.tool_calling import (
    SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
    SEARCH_PUBMED_TOOL_NAME,
)
from med_evidence_agent.tool_errors import ToolTimeoutError, ToolUnavailableError

SEARCH_RESPONSE = {
    "header": {"type": "esearch", "version": "0.3"},
    "esearchresult": {
        "count": "42",
        "retmax": "2",
        "retstart": "0",
        "idlist": ["12345678", "87654321"],
    },
}

FETCH_RESPONSE = """\
<?xml version="1.0" encoding="UTF-8"?>
<PubmedArticleSet>
  <PubmedArticle>
    <MedlineCitation>
      <PMID Version="1">87654321</PMID>
      <Article>
        <Journal>
          <JournalIssue>
            <PubDate><MedlineDate>2025 Winter</MedlineDate></PubDate>
          </JournalIssue>
        </Journal>
        <ArticleTitle>Second public record</ArticleTitle>
      </Article>
    </MedlineCitation>
  </PubmedArticle>
  <PubmedArticle>
    <MedlineCitation>
      <PMID Version="1">12345678</PMID>
      <Article>
        <Journal>
          <JournalIssue>
            <PubDate><Year>2026</Year><Month>Jul</Month></PubDate>
          </JournalIssue>
        </Journal>
        <ArticleTitle>Exercise and <i>public evidence</i></ArticleTitle>
        <Abstract>
          <AbstractText Label="BACKGROUND">First section.</AbstractText>
          <AbstractText Label="RESULTS">Second <b>section</b>.</AbstractText>
        </Abstract>
        <ArticleDate DateType="Electronic">
          <Year>2026</Year><Month>07</Month><Day>30</Day>
        </ArticleDate>
      </Article>
    </MedlineCitation>
  </PubmedArticle>
</PubmedArticleSet>
"""


def make_client(
    handler: httpx.AsyncBaseTransport | Any,
    *,
    timeout_seconds: float = 2.5,
) -> tuple[PubMedClient, httpx.AsyncClient]:
    transport = (
        handler if isinstance(handler, httpx.AsyncBaseTransport) else httpx.MockTransport(handler)
    )
    http_client = httpx.AsyncClient(transport=transport)
    return (
        PubMedClient(
            http_client=http_client,
            base_url="https://eutils.test/entrez/eutils/",
            timeout_seconds=timeout_seconds,
            tool_name="med_evidence_agent_tests",
            email="public@example.test",
        ),
        http_client,
    )


async def test_search_returns_unified_records_in_esearch_order() -> None:
    requests: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/esearch.fcgi"):
            return httpx.Response(200, json=SEARCH_RESPONSE)
        return httpx.Response(200, text=FETCH_RESPONSE)

    client, http_client = make_client(handler)
    async with http_client:
        result = await client.search("  type 2 diabetes exercise  ", limit=2)

    assert result.query == "type 2 diabetes exercise"
    assert result.total_available == 42
    assert [record.source_id for record in result.records] == [
        "PMID-12345678",
        "PMID-87654321",
    ]
    first = result.records[0]
    assert first.source is EvidenceSource.PUBMED
    assert str(first.source_url) == "https://pubmed.ncbi.nlm.nih.gov/12345678/"
    assert first.title == "Exercise and public evidence"
    assert first.abstract == "BACKGROUND: First section.\nRESULTS: Second section."
    assert first.published_date == "2026-07-30"
    assert result.records[1].abstract is None
    assert result.records[1].published_date == "2025 Winter"

    assert [request.url.path.rsplit("/", 1)[-1] for request in requests] == [
        "esearch.fcgi",
        "efetch.fcgi",
    ]
    assert requests[0].url.params["db"] == "pubmed"
    assert requests[0].url.params["term"] == "type 2 diabetes exercise"
    assert requests[0].url.params["retmax"] == "2"
    assert requests[0].url.params["tool"] == "med_evidence_agent_tests"
    assert requests[0].url.params["email"] == "public@example.test"
    assert requests[1].url.params["id"] == "12345678,87654321"
    assert requests[0].extensions["timeout"]["read"] == 2.5


async def test_empty_search_result_does_not_call_efetch() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "esearchresult": {
                    "count": "0",
                    "idlist": [],
                }
            },
        )

    client, http_client = make_client(handler)
    async with http_client:
        result = await client.search("topic with no records", limit=3)

    assert result.total_available == 0
    assert result.records == []
    assert len(requests) == 1
    assert requests[0].url.path.endswith("/esearch.fcgi")


async def test_registry_executes_real_pubmed_handler_with_mock_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/esearch.fcgi"):
            return httpx.Response(
                200,
                json={
                    "esearchresult": {
                        "count": "1",
                        "idlist": ["12345678"],
                    }
                },
            )
        return httpx.Response(200, text=FETCH_RESPONSE)

    client, http_client = make_client(handler)
    registry = build_public_tool_registry(pubmed_client=client)
    async with http_client:
        output = await registry.execute(
            SEARCH_PUBMED_TOOL_NAME,
            json.dumps({"query": "diabetes exercise", "limit": 1}),
        )

    assert output["records"][0] == {
        "source_id": "PMID-12345678",
        "source_url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
        "source": "pubmed",
        "title": "Exercise and public evidence",
        "abstract": "BACKGROUND: First section.\nRESULTS: Second section.",
        "published_date": "2026-07-30",
    }

    with pytest.raises(ToolUnavailableError):
        await registry.execute(
            SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
            json.dumps({"query": "diabetes exercise", "limit": 1}),
        )


async def test_timeout_maps_to_safe_tool_error_without_upstream_message() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("sensitive upstream timeout body", request=request)

    client, http_client = make_client(handler, timeout_seconds=1.25)
    async with http_client:
        with pytest.raises(PubMedTimeoutError) as caught:
            await client.search("diabetes exercise", limit=1)

    assert caught.value.to_record() == {
        "status": "pubmed_timeout",
        "error_type": "PubMedTimeoutError",
        "tool_name": SEARCH_PUBMED_TOOL_NAME,
        "timeout_seconds": 1.25,
    }
    assert "sensitive" not in json.dumps(caught.value.to_record())


async def test_network_failure_maps_to_safe_tool_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("private DNS details", request=request)

    client, http_client = make_client(handler)
    async with http_client:
        with pytest.raises(PubMedNetworkError) as caught:
            await client.search("diabetes exercise", limit=1)

    assert caught.value.to_record() == {
        "status": "pubmed_network_error",
        "error_type": "PubMedNetworkError",
        "tool_name": SEARCH_PUBMED_TOOL_NAME,
    }


async def test_http_failure_does_not_expose_response_body() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text="private provider diagnostic")

    client, http_client = make_client(handler)
    async with http_client:
        with pytest.raises(PubMedHTTPError) as caught:
            await client.search("diabetes exercise", limit=1)

    assert caught.value.to_record() == {
        "status": "pubmed_http_error",
        "error_type": "PubMedHTTPError",
        "tool_name": SEARCH_PUBMED_TOOL_NAME,
        "status_code": 429,
    }
    assert "private provider diagnostic" not in json.dumps(caught.value.to_record())


@pytest.mark.parametrize(
    ("search_response", "fetch_response", "error_code"),
    [
        (httpx.Response(200, text="not-json"), None, "invalid_search_json"),
        (
            httpx.Response(200, json={"esearchresult": {"count": 1, "idlist": []}}),
            None,
            "invalid_search_shape",
        ),
        (
            httpx.Response(
                200,
                json={"esearchresult": {"count": "1", "idlist": ["12345678"]}},
            ),
            httpx.Response(200, text="<not-closed>"),
            "invalid_fetch_xml",
        ),
        (
            httpx.Response(
                200,
                json={"esearchresult": {"count": "1", "idlist": ["99999999"]}},
            ),
            httpx.Response(200, text=FETCH_RESPONSE),
            "missing_requested_records",
        ),
    ],
)
async def test_malformed_responses_map_to_stable_error_code(
    search_response: httpx.Response,
    fetch_response: httpx.Response | None,
    error_code: str,
) -> None:
    call_number = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_number
        call_number += 1
        if call_number == 1:
            return search_response
        if fetch_response is None:
            raise AssertionError("不应执行 EFetch")
        return fetch_response

    client, http_client = make_client(handler)
    async with http_client:
        with pytest.raises(PubMedResponseError) as caught:
            await client.search("diabetes exercise", limit=1)

    assert caught.value.to_record()["response_error_code"] == error_code
    assert set(caught.value.to_record()) == {
        "status",
        "error_type",
        "tool_name",
        "response_error_code",
    }


@pytest.mark.parametrize(
    ("query", "limit"),
    [
        (" ", 1),
        ("ab", 1),
        ("diabetes", 0),
        ("diabetes", 11),
    ],
)
async def test_search_rejects_invalid_arguments_before_http(
    query: str,
    limit: int,
) -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(500)

    client, http_client = make_client(handler)
    async with http_client:
        with pytest.raises(ValueError):
            await client.search(query, limit=limit)

    assert called is False


class BlockingRateLimiter:
    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.calls = 0
        self.cancelled = False

    async def acquire(self) -> None:
        self.calls += 1
        self.started.set()
        try:
            await self.release.wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise


async def test_rate_limit_wait_precedes_http_timeout_and_covers_all_eutilities_requests() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/esearch.fcgi"):
            return httpx.Response(
                200,
                json={"esearchresult": {"count": "1", "idlist": ["12345678"]}},
            )
        if len(requests) == 3:
            return httpx.Response(
                200,
                text=(
                    "<PubmedArticleSet><PubmedArticle><MedlineCitation>"
                    "<PMID>12345678</PMID><Article>"
                    "<ArticleTitle>Direct public record</ArticleTitle>"
                    "</Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"
                ),
            )
        return httpx.Response(200, text=FETCH_RESPONSE)

    limiter = BlockingRateLimiter()
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client = PubMedClient(
        http_client=http_client,
        base_url="https://eutils.test/entrez/eutils",
        timeout_seconds=0.001,
        rate_limiter=limiter,
    )
    async with http_client:
        search_task = asyncio.create_task(client.search("diabetes exercise", limit=1))
        await limiter.started.wait()
        await asyncio.sleep(0.01)
        assert search_task.done() is False
        assert requests == []

        limiter.release.set()
        result = await search_task
        assert result.records[0].source_id == "PMID-12345678"
        assert limiter.calls == 2

        record = await client.get_by_source_id("PMID-12345678")
        assert record.source_id == "PMID-12345678"
        assert limiter.calls == 3

    assert [request.url.path.rsplit("/", 1)[-1] for request in requests] == [
        "esearch.fcgi",
        "efetch.fcgi",
        "efetch.fcgi",
    ]
    assert all(request.extensions["timeout"]["read"] == 0.001 for request in requests)


async def test_tool_timeout_cancels_rate_limit_wait_without_sending_http() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(500)

    limiter = BlockingRateLimiter()
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client = PubMedClient(http_client=http_client, rate_limiter=limiter)
    registry = build_public_tool_registry(
        pubmed_client=client,
        pubmed_handler_timeout_seconds=0.001,
    )

    async with http_client:
        with pytest.raises(ToolTimeoutError):
            await registry.execute(
                SEARCH_PUBMED_TOOL_NAME,
                json.dumps({"query": "diabetes exercise", "limit": 1}),
            )

    assert limiter.cancelled is True
    assert requests == []
