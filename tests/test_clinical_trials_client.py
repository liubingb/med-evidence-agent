import asyncio
import json
from typing import Any

import httpx
import pytest

from med_evidence_agent.clinical_trials_client import (
    ClinicalTrialsClient,
    ClinicalTrialsHTTPError,
    ClinicalTrialsNetworkError,
    ClinicalTrialsResponseError,
    ClinicalTrialsTimeoutError,
)
from med_evidence_agent.models import EvidenceSource
from med_evidence_agent.public_tools import build_public_tool_registry
from med_evidence_agent.tool_calling import (
    GET_SOURCE_METADATA_TOOL_NAME,
    SEARCH_TRIALS_TOOL_NAME,
    TrialStatus,
)
from med_evidence_agent.tool_errors import ToolTimeoutError, ToolUnavailableError

SEARCH_RESPONSE = {
    "studies": [
        {
            "protocolSection": {
                "identificationModule": {
                    "nctId": "NCT01234567",
                    "briefTitle": "Brief public trial title",
                    "officialTitle": "Official public trial title",
                },
                "descriptionModule": {"briefSummary": "A public summary."},
                "statusModule": {
                    "studyFirstPostDateStruct": {
                        "date": "2026-07-30",
                        "type": "ACTUAL",
                    }
                },
            }
        },
        {
            "protocolSection": {
                "identificationModule": {
                    "nctId": "NCT07654321",
                    "briefTitle": "Second public trial",
                }
            }
        },
    ],
    "totalCount": 42,
}


def make_client(
    handler: httpx.AsyncBaseTransport | Any,
    *,
    timeout_seconds: float = 2.5,
) -> tuple[ClinicalTrialsClient, httpx.AsyncClient]:
    transport = (
        handler if isinstance(handler, httpx.AsyncBaseTransport) else httpx.MockTransport(handler)
    )
    http_client = httpx.AsyncClient(transport=transport)
    return (
        ClinicalTrialsClient(
            http_client=http_client,
            base_url="https://clinicaltrials.test/api/v2/",
            timeout_seconds=timeout_seconds,
        ),
        http_client,
    )


async def test_search_returns_unified_records_in_api_order() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=SEARCH_RESPONSE)

    client, http_client = make_client(handler)
    async with http_client:
        result = await client.search(
            "  type 2 diabetes exercise  ",
            status=TrialStatus.RECRUITING,
            limit=2,
        )

    assert result.query == "type 2 diabetes exercise"
    assert result.total_available == 42
    assert [record.source_id for record in result.records] == [
        "NCT01234567",
        "NCT07654321",
    ]
    first = result.records[0]
    assert first.source is EvidenceSource.CLINICAL_TRIALS
    assert str(first.source_url) == "https://clinicaltrials.gov/study/NCT01234567"
    assert first.title == "Official public trial title"
    assert first.abstract == "A public summary."
    assert first.published_date == "2026-07-30"
    assert result.records[1].title == "Second public trial"
    assert result.records[1].abstract is None
    assert result.records[1].published_date is None

    assert len(requests) == 1
    request = requests[0]
    assert request.url.path == "/api/v2/studies"
    assert request.url.params["query.term"] == "type 2 diabetes exercise"
    assert request.url.params["pageSize"] == "2"
    assert request.url.params["countTotal"] == "true"
    assert request.url.params["format"] == "json"
    assert request.url.params["filter.overallStatus"] == "RECRUITING"
    assert request.url.params["fields"] == (
        "NCTId,BriefTitle,OfficialTitle,BriefSummary,StudyFirstPostDate"
    )
    assert request.extensions["timeout"]["read"] == 2.5


@pytest.mark.parametrize(
    ("status", "expected_filter"),
    [
        (TrialStatus.ALL, None),
        (TrialStatus.ACTIVE, "ACTIVE_NOT_RECRUITING"),
        (TrialStatus.COMPLETED, "COMPLETED"),
    ],
)
async def test_search_maps_status_filter(
    status: TrialStatus,
    expected_filter: str | None,
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"studies": [], "totalCount": 0})

    client, http_client = make_client(handler)
    async with http_client:
        result = await client.search("public condition", status=status, limit=3)

    assert result.records == []
    assert result.total_available == 0
    assert requests[0].url.params.get("filter.overallStatus") == expected_filter


