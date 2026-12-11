import asyncio
import json
import traceback
from importlib.metadata import version
from pathlib import Path
from typing import Any

import httpx
import pytest

from med_evidence_agent.agent_model import AgentModelWorkflow
from med_evidence_agent.api import create_app, get_analyzer
from med_evidence_agent.retrieval_service import HybridRetrievalService
from med_evidence_agent.runtime import RuntimeStartupError, runtime_resource_context
from med_evidence_agent.settings import Settings
from med_evidence_agent.tool_calling import (
    SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
    SEARCH_PUBMED_RAG_TOOL_NAME,
    SEARCH_PUBMED_TOOL_NAME,
    SEARCH_TRIALS_TOOL_NAME,
)

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_CORPUS_PATH = ROOT / "data" / "corpus" / "pubmed_evidence.jsonl"


def _settings(tmp_path: Path, *, corpus_path: Path = COMMITTED_CORPUS_PATH) -> Settings:
    return Settings(
        _env_file=None,
        deepseek_api_key="",
        deepseek_run_log_path=tmp_path / "runtime" / "runs.jsonl",
        local_evidence_corpus_path=corpus_path,
        pubmed_base_url="https://eutils.test/entrez/eutils",
        clinical_trials_base_url="https://clinicaltrials.test/api/v2",
    )


def _http_client(requests: list[httpx.Request]) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(500)

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


class CountingRateLimiter:
    def __init__(self) -> None:
        self.calls = 0

    async def acquire(self) -> None:
        self.calls += 1


