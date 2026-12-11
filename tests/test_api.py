import httpx
import pytest
from pydantic import ValidationError

from med_evidence_agent.agent_loop import AgentRunStatus
from med_evidence_agent.agent_service import AgentAnalysisResult
from med_evidence_agent.analyzer import DailyTokenBudget, EvidenceAnalyzer
from med_evidence_agent.api import (
    app,
    create_app,
    get_analyzer,
    get_online_pubmed_analyzer,
    get_structured_analyzer,
)
from med_evidence_agent.errors import (
    DailyTokenBudgetExceeded,
    DeepSeekClientError,
    DeepSeekHTTPError,
    DeepSeekNetworkError,
    DeepSeekResponseError,
    DeepSeekTimeoutError,
    StructureModelErrorPersistenceError,
    StructureTokenUsagePersistenceError,
    TokenBudgetLedgerError,
    TokenUsagePersistenceError,
)
from med_evidence_agent.models import (
    EvidenceQuery,
    EvidenceQueryResult,
    EvidenceSourceReference,
    TokenUsage,
)
from med_evidence_agent.scope_policy import OUT_OF_SCOPE_REFUSAL_CONTENT


class StubAnalyzer:
    def analyze(self, topic: str) -> EvidenceQueryResult:
        return EvidenceQueryResult(
            query=EvidenceQuery(
                research_topic=topic,
                question_type="paper_search",
                search_keywords=["public evidence"],
            ),
            request_id="req-api-test",
            model="test-model",
            latency_ms=3,
            usage=TokenUsage(total_tokens=12),
        )


class StubOnlineAnalyzer:
    async def analyze(self, topic: str) -> AgentAnalysisResult:
        return AgentAnalysisResult(
            status=AgentRunStatus.ANSWER,
            content=f"在线 PubMed 测试结果：{topic}",
            source_ids=("PMID-12345678",),
            sources=(
                EvidenceSourceReference(
                    source_id="PMID-12345678",
                    source_url="https://pubmed.ncbi.nlm.nih.gov/12345678/",
                    source="pubmed",
                    title="Public diabetes exercise evidence",
                    published_date="2026",
                ),
            ),
            steps_used=2,
            model_call_count=2,
            tool_execution_count=1,
            usage=TokenUsage(total_tokens=24),
        )


class NeverCalledOnlineAnalyzer:
    def __init__(self) -> None:
        self.called = False

    async def analyze(self, topic: str) -> AgentAnalysisResult:
        self.called = True
        raise AssertionError(f"非法输入不应进入在线 Agent：{topic}")


class BlockedAnalyzer:
    def analyze(self, topic: str) -> EvidenceQueryResult:
        raise DailyTokenBudgetExceeded(token_budget=100, tokens_used=100)


class UsagePersistenceFailedAnalyzer:
    def analyze(self, topic: str) -> EvidenceQueryResult:
        del topic
        raise TokenUsagePersistenceError()


class ModelFailedAnalyzer:
    def __init__(self, error: DeepSeekClientError) -> None:
        self.error = error

    def analyze(self, topic: str) -> EvidenceQueryResult:
        del topic
        raise self.error


class BudgetLedgerFailedAnalyzer:
    def analyze(self, topic: str) -> EvidenceQueryResult:
        del topic
        raise TokenBudgetLedgerError()


class ControlledStructureClient:
    def __init__(self) -> None:
        self.call_count = 0

    def analyze(self, topic: str) -> EvidenceQueryResult:
        self.call_count += 1
        raise AssertionError(f"预算拒绝后不应调用模型：{topic}")


class ControlledFailingStructureClient:
    def __init__(self, error: DeepSeekClientError) -> None:
        self.error = error
        self.call_count = 0

    def analyze(self, topic: str) -> EvidenceQueryResult:
        del topic
        self.call_count += 1
        raise self.error


class ControlledSuccessfulStructureClient:
    def __init__(self) -> None:
        self.call_count = 0

    def analyze(self, topic: str) -> EvidenceQueryResult:
        del topic
        self.call_count += 1
        return EvidenceQueryResult(
            query=EvidenceQuery(
                research_topic="private-model-output",
                question_type="paper_search",
                search_keywords=["private-model-keyword"],
            ),
            request_id="private-request-id",
            model="private-model-name",
            latency_ms=7,
            usage=TokenUsage(total_tokens=37),
        )