async def test_registry_executes_real_trials_handler_and_keeps_metadata_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"studies": [SEARCH_RESPONSE["studies"][0]], "totalCount": 1},
        )

    client, http_client = make_client(handler)
    registry = build_public_tool_registry(clinical_trials_client=client)
    async with http_client:
        output = await registry.execute(
            SEARCH_TRIALS_TOOL_NAME,
            json.dumps({"condition": "diabetes", "status": "active", "limit": 1}),
        )

    assert output["records"][0] == {
        "source_id": "NCT01234567",
        "source_url": "https://clinicaltrials.gov/study/NCT01234567",
        "source": "clinical_trials",
        "title": "Official public trial title",
        "abstract": "A public summary.",
        "published_date": "2026-07-30",
    }
    with pytest.raises(ToolUnavailableError):
        await registry.execute(
            GET_SOURCE_METADATA_TOOL_NAME,
            json.dumps({"source_id": "NCT-01234567"}),
        )


async def test_registry_applies_total_handler_timeout() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0.05)
        return httpx.Response(200, json={"studies": [], "totalCount": 0})

    client, http_client = make_client(handler)
    registry = build_public_tool_registry(
        clinical_trials_client=client,
        clinical_trials_handler_timeout_seconds=0.001,
    )
    async with http_client:
        with pytest.raises(ToolTimeoutError) as caught:
            await registry.execute(
                SEARCH_TRIALS_TOOL_NAME,
                json.dumps({"condition": "diabetes", "status": "all", "limit": 1}),
            )

    assert caught.value.to_record() == {
        "status": "tool_timeout",
        "error_type": "ToolTimeoutError",
        "tool_name": SEARCH_TRIALS_TOOL_NAME,
        "timeout_seconds": 0.001,
    }


async def test_timeout_maps_to_safe_tool_error_without_upstream_message() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("sensitive upstream timeout", request=request)

    client, http_client = make_client(handler, timeout_seconds=1.25)
    async with http_client:
        with pytest.raises(ClinicalTrialsTimeoutError) as caught:
            await client.search("diabetes", status=TrialStatus.ALL, limit=1)

    assert caught.value.to_record() == {
        "status": "clinical_trials_timeout",
        "error_type": "ClinicalTrialsTimeoutError",
        "tool_name": SEARCH_TRIALS_TOOL_NAME,
        "timeout_seconds": 1.25,
    }
    assert "sensitive" not in json.dumps(caught.value.to_record())


async def test_network_failure_maps_to_safe_tool_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("private DNS details", request=request)

    client, http_client = make_client(handler)
    async with http_client:
        with pytest.raises(ClinicalTrialsNetworkError) as caught:
            await client.search("diabetes", status=TrialStatus.ALL, limit=1)

    assert caught.value.to_record() == {
        "status": "clinical_trials_network_error",
        "error_type": "ClinicalTrialsNetworkError",
        "tool_name": SEARCH_TRIALS_TOOL_NAME,
    }


async def test_http_failure_does_not_expose_response_body() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text="private provider diagnostic")

    client, http_client = make_client(handler)
    async with http_client:
        with pytest.raises(ClinicalTrialsHTTPError) as caught:
            await client.search("diabetes", status=TrialStatus.ALL, limit=1)

    assert caught.value.to_record() == {
        "status": "clinical_trials_http_error",
        "error_type": "ClinicalTrialsHTTPError",
        "tool_name": SEARCH_TRIALS_TOOL_NAME,
        "status_code": 429,
    }
    assert "private provider diagnostic" not in json.dumps(caught.value.to_record())


@pytest.mark.parametrize(
    ("response", "error_code"),
    [
        (httpx.Response(200, text="not-json"), "invalid_search_json"),
        (httpx.Response(200, content=b"\xff"), "invalid_search_json"),
        (httpx.Response(200, json={"studies": []}), "invalid_search_shape"),
        (
            httpx.Response(
                200,
                json={
                    "studies": [{"protocolSection": {"identificationModule": {}}}],
                    "totalCount": 1,
                },
            ),
            "invalid_study_record",
        ),
        (
            httpx.Response(
                200,
                json={
                    "studies": [
                        SEARCH_RESPONSE["studies"][0],
                        SEARCH_RESPONSE["studies"][0],
                    ],
                    "totalCount": 2,
                },
            ),
            "duplicate_study_record",
        ),
    ],
)
async def test_malformed_responses_map_to_stable_error_code(
    response: httpx.Response,
    error_code: str,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return response

    client, http_client = make_client(handler)
    async with http_client:
        with pytest.raises(ClinicalTrialsResponseError) as caught:
            await client.search("diabetes", status=TrialStatus.ALL, limit=1)

    assert caught.value.to_record()["response_error_code"] == error_code
    assert set(caught.value.to_record()) == {
        "status",
        "error_type",
        "tool_name",
        "response_error_code",
    }


@pytest.mark.parametrize(
    ("condition", "limit"),
    [(" ", 1), ("ab", 1), ("diabetes", 0), ("diabetes", 11)],
)
async def test_search_rejects_invalid_arguments_before_http(
    condition: str,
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
            await client.search(condition, status=TrialStatus.ALL, limit=limit)

    assert called is False
