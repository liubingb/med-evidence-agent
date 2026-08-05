import json
from typing import Any, Literal

import httpx
import pytest

from med_evidence_agent.clinical_trials_client import (
    ClinicalTrialsClient,
    ClinicalTrialsHTTPError,
    ClinicalTrialsNetworkError,
    ClinicalTrialsResponseError,
    ClinicalTrialsTimeoutError,
)
from med_evidence_agent.public_tools import build_public_tool_registry
from med_evidence_agent.pubmed_client import (
    PubMedClient,
    PubMedHTTPError,
    PubMedNetworkError,
    PubMedResponseError,
    PubMedTimeoutError,
)
from med_evidence_agent.tool_calling import GET_SOURCE_METADATA_TOOL_NAME
from med_evidence_agent.tool_errors import SourceNotFoundError

Provider = Literal["pubmed", "clinical_trials"]

PUBMED_FETCH_RESPONSE = """\
<?xml version="1.0" encoding="UTF-8"?>
<PubmedArticleSet>
  <PubmedArticle>
    <MedlineCitation>
      <PMID Version="1">12345678</PMID>
      <Article>
        <ArticleTitle>Direct public PubMed record</ArticleTitle>
        <Abstract><AbstractText>A public abstract.</AbstractText></Abstract>
        <ArticleDate><Year>2026</Year><Month>08</Month><Day>05</Day></ArticleDate>
      </Article>
    </MedlineCitation>
  </PubmedArticle>
</PubmedArticleSet>
"""

CLINICAL_TRIAL_STUDY = {
    "protocolSection": {
        "identificationModule": {
            "nctId": "NCT01234567",
            "briefTitle": "Direct public trial record",
        },
        "descriptionModule": {"briefSummary": "A public trial summary."},
        "statusModule": {"studyFirstPostDateStruct": {"date": "2026-08-05", "type": "ACTUAL"}},
    }
}


def _client(
    provider: Provider,
    handler: httpx.AsyncBaseTransport | Any,
    *,
    timeout_seconds: float = 1.25,
) -> tuple[PubMedClient | ClinicalTrialsClient, httpx.AsyncClient, str]:
    transport = (
        handler if isinstance(handler, httpx.AsyncBaseTransport) else httpx.MockTransport(handler)
    )
    http_client = httpx.AsyncClient(transport=transport)
    if provider == "pubmed":
        return (
            PubMedClient(
                http_client=http_client,
                base_url="https://eutils.test/entrez/eutils",
                timeout_seconds=timeout_seconds,
                tool_name="med_evidence_agent_tests",
                email="public@example.test",
            ),
            http_client,
            "PMID-12345678",
        )
    return (
        ClinicalTrialsClient(
            http_client=http_client,
            base_url="https://clinicaltrials.test/api/v2",
            timeout_seconds=timeout_seconds,
        ),
        http_client,
        "NCT01234567",
    )


async def _fetch(
    provider: Provider,
    handler: httpx.AsyncBaseTransport | Any,
    *,
    timeout_seconds: float = 1.25,
) -> Any:
    client, http_client, source_id = _client(
        provider,
        handler,
        timeout_seconds=timeout_seconds,
    )
    async with http_client:
        return await client.get_by_source_id(source_id)


async def test_registry_dispatches_pubmed_id_to_direct_efetch() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, text=PUBMED_FETCH_RESPONSE)

    client, http_client, source_id = _client("pubmed", handler)
    assert isinstance(client, PubMedClient)
    registry = build_public_tool_registry(pubmed_client=client)
    async with http_client:
        output = await registry.execute(
            GET_SOURCE_METADATA_TOOL_NAME,
            json.dumps({"source_id": source_id}),
        )

    assert output == {
        "source_id": "PMID-12345678",
        "source_url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
        "source": "pubmed",
        "title": "Direct public PubMed record",
        "abstract": "A public abstract.",
        "published_date": "2026-08-05",
    }
    assert len(requests) == 1
    assert requests[0].url.path.endswith("/efetch.fcgi")
    assert requests[0].url.params["id"] == "12345678"
    assert requests[0].url.params["db"] == "pubmed"