class ControlledStructureRecorder:
    def __init__(
        self,
        *,
        tokens_used: int,
        fail_error_write: bool,
        read_error: OSError | ValueError | None = None,
        fail_success_write: bool = False,
    ) -> None:
        self.tokens_used = tokens_used
        self.fail_error_write = fail_error_write
        self.read_error = read_error
        self.fail_success_write = fail_success_write
        self.read_attempts = 0
        self.error_write_attempts = 0
        self.success_write_attempts = 0
        self.records: list[dict[str, object]] = []

    def total_tokens_for_date(self) -> int:
        self.read_attempts += 1
        if self.read_error is not None:
            raise self.read_error
        return self.tokens_used

    def record_error(self, error: DeepSeekClientError) -> dict[str, object]:
        self.error_write_attempts += 1
        if self.fail_error_write:
            raise OSError("private-structure-ledger-path")
        record = error.to_record()
        record.pop("error_message", None)
        self.records.append(record)
        return record

    def record_success(self, result: EvidenceQueryResult) -> dict[str, object]:
        self.success_write_attempts += 1
        if self.fail_success_write:
            raise OSError("private-structure-success-ledger-path")
        record = {
            "status": "success",
            "request_id": result.request_id,
            "usage": result.usage.model_dump(exclude_none=True),
        }
        self.records.append(record)
        return record


def _source_reference(source_id: str) -> EvidenceSourceReference:
    pmid = source_id.removeprefix("PMID-")
    return EvidenceSourceReference(
        source_id=source_id,
        source_url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
        source="pubmed",
        title=f"Public evidence {pmid}",
        published_date="2026",
    )


@pytest.mark.parametrize(
    ("source_ids", "sources"),
    [
        (("PMID-12345678",), (_source_reference("PMID-87654321"),)),
        (
            ("PMID-12345678",),
            (
                _source_reference("PMID-12345678"),
                _source_reference("PMID-12345678"),
            ),
        ),
    ],
)
def test_agent_response_rejects_unpublished_or_duplicate_source_details(
    source_ids: tuple[str, ...],
    sources: tuple[EvidenceSourceReference, ...],
) -> None:
    with pytest.raises(ValidationError):
        AgentAnalysisResult(
            status=AgentRunStatus.ANSWER,
            content="Public evidence answer.",
            source_ids=source_ids,
            sources=sources,
            steps_used=2,
            model_call_count=2,
            tool_execution_count=1,
        )