async def test_runtime_builds_index_once_and_isolates_concurrent_requests(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    build_paths: list[Path] = []
    original_builder = HybridRetrievalService.from_corpus_jsonl

    def counted_builder(
        cls: type[HybridRetrievalService],
        path: str | Path,
        **kwargs: Any,
    ) -> HybridRetrievalService:
        del cls
        build_paths.append(Path(path))
        return original_builder(path, **kwargs)

    monkeypatch.setattr(
        HybridRetrievalService,
        "from_corpus_jsonl",
        classmethod(counted_builder),
    )
    public_requests: list[httpx.Request] = []
    pubmed_http_client = _http_client(public_requests)
    trials_http_client = _http_client(public_requests)

    async with runtime_resource_context(
        settings=_settings(tmp_path),
        pubmed_http_client=pubmed_http_client,
        clinical_trials_http_client=trials_http_client,
    ) as resources:
        first_analyzer = resources.create_analyzer()
        second_analyzer = resources.create_analyzer()
        online_analyzer = resources.create_online_pubmed_analyzer()

        assert first_analyzer is not second_analyzer
        assert first_analyzer.model is not second_analyzer.model
        assert first_analyzer.model.calls is not second_analyzer.model.calls
        assert (
            first_analyzer.model.budget_gate
            is second_analyzer.model.budget_gate
            is resources.deepseek_budget_gate
        )
        assert first_analyzer.registry is second_analyzer.registry is resources.registry
        assert online_analyzer.registry is resources.online_pubmed_registry
        assert online_analyzer.registry.registered_names == (SEARCH_PUBMED_RAG_TOOL_NAME,)
        assert online_analyzer.max_model_turns == 2
        assert online_analyzer.model.budget_gate is resources.deepseek_budget_gate
        assert online_analyzer.model.client.workflow is AgentModelWorkflow.ONLINE_PUBMED

        arguments = json.dumps(
            {
                "query": "structured exercise insulin resistance type 2 diabetes",
                "limit": 2,
            }
        )
        first_result, second_result = await asyncio.gather(
            resources.registry.execute(SEARCH_LOCAL_EVIDENCE_TOOL_NAME, arguments),
            resources.registry.execute(SEARCH_LOCAL_EVIDENCE_TOOL_NAME, arguments),
        )
        assert first_result == second_result
        assert first_result["hits"][0]["chunk"]["source_id"] == "PMID-30553010"
        assert build_paths == [COMMITTED_CORPUS_PATH]
        assert public_requests == []

    assert pubmed_http_client.is_closed is True
    assert trials_http_client.is_closed is True


async def test_runtime_registry_reuses_both_shared_public_http_clients(tmp_path: Path) -> None:
    pubmed_requests: list[httpx.Request] = []
    trials_requests: list[httpx.Request] = []

    def pubmed_handler(request: httpx.Request) -> httpx.Response:
        pubmed_requests.append(request)
        if request.url.path.endswith("/esearch.fcgi"):
            return httpx.Response(
                200,
                json={"esearchresult": {"count": "1", "idlist": ["12345678"]}},
            )
        return httpx.Response(
            200,
            text=(
                "<PubmedArticleSet><PubmedArticle><MedlineCitation>"
                "<PMID>12345678</PMID><Article>"
                "<ArticleTitle>Shared public record</ArticleTitle>"
                "</Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"
            ),
        )

    def trials_handler(request: httpx.Request) -> httpx.Response:
        trials_requests.append(request)
        return httpx.Response(200, json={"studies": [], "totalCount": 0})

    pubmed_http_client = httpx.AsyncClient(transport=httpx.MockTransport(pubmed_handler))
    trials_http_client = httpx.AsyncClient(transport=httpx.MockTransport(trials_handler))
    pubmed_rate_limiter = CountingRateLimiter()
    async with runtime_resource_context(
        settings=_settings(tmp_path),
        pubmed_http_client=pubmed_http_client,
        clinical_trials_http_client=trials_http_client,
        pubmed_rate_limiter=pubmed_rate_limiter,
    ) as resources:
        pubmed_result, trials_result = await asyncio.gather(
            resources.registry.execute(
                SEARCH_PUBMED_TOOL_NAME,
                json.dumps({"query": "public diabetes evidence", "limit": 1}),
            ),
            resources.registry.execute(
                SEARCH_TRIALS_TOOL_NAME,
                json.dumps({"condition": "public diabetes", "status": "all", "limit": 1}),
            ),
        )
        online_rag_result = await resources.online_pubmed_registry.execute(
            SEARCH_PUBMED_RAG_TOOL_NAME,
            json.dumps({"query": "public diabetes evidence"}),
        )

        assert resources.pubmed_http_client is pubmed_http_client
        assert resources.clinical_trials_http_client is trials_http_client
        assert resources.pubmed_rate_limiter is pubmed_rate_limiter
        assert pubmed_rate_limiter.calls == 4
        assert pubmed_result["records"][0]["source_id"] == "PMID-12345678"
        assert online_rag_result["candidate_record_count"] == 1
        assert online_rag_result["candidate_chunk_count"] == 1
        assert online_rag_result["hits"][0]["chunk"]["source_id"] == "PMID-12345678"
        assert "records" not in online_rag_result
        assert trials_result["records"] == []
        assert [request.url.path.rsplit("/", 1)[-1] for request in pubmed_requests] == [
            "esearch.fcgi",
            "efetch.fcgi",
            "esearch.fcgi",
            "efetch.fcgi",
        ]
        assert [request.url.path for request in trials_requests] == ["/api/v2/studies"]

    assert pubmed_http_client.is_closed is True
    assert trials_http_client.is_closed is True


async def test_fastapi_lifespan_keeps_metadata_endpoints_keyless_offline_and_side_effect_free(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = _settings(tmp_path)
    public_requests: list[httpx.Request] = []
    pubmed_http_client = _http_client(public_requests)
    trials_http_client = _http_client(public_requests)

    def reject_api_key_access(self: Settings) -> str:
        del self
        raise AssertionError("服务元数据接口不应读取 DeepSeek API Key")

    monkeypatch.setattr(Settings, "require_api_key", reject_api_key_access)

    def context_factory():
        return runtime_resource_context(
            settings=settings,
            pubmed_http_client=pubmed_http_client,
            clinical_trials_http_client=trials_http_client,
        )

    test_app = create_app(runtime_context_factory=context_factory)
    async with test_app.router.lifespan_context(test_app):
        transport = httpx.ASGITransport(app=test_app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            health_response = await client.get("/healthz")
            version_response = await client.get("/version")
            response = await client.get("/openapi.json")

        assert health_response.status_code == 200
        assert health_response.json() == {"schema_version": "health-v1", "status": "ready"}
        assert response.status_code == 200
        installed_version = version("med-evidence-agent")
        assert version_response.status_code == 200
        assert version_response.headers["content-type"] == "application/json"
        assert version_response.json() == {"version": installed_version}
        assert response.json()["info"]["version"] == installed_version
        assert public_requests == []
        assert settings.deepseek_run_log_path.exists() is False

        first_analyzer = get_analyzer(test_app.state.runtime_resources)
        second_analyzer = get_analyzer(test_app.state.runtime_resources)
        assert first_analyzer is not second_analyzer
        assert first_analyzer.registry is second_analyzer.registry

    assert pubmed_http_client.is_closed is True
    assert trials_http_client.is_closed is True
    assert hasattr(test_app.state, "runtime_resources") is False


async def test_fastapi_lifespan_fails_safely_and_closes_clients_for_missing_corpus(
    tmp_path: Path,
) -> None:
    missing_path = tmp_path / "private-corpus-name.jsonl"
    public_requests: list[httpx.Request] = []
    pubmed_http_client = _http_client(public_requests)
    trials_http_client = _http_client(public_requests)

    def context_factory():
        return runtime_resource_context(
            settings=_settings(tmp_path, corpus_path=missing_path),
            pubmed_http_client=pubmed_http_client,
            clinical_trials_http_client=trials_http_client,
        )

    test_app = create_app(runtime_context_factory=context_factory)
    with pytest.raises(RuntimeStartupError) as caught:
        async with test_app.router.lifespan_context(test_app):
            raise AssertionError("语料失败时不应进入 serving 状态")

    assert caught.value.to_record() == {
        "status": "corpus_unavailable",
        "error_type": "RuntimeStartupError",
    }
    assert str(missing_path) not in str(caught.value)
    assert "private-corpus-name" not in json.dumps(caught.value.to_record())
    assert str(missing_path) not in "".join(traceback.format_exception(caught.value))
    assert public_requests == []
    assert pubmed_http_client.is_closed is True
    assert trials_http_client.is_closed is True
    assert hasattr(test_app.state, "runtime_resources") is False


async def test_analyze_without_completed_lifespan_returns_stable_503() -> None:
    test_app = create_app()
    transport = httpx.ASGITransport(app=test_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/analyze", json={"topic": "公开医学证据"})

    assert response.status_code == 503
    assert response.json() == {"detail": {"status": "runtime_not_ready"}}