async def test_registry_dispatches_nct_id_to_direct_study_endpoint() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=CLINICAL_TRIAL_STUDY)

    client, http_client, source_id = _client("clinical_trials", handler)
    assert isinstance(client, ClinicalTrialsClient)
    registry = build_public_tool_registry(clinical_trials_client=client)
    async with http_client:
        output = await registry.execute(
            GET_SOURCE_METADATA_TOOL_NAME,
            json.dumps({"source_id": source_id}),
        )

    assert output == {
        "source_id": "NCT01234567",
        "source_url": "https://clinicaltrials.gov/study/NCT01234567",
        "source": "clinical_trials",
        "title": "Direct public trial record",
        "abstract": "A public trial summary.",
        "published_date": "2026-08-05",
    }
    assert len(requests) == 1
    assert requests[0].url.path == "/api/v2/studies/NCT01234567"
    assert requests[0].url.params["format"] == "json"
    assert requests[0].url.params["fields"] == (
        "NCTId,BriefTitle,OfficialTitle,BriefSummary,StudyFirstPostDate"
    )


@pytest.mark.parametrize("provider", ["pubmed", "clinical_trials"])
async def test_source_metadata_not_found_has_one_stable_safe_status(provider: Provider) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if provider == "pubmed":
            return httpx.Response(200, text="<PubmedArticleSet />")
        return httpx.Response(404, text="private provider not-found diagnostic")

    with pytest.raises(SourceNotFoundError) as caught:
        await _fetch(provider, handler)

    assert caught.value.to_record() == {
        "status": "source_not_found",
        "error_type": "SourceNotFoundError",
        "tool_name": GET_SOURCE_METADATA_TOOL_NAME,
    }
    assert "private" not in json.dumps(caught.value.to_record())


@pytest.mark.parametrize(
    ("provider", "error_type", "status"),
    [
        ("pubmed", PubMedTimeoutError, "pubmed_timeout"),
        ("clinical_trials", ClinicalTrialsTimeoutError, "clinical_trials_timeout"),
    ],
)
async def test_source_metadata_timeout_is_safe(
    provider: Provider,
    error_type: type[PubMedTimeoutError] | type[ClinicalTrialsTimeoutError],
    status: str,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("private timeout detail", request=request)

    with pytest.raises(error_type) as caught:
        await _fetch(provider, handler)

    assert caught.value.to_record() == {
        "status": status,
        "error_type": error_type.__name__,
        "tool_name": GET_SOURCE_METADATA_TOOL_NAME,
        "timeout_seconds": 1.25,
    }


@pytest.mark.parametrize(
    ("provider", "error_type", "status"),
    [
        ("pubmed", PubMedNetworkError, "pubmed_network_error"),
        ("clinical_trials", ClinicalTrialsNetworkError, "clinical_trials_network_error"),
    ],
)
async def test_source_metadata_network_failure_is_safe(
    provider: Provider,
    error_type: type[PubMedNetworkError] | type[ClinicalTrialsNetworkError],
    status: str,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("private DNS detail", request=request)

    with pytest.raises(error_type) as caught:
        await _fetch(provider, handler)

    assert caught.value.to_record() == {
        "status": status,
        "error_type": error_type.__name__,
        "tool_name": GET_SOURCE_METADATA_TOOL_NAME,
    }


@pytest.mark.parametrize(
    ("provider", "error_type", "status"),
    [
        ("pubmed", PubMedHTTPError, "pubmed_http_error"),
        ("clinical_trials", ClinicalTrialsHTTPError, "clinical_trials_http_error"),
    ],
)
async def test_source_metadata_http_failure_is_safe(
    provider: Provider,
    error_type: type[PubMedHTTPError] | type[ClinicalTrialsHTTPError],
    status: str,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text="private provider diagnostic")

    with pytest.raises(error_type) as caught:
        await _fetch(provider, handler)

    assert caught.value.to_record() == {
        "status": status,
        "error_type": error_type.__name__,
        "tool_name": GET_SOURCE_METADATA_TOOL_NAME,
        "status_code": 429,
    }
    assert "private provider diagnostic" not in json.dumps(caught.value.to_record())


@pytest.mark.parametrize(
    ("provider", "response", "error_type", "error_code"),
    [
        (
            "pubmed",
            httpx.Response(200, text="<not-closed>"),
            PubMedResponseError,
            "invalid_fetch_xml",
        ),
        (
            "clinical_trials",
            httpx.Response(200, text="not-json"),
            ClinicalTrialsResponseError,
            "invalid_study_json",
        ),
    ],
)
async def test_source_metadata_corrupt_response_has_stable_error_code(
    provider: Provider,
    response: httpx.Response,
    error_type: type[PubMedResponseError] | type[ClinicalTrialsResponseError],
    error_code: str,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return response

    with pytest.raises(error_type) as caught:
        await _fetch(provider, handler)

    assert caught.value.to_record() == {
        "status": caught.value.status,
        "error_type": error_type.__name__,
        "tool_name": GET_SOURCE_METADATA_TOOL_NAME,
        "response_error_code": error_code,
    }