@pytest.mark.asyncio
async def test_analyze_returns_structured_result() -> None:
    app.dependency_overrides[get_analyzer] = lambda: StubAnalyzer()
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            response = await client.post("/analyze", json={"topic": "公开糖尿病运动证据"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["query"]["research_topic"] == "公开糖尿病运动证据"
    assert response.json()["usage"]["total_tokens"] == 12


@pytest.mark.asyncio
async def test_analyze_online_openapi_has_pubmed_request_example() -> None:
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    request_body = paths["/analyze/online"]["post"]["requestBody"]
    assert request_body["required"] is True
    media_type = request_body["content"]["application/json"]
    example = media_type["examples"]["pubmed_systematic_review"]
    assert example["value"] == {"topic": "2 型糖尿病运动干预的系统综述公开证据"}
    assert example["description"] == "`topic` 用于填写希望检索的公开医学证据主题。"


@pytest.mark.asyncio
async def test_analyze_online_uses_dedicated_pubmed_analyzer() -> None:
    topic = "2 型糖尿病运动干预的系统综述公开证据"
    app.dependency_overrides[get_online_pubmed_analyzer] = lambda: StubOnlineAnalyzer()
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/analyze/online",
                json={"topic": topic},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["status"] == "answer"
    assert response.json()["content"] == f"在线 PubMed 测试结果：{topic}"
    assert response.json()["source_ids"] == ["PMID-12345678"]
    assert response.json()["sources"] == [
        {
            "source_id": "PMID-12345678",
            "source_url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
            "source": "pubmed",
            "title": "Public diabetes exercise evidence",
            "published_date": "2026",
        }
    ]
    assert response.json()["model_call_count"] == 2
    assert response.json()["tool_execution_count"] == 1


@pytest.mark.asyncio
async def test_analyze_online_rejects_private_input_before_model_or_tool() -> None:
    analyzer = NeverCalledOnlineAnalyzer()
    app.dependency_overrides[get_online_pubmed_analyzer] = lambda: analyzer
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/analyze/online",
                json={"topic": "患者姓名张三的真实病历"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
    assert analyzer.called is False


@pytest.mark.parametrize(
    ("path", "dependency"),
    [
        ("/analyze", get_analyzer),
        ("/analyze/online", get_online_pubmed_analyzer),
    ],
)
@pytest.mark.asyncio
async def test_analyze_refuses_obvious_out_of_scope_topic_without_model_or_tool(
    path: str,
    dependency: object,
) -> None:
    analyzer = NeverCalledOnlineAnalyzer()
    app.dependency_overrides[dependency] = lambda: analyzer
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(path, json={"topic": "今天星期几"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["status"] == "refuse"
    assert response.json()["content"] == OUT_OF_SCOPE_REFUSAL_CONTENT
    assert response.json()["steps_used"] == 0
    assert response.json()["model_call_count"] == 0
    assert response.json()["tool_execution_count"] == 0
    assert response.json()["source_ids"] == []
    assert response.json()["sources"] == []
    assert analyzer.called is False


@pytest.mark.asyncio
async def test_analyze_rejects_invalid_input_without_calling_analyzer() -> None:
    app.dependency_overrides[get_analyzer] = lambda: StubAnalyzer()
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            response = await client.post("/analyze", json={"topic": " "})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_analyze_rejects_private_or_personal_medical_input() -> None:
    app.dependency_overrides[get_analyzer] = lambda: StubAnalyzer()
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            response = await client.post("/analyze", json={"topic": "患者姓名张三的真实病历"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_analyze_maps_budget_exhaustion_to_429() -> None:
    app.dependency_overrides[get_analyzer] = lambda: BlockedAnalyzer()
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            response = await client.post("/analyze", json={"topic": "公开医学证据"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 429
    assert response.json()["detail"]["tokens_used"] == 100


@pytest.mark.asyncio
async def test_structure_budget_rejection_record_failure_is_sanitized_and_recovers() -> None:
    recorder = ControlledStructureRecorder(tokens_used=100, fail_error_write=True)
    client = ControlledStructureClient()
    analyzer = EvidenceAnalyzer(
        client=client,  # type: ignore[arg-type]
        recorder=recorder,  # type: ignore[arg-type]
        budget=DailyTokenBudget(  # type: ignore[arg-type]
            recorder=recorder,
            token_budget=100,
        ),
    )
    app.dependency_overrides[get_structured_analyzer] = lambda: analyzer
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as api_client:
            failed_response = await api_client.post(
                "/structure",
                json={"topic": "private-structure-budget-topic"},
            )
            recorder.fail_error_write = False
            recovered_response = await api_client.post(
                "/structure",
                json={"topic": "public-structure-budget-topic"},
            )
    finally:
        app.dependency_overrides.clear()

    assert failed_response.status_code == 503
    assert failed_response.json() == {
        "detail": {
            "status": "budget_rejection_persistence_failed",
            "error_type": "BudgetRejectionPersistenceError",
        }
    }
    assert "private" not in failed_response.text
    assert recovered_response.status_code == 429
    assert recovered_response.json() == {
        "detail": {
            "status": "budget_exceeded",
            "error_type": "DailyTokenBudgetExceeded",
            "request_id": None,
            "token_budget": 100,
            "tokens_used": 100,
        }
    }
    assert client.call_count == 0
    assert recorder.read_attempts == 2
    assert recorder.error_write_attempts == 2
    assert recorder.records == [
        {
            "status": "budget_exceeded",
            "error_type": "DailyTokenBudgetExceeded",
            "request_id": None,
            "latency_ms": None,
            "token_budget": 100,
            "tokens_used": 100,
        }
    ]


@pytest.mark.parametrize(
    "read_error",
    [
        OSError("private-structure-ledger-path"),
        ValueError("private-structure-ledger-line"),
    ],
    ids=["os-error", "invalid-ledger"],
)
@pytest.mark.asyncio
async def test_structure_budget_ledger_failure_is_sanitized_and_reread_after_recovery(
    read_error: OSError | ValueError,
) -> None:
    recorder = ControlledStructureRecorder(
        tokens_used=100,
        fail_error_write=False,
        read_error=read_error,
    )
    client = ControlledStructureClient()
    analyzer = EvidenceAnalyzer(
        client=client,  # type: ignore[arg-type]
        recorder=recorder,  # type: ignore[arg-type]
        budget=DailyTokenBudget(  # type: ignore[arg-type]
            recorder=recorder,
            token_budget=100,
        ),
    )
    app.dependency_overrides[get_structured_analyzer] = lambda: analyzer
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as api_client:
            failed_response = await api_client.post(
                "/structure",
                json={"topic": "private-structure-ledger-topic"},
            )
            assert client.call_count == 0
            assert recorder.read_attempts == 1
            assert recorder.error_write_attempts == 0
            assert recorder.records == []
            recorder.read_error = None
            recovered_response = await api_client.post(
                "/structure",
                json={"topic": "public-structure-budget-topic"},
            )
    finally:
        app.dependency_overrides.clear()

    assert failed_response.status_code == 503
    assert failed_response.json() == {
        "detail": {
            "status": "token_budget_ledger_unavailable",
            "error_type": "TokenBudgetLedgerError",
        }
    }
    assert "private" not in failed_response.text
    assert recovered_response.status_code == 429
    assert recovered_response.json()["detail"]["status"] == "budget_exceeded"
    assert client.call_count == 0
    assert recorder.read_attempts == 2
    assert recorder.error_write_attempts == 1
    assert len(recorder.records) == 1


@pytest.mark.asyncio
async def test_structure_success_record_failure_is_sanitized_without_retry_or_backfill() -> None:
    recorder = ControlledStructureRecorder(
        tokens_used=0,
        fail_error_write=False,
        fail_success_write=True,
    )
    client = ControlledSuccessfulStructureClient()
    analyzer = EvidenceAnalyzer(
        client=client,  # type: ignore[arg-type]
        recorder=recorder,  # type: ignore[arg-type]
        budget=DailyTokenBudget(  # type: ignore[arg-type]
            recorder=recorder,
            token_budget=100,
        ),
    )
    app.dependency_overrides[get_structured_analyzer] = lambda: analyzer
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as api_client:
            response = await api_client.post(
                "/structure",
                json={"topic": "private-structure-success-topic"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"detail": StructureTokenUsagePersistenceError().to_record()}
    assert "private" not in response.text
    assert client.call_count == 1
    assert recorder.read_attempts == 1
    assert recorder.success_write_attempts == 1
    assert recorder.error_write_attempts == 0
    assert recorder.records == []


@pytest.mark.asyncio
async def test_structure_contract_error_usage_record_failure_is_sanitized_without_retry() -> None:
    model_error = DeepSeekResponseError(
        "private-response-body",
        response_error_code="invalid_schema",
        request_id="private-request-id",
        usage=TokenUsage(total_tokens=937),
    )
    recorder = ControlledStructureRecorder(tokens_used=0, fail_error_write=True)
    client = ControlledFailingStructureClient(model_error)
    analyzer = EvidenceAnalyzer(
        client=client,  # type: ignore[arg-type]
        recorder=recorder,  # type: ignore[arg-type]
        budget=DailyTokenBudget(  # type: ignore[arg-type]
            recorder=recorder,
            token_budget=1_000,
        ),
    )
    app.dependency_overrides[get_structured_analyzer] = lambda: analyzer
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as api_client:
            response = await api_client.post(
                "/structure",
                json={"topic": "private-structure-contract-error-topic"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"detail": StructureTokenUsagePersistenceError().to_record()}
    assert "private" not in response.text
    assert "937" not in response.text
    assert client.call_count == 1
    assert recorder.read_attempts == 1
    assert recorder.error_write_attempts == 1
    assert recorder.success_write_attempts == 0
    assert recorder.records == []


@pytest.mark.parametrize(
    ("model_error", "recovered_status_code"),
    [
        (
            DeepSeekHTTPError(
                "private-provider-http-message",
                status_code=429,
                provider_error_code="rate_limit",
                request_id="req-structure-http",
            ),
            502,
        ),
        (DeepSeekNetworkError("private-network-message"), 502),
        (
            DeepSeekTimeoutError(
                "private-timeout-message",
                timeout_seconds=5.0,
            ),
            504,
        ),
        (
            DeepSeekResponseError(
                "private-response-body",
                response_error_code="invalid_schema",
                request_id="req-structure-response",
            ),
            502,
        ),
    ],
    ids=["http", "network", "timeout", "response"],
)
@pytest.mark.asyncio
async def test_structure_model_error_record_failure_is_sanitized_and_recovers(
    model_error: DeepSeekClientError,
    recovered_status_code: int,
) -> None:
    recorder = ControlledStructureRecorder(tokens_used=0, fail_error_write=True)
    client = ControlledFailingStructureClient(model_error)
    analyzer = EvidenceAnalyzer(
        client=client,  # type: ignore[arg-type]
        recorder=recorder,  # type: ignore[arg-type]
        budget=DailyTokenBudget(  # type: ignore[arg-type]
            recorder=recorder,
            token_budget=100,
        ),
    )
    app.dependency_overrides[get_structured_analyzer] = lambda: analyzer
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as api_client:
            failed_response = await api_client.post(
                "/structure",
                json={"topic": "private-structure-error-topic"},
            )
            assert client.call_count == 1
            assert recorder.read_attempts == 1
            assert recorder.error_write_attempts == 1
            assert recorder.records == []
            recorder.fail_error_write = False
            recovered_response = await api_client.post(
                "/structure",
                json={"topic": "public-structure-error-topic"},
            )
    finally:
        app.dependency_overrides.clear()

    assert failed_response.status_code == 503
    assert failed_response.json() == {"detail": StructureModelErrorPersistenceError().to_record()}
    assert "private" not in failed_response.text
    assert recovered_response.status_code == recovered_status_code
    recovered_detail = recovered_response.json()["detail"]
    assert recovered_detail["status"] == model_error.status
    assert recovered_detail["error_type"] == type(model_error).__name__
    assert "private" not in recovered_response.text
    assert client.call_count == 2
    assert recorder.read_attempts == 2
    assert recorder.error_write_attempts == 2
    expected_record = model_error.to_record()
    expected_record.pop("error_message", None)
    assert recorder.records == [expected_record]


@pytest.mark.parametrize(
    ("path", "dependency"),
    [
        ("/analyze", get_analyzer),
        ("/analyze/online", get_online_pubmed_analyzer),
    ],
)
@pytest.mark.asyncio
async def test_agent_endpoints_map_usage_persistence_failure_to_sanitized_503(
    path: str,
    dependency: object,
) -> None:
    app.dependency_overrides[dependency] = lambda: UsagePersistenceFailedAnalyzer()
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            response = await client.post(
                path,
                json={"topic": "private-marker must not be reflected"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {
        "detail": {
            "status": "token_usage_persistence_failed",
            "error_type": "TokenUsagePersistenceError",
        }
    }
    assert "private-marker" not in response.text


@pytest.mark.parametrize(
    ("model_error", "expected_status_code"),
    [
        (
            DeepSeekHTTPError(
                "private-provider-message",
                status_code=429,
                provider_error_code="rate_limit",
            ),
            502,
        ),
        (DeepSeekNetworkError("private-network-message"), 502),
        (
            DeepSeekResponseError(
                "private-response-body",
                response_error_code="invalid_schema",
            ),
            502,
        ),
        (
            DeepSeekTimeoutError(
                "private-timeout-message",
                timeout_seconds=5.0,
            ),
            504,
        ),
    ],
    ids=["http", "network", "response", "timeout"],
)
@pytest.mark.asyncio
async def test_analyze_keeps_other_model_error_mappings(
    model_error: DeepSeekClientError,
    expected_status_code: int,
) -> None:
    app.dependency_overrides[get_analyzer] = lambda: ModelFailedAnalyzer(model_error)
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/analyze",
                json={"topic": "private-marker must not be reflected"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == expected_status_code
    assert response.json()["detail"]["status"] == model_error.status
    assert response.json()["detail"]["error_type"] == type(model_error).__name__
    assert "private" not in response.text


@pytest.mark.asyncio
async def test_analyze_maps_budget_ledger_failure_to_sanitized_503() -> None:
    app.dependency_overrides[get_analyzer] = lambda: BudgetLedgerFailedAnalyzer()
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/analyze",
                json={"topic": "private-marker must not be reflected"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {
        "detail": {
            "status": "token_budget_ledger_unavailable",
            "error_type": "TokenBudgetLedgerError",
        }
    }
    assert "private-marker" not in response.text
