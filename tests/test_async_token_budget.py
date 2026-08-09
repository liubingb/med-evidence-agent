import asyncio
import json
import traceback
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from med_evidence_agent.agent_loop import (
    Message,
    TerminalDecision,
    TerminalStatus,
)
from med_evidence_agent.agent_model import AgentModelCall, DeepSeekAgentModel
from med_evidence_agent.agent_service import AgentAnalyzer, RecordedDecisionModel
from med_evidence_agent.analyzer import AsyncDailyTokenBudgetGate
from med_evidence_agent.api import app, get_analyzer
from med_evidence_agent.errors import (
    AgentDecisionErrorPersistenceError,
    BudgetRejectionPersistenceError,
    DailyTokenBudgetExceeded,
    DeepSeekClientError,
    DeepSeekHTTPError,
    DeepSeekNetworkError,
    DeepSeekResponseError,
    DeepSeekTimeoutError,
    TokenBudgetLedgerError,
    TokenUsagePersistenceError,
)
from med_evidence_agent.models import TokenUsage
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.settings import Settings
from med_evidence_agent.tool_registry import ToolRegistry


def _terminal_call(request_id: str, total_tokens: int) -> AgentModelCall:
    return AgentModelCall(
        decision=TerminalDecision(
            status=TerminalStatus.CLARIFY,
            content="固定离线澄清结果。",
        ),
        request_id=request_id,
        model="fake-budget-model",
        latency_ms=1,
        usage=TokenUsage(
            prompt_tokens=max(total_tokens - 1, 0),
            completion_tokens=min(total_tokens, 1),
            total_tokens=total_tokens,
        ),
    )


class ControlledAgentClient:
    def __init__(
        self,
        *,
        result: AgentModelCall | None = None,
        error: DeepSeekClientError | None = None,
        release: asyncio.Event | None = None,
    ) -> None:
        self.result = result
        self.error = error
        self.release = release
        self.started = asyncio.Event()
        self.call_count = 0

    async def create_decision(self, messages: Sequence[Message]) -> AgentModelCall:
        del messages
        self.call_count += 1
        self.started.set()
        if self.release is not None:
            await self.release.wait()
        if self.error is not None:
            raise self.error
        if self.result is None:
            raise AssertionError("Fake model 缺少固定结果")
        return self.result


class ControlledRecorder:
    """只模拟预算门禁需要的账本接口，并可控触发本地追加失败。"""

    def __init__(
        self,
        *,
        read_error: OSError | ValueError | None = None,
        tokens_used: int = 0,
        fail_success_write: bool = False,
        fail_confirmed_error_write: bool = False,
        fail_unconfirmed_error_write: bool = False,
    ) -> None:
        self.read_error = read_error
        self.tokens_used = tokens_used
        self.fail_success_write = fail_success_write
        self.fail_confirmed_error_write = fail_confirmed_error_write
        self.fail_unconfirmed_error_write = fail_unconfirmed_error_write
        self.read_attempts = 0
        self.success_write_attempts = 0
        self.error_write_attempts = 0
        self.records: list[dict[str, object]] = []

    def total_tokens_for_date(self) -> int:
        self.read_attempts += 1
        if self.read_error is not None:
            raise self.read_error
        return self.tokens_used

    def record_agent_model_success(self, **record: object) -> dict[str, object]:
        self.success_write_attempts += 1
        if self.fail_success_write:
            raise OSError("private-success-ledger-path")
        self.records.append(record)
        return record

    def record_agent_model_error(self, error: DeepSeekClientError) -> dict[str, object]:
        self.error_write_attempts += 1
        has_confirmed_usage = isinstance(error, DeepSeekResponseError) and error.usage is not None
        if self.fail_confirmed_error_write and has_confirmed_usage:
            raise OSError("private-error-ledger-path")
        if self.fail_unconfirmed_error_write and not has_confirmed_usage:
            raise OSError("private-unconfirmed-error-ledger-path")
        record = error.to_record()
        record.pop("error_message", None)
        self.records.append(record)
        return record


def _recorded_model(
    recorder: RunRecorder | ControlledRecorder,
    gate: AsyncDailyTokenBudgetGate,
    client: ControlledAgentClient,
) -> RecordedDecisionModel:
    return RecordedDecisionModel(
        client=client,  # type: ignore[arg-type]
        recorder=recorder,  # type: ignore[arg-type]
        budget_gate=gate,
    )


def _write_success(path: Path, total_tokens: int) -> None:
    path.write_text(
        json.dumps(
            {
                "started_at": datetime.now(UTC).isoformat(),
                "status": "success",
                "usage": {"total_tokens": total_tokens},
            }
        )
        + "\n",
        encoding="utf-8",
    )


async def test_shared_gate_reconciles_usage_before_next_concurrent_call(
    tmp_path: Path,
) -> None:
    path = tmp_path / "runs.jsonl"
    _write_success(path, total_tokens=6)
    recorder = RunRecorder(path)
    gate = AsyncDailyTokenBudgetGate(recorder=recorder, token_budget=10)
    release_first = asyncio.Event()
    first_client = ControlledAgentClient(
        result=_terminal_call("req-first", total_tokens=5),
        release=release_first,
    )
    second_client = ControlledAgentClient(
        result=_terminal_call("req-second-must-not-run", total_tokens=1)
    )
    first = _recorded_model(recorder, gate, first_client)
    second = _recorded_model(recorder, gate, second_client)

    first_task = asyncio.create_task(first.decide([{"role": "user", "content": "first"}]))
    await first_client.started.wait()
    second_task = asyncio.create_task(
        second.decide([{"role": "user", "content": "private-waiting-topic"}])
    )
    await asyncio.sleep(0)

    assert second_client.call_count == 0
    release_first.set()
    await first_task
    with pytest.raises(DailyTokenBudgetExceeded) as caught:
        await second_task

    assert caught.value.tokens_used == 11
    assert first_client.call_count == 1
    assert second_client.call_count == 0
    assert recorder.total_tokens_for_date() == 11
    serialized = path.read_text(encoding="utf-8")
    assert "private-waiting-topic" not in serialized
    assert json.loads(serialized.splitlines()[-1])["status"] == "budget_exceeded"


async def test_cancelling_gate_waiter_does_not_call_model_or_consume_budget(
    tmp_path: Path,
) -> None:
    recorder = RunRecorder(tmp_path / "runs.jsonl")
    gate = AsyncDailyTokenBudgetGate(recorder=recorder, token_budget=100)
    release_first = asyncio.Event()
    first_client = ControlledAgentClient(
        result=_terminal_call("req-first", total_tokens=3),
        release=release_first,
    )
    cancelled_client = ControlledAgentClient(
        result=_terminal_call("req-cancelled", total_tokens=50)
    )
    final_client = ControlledAgentClient(result=_terminal_call("req-final", total_tokens=4))

    first_task = asyncio.create_task(
        _recorded_model(recorder, gate, first_client).decide([{"role": "user", "content": "first"}])
    )
    await first_client.started.wait()
    cancelled_task = asyncio.create_task(
        _recorded_model(recorder, gate, cancelled_client).decide(
            [{"role": "user", "content": "cancelled"}]
        )
    )
    await asyncio.sleep(0)
    cancelled_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await cancelled_task

    assert cancelled_client.call_count == 0
    release_first.set()
    await first_task
    await _recorded_model(recorder, gate, final_client).decide(
        [{"role": "user", "content": "final"}]
    )

    assert final_client.call_count == 1
    assert recorder.total_tokens_for_date() == 7
    assert len(recorder.path.read_text(encoding="utf-8").splitlines()) == 2


async def test_failed_model_call_releases_gate_without_consuming_tokens(
    tmp_path: Path,
) -> None:
    recorder = RunRecorder(tmp_path / "runs.jsonl")
    gate = AsyncDailyTokenBudgetGate(recorder=recorder, token_budget=10)
    release_failure = asyncio.Event()
    failing_client = ControlledAgentClient(
        error=DeepSeekNetworkError("private-provider-message"),
        release=release_failure,
    )
    succeeding_client = ControlledAgentClient(
        result=_terminal_call("req-after-failure", total_tokens=4)
    )
    failing_model = _recorded_model(recorder, gate, failing_client)
    succeeding_model = _recorded_model(recorder, gate, succeeding_client)

    failing_task = asyncio.create_task(failing_model.decide([{"role": "user", "content": "first"}]))
    await failing_client.started.wait()
    succeeding_task = asyncio.create_task(
        succeeding_model.decide([{"role": "user", "content": "second"}])
    )
    await asyncio.sleep(0)
    assert succeeding_client.call_count == 0

    release_failure.set()
    with pytest.raises(DeepSeekNetworkError):
        await failing_task
    await succeeding_task

    records = [json.loads(line) for line in recorder.path.read_text(encoding="utf-8").splitlines()]
    assert failing_client.call_count == 1
    assert succeeding_client.call_count == 1
    assert recorder.total_tokens_for_date() == 4
    assert {record["status"] for record in records} == {"network_error", "success"}
    assert "private-provider-message" not in json.dumps(records)


async def test_confirmed_error_usage_is_visible_to_next_concurrent_call(
    tmp_path: Path,
) -> None:
    path = tmp_path / "runs.jsonl"
    _write_success(path, total_tokens=6)
    recorder = RunRecorder(path)
    gate = AsyncDailyTokenBudgetGate(recorder=recorder, token_budget=10)
    first_started = asyncio.Event()
    release_first = asyncio.Event()
    second_request_count = 0

    async def first_handler(request: httpx.Request) -> httpx.Response:
        first_started.set()
        await release_first.wait()
        return httpx.Response(
            200,
            headers={"x-request-id": "req-invalid-with-usage"},
            json={
                "model": "deepseek-v4-flash",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": "private-invalid-terminal"},
                    }
                ],
                "usage": {"prompt_tokens": 4, "completion_tokens": 1, "total_tokens": 5},
            },
            request=request,
        )

    def second_handler(request: httpx.Request) -> httpx.Response:
        nonlocal second_request_count
        second_request_count += 1
        return httpx.Response(500, request=request)

    settings = Settings(
        _env_file=None,
        deepseek_api_key="test-key",
        deepseek_tool_base_url="https://example.test/beta",
        deepseek_thinking_enabled=False,
    )
    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(first_handler)) as first_http,
        httpx.AsyncClient(transport=httpx.MockTransport(second_handler)) as second_http,
    ):
        first = RecordedDecisionModel(
            client=DeepSeekAgentModel(settings, http_client=first_http),
            recorder=recorder,
            budget_gate=gate,
        )
        second = RecordedDecisionModel(
            client=DeepSeekAgentModel(settings, http_client=second_http),
            recorder=recorder,
            budget_gate=gate,
        )
        first_task = asyncio.create_task(
            first.decide([{"role": "user", "content": "private-first-topic"}])
        )
        await first_started.wait()
        second_task = asyncio.create_task(
            second.decide([{"role": "user", "content": "private-second-topic"}])
        )
        await asyncio.sleep(0)

        assert second_request_count == 0
        release_first.set()
        with pytest.raises(DeepSeekResponseError):
            await first_task
        with pytest.raises(DailyTokenBudgetExceeded) as caught:
            await second_task

    assert caught.value.tokens_used == 11
    assert second_request_count == 0
    assert recorder.total_tokens_for_date() == 11
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [record["status"] for record in records] == [
        "success",
        "response_error",
        "budget_exceeded",
    ]
    serialized = json.dumps(records)
    assert "private-" not in serialized
    assert records[1]["usage"]["total_tokens"] == 5


async def test_success_record_failure_closes_shared_gate_before_waiter_calls_model() -> None:
    recorder = ControlledRecorder(fail_success_write=True)
    gate = AsyncDailyTokenBudgetGate(  # type: ignore[arg-type]
        recorder=recorder,
        token_budget=100,
    )
    release_first = asyncio.Event()
    first_client = ControlledAgentClient(
        result=_terminal_call("req-persistence-failure", total_tokens=7),
        release=release_first,
    )
    waiting_client = ControlledAgentClient(
        result=_terminal_call("req-waiter-must-not-run", total_tokens=1)
    )
    first = _recorded_model(recorder, gate, first_client)
    waiting = _recorded_model(recorder, gate, waiting_client)

    first_task = asyncio.create_task(first.decide([{"role": "user", "content": "first"}]))
    await first_client.started.wait()
    waiting_task = asyncio.create_task(
        waiting.decide([{"role": "user", "content": "private-waiting-prompt"}])
    )
    await asyncio.sleep(0)

    assert waiting_client.call_count == 0
    release_first.set()
    with pytest.raises(TokenUsagePersistenceError) as first_error:
        await first_task
    with pytest.raises(TokenUsagePersistenceError) as waiting_error:
        await waiting_task

    assert first_error.value.status == waiting_error.value.status
    assert first_error.value.status == "token_usage_persistence_failed"
    assert "private" not in str(first_error.value)
    assert first_client.call_count == 1
    assert waiting_client.call_count == 0
    assert recorder.success_write_attempts == 1
    assert recorder.error_write_attempts == 0
    assert recorder.records == []


async def test_confirmed_contract_error_record_failure_closes_gate() -> None:
    recorder = ControlledRecorder(fail_confirmed_error_write=True)
    gate = AsyncDailyTokenBudgetGate(  # type: ignore[arg-type]
        recorder=recorder,
        token_budget=100,
    )
    confirmed_error = DeepSeekResponseError(
        "private-invalid-model-body",
        response_error_code="invalid_terminal_payload",
        usage=TokenUsage(prompt_tokens=4, completion_tokens=2, total_tokens=6),
    )
    failing_client = ControlledAgentClient(error=confirmed_error)
    blocked_client = ControlledAgentClient(
        result=_terminal_call("req-after-contract-error-must-not-run", total_tokens=1)
    )

    with pytest.raises(TokenUsagePersistenceError) as caught:
        await _recorded_model(recorder, gate, failing_client).decide(
            [{"role": "user", "content": "private-contract-error-prompt"}]
        )
    with pytest.raises(TokenUsagePersistenceError):
        await _recorded_model(recorder, gate, blocked_client).decide(
            [{"role": "user", "content": "private-blocked-prompt"}]
        )

    assert caught.value.to_record()["status"] == "token_usage_persistence_failed"
    assert "private" not in str(caught.value)
    assert failing_client.call_count == 1
    assert blocked_client.call_count == 0
    assert recorder.error_write_attempts == 1
    assert recorder.success_write_attempts == 0
    assert recorder.records == []


@pytest.mark.parametrize(
    "model_error",
    [
        DeepSeekHTTPError(
            "private-http-message",
            status_code=500,
            request_id="private-http-request-id",
        ),
        DeepSeekNetworkError("private-network-message"),
        DeepSeekTimeoutError(
            "private-timeout-message",
            timeout_seconds=3.0,
        ),
        DeepSeekResponseError(
            "private-response-message",
            response_error_code="invalid_response_envelope",
        ),
    ],
    ids=("http", "network", "timeout", "response-without-usage"),
)
async def test_unconfirmed_error_record_failure_keeps_gate_available(
    model_error: DeepSeekClientError,
) -> None:
    recorder = ControlledRecorder(fail_unconfirmed_error_write=True)
    gate = AsyncDailyTokenBudgetGate(  # type: ignore[arg-type]
        recorder=recorder,
        token_budget=100,
    )
    failing_client = ControlledAgentClient(error=model_error)
    healthy_client = ControlledAgentClient(
        result=_terminal_call("req-after-unconfirmed-error", total_tokens=4)
    )

    with pytest.raises(AgentDecisionErrorPersistenceError) as caught:
        await _recorded_model(recorder, gate, failing_client).decide(
            [{"role": "user", "content": "private-error-prompt"}]
        )
    decision = await _recorded_model(recorder, gate, healthy_client).decide(
        [{"role": "user", "content": "healthy-public-prompt"}]
    )

    assert caught.value.to_record() == {
        "status": "agent_decision_error_persistence_failed",
        "error_type": "AgentDecisionErrorPersistenceError",
    }
    assert "private" not in str(caught.value)
    assert isinstance(decision, TerminalDecision)
    assert failing_client.call_count == 1
    assert healthy_client.call_count == 1
    assert recorder.read_attempts == 2
    assert recorder.error_write_attempts == 1
    assert recorder.success_write_attempts == 1
    assert len(recorder.records) == 1
    assert recorder.records[0]["usage"] == {
        "prompt_tokens": 3,
        "completion_tokens": 1,
        "total_tokens": 4,
    }
    assert "private" not in json.dumps(caught.value.to_record())
    assert "private" not in "".join(traceback.format_exception(caught.value))


async def test_api_maps_fake_unconfirmed_error_record_failure_to_sanitized_503() -> None:
    recorder = ControlledRecorder(fail_unconfirmed_error_write=True)
    gate = AsyncDailyTokenBudgetGate(  # type: ignore[arg-type]
        recorder=recorder,
        token_budget=100,
    )
    client = ControlledAgentClient(error=DeepSeekNetworkError("private-provider-message"))
    analyzer = AgentAnalyzer(
        model=_recorded_model(recorder, gate, client),
        registry=ToolRegistry(),
        recorder=recorder,  # type: ignore[arg-type]
    )
    app.dependency_overrides[get_analyzer] = lambda: analyzer
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as api_client:
            response = await api_client.post(
                "/analyze",
                json={"topic": "private-topic-marker"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {
        "detail": {
            "status": "agent_decision_error_persistence_failed",
            "error_type": "AgentDecisionErrorPersistenceError",
        }
    }
    assert client.call_count == 1
    assert recorder.read_attempts == 1
    assert recorder.error_write_attempts == 1
    assert recorder.success_write_attempts == 0
    assert recorder.records == []
    assert "private" not in response.text


async def test_budget_rejection_record_failure_is_sanitized_without_closing_gate() -> None:
    recorder = ControlledRecorder(
        tokens_used=100,
        fail_unconfirmed_error_write=True,
    )
    gate = AsyncDailyTokenBudgetGate(  # type: ignore[arg-type]
        recorder=recorder,
        token_budget=100,
    )
    client = ControlledAgentClient(
        result=_terminal_call("req-budget-rejected-must-not-run", total_tokens=1)
    )
    analyzer = AgentAnalyzer(
        model=_recorded_model(recorder, gate, client),
        registry=ToolRegistry(),
        recorder=recorder,  # type: ignore[arg-type]
    )
    app.dependency_overrides[get_analyzer] = lambda: analyzer
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as api_client:
            failed_response = await api_client.post(
                "/analyze",
                json={"topic": "private-budget-rejection-topic"},
            )
            recorder.fail_unconfirmed_error_write = False
            recovered_response = await api_client.post(
                "/analyze",
                json={"topic": "public-budget-rejection-topic"},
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
    assert recorder.success_write_attempts == 0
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
    assert "private" not in "".join(traceback.format_exception(BudgetRejectionPersistenceError()))


async def test_usage_persistence_failure_state_is_isolated_between_gates() -> None:
    failing_recorder = ControlledRecorder(fail_success_write=True)
    first_gate = AsyncDailyTokenBudgetGate(  # type: ignore[arg-type]
        recorder=failing_recorder,
        token_budget=100,
    )
    with pytest.raises(TokenUsagePersistenceError):
        await _recorded_model(
            failing_recorder,
            first_gate,
            ControlledAgentClient(result=_terminal_call("req-first-lifespan", 3)),
        ).decide([{"role": "user", "content": "first lifespan"}])

    healthy_recorder = ControlledRecorder()
    second_gate = AsyncDailyTokenBudgetGate(  # type: ignore[arg-type]
        recorder=healthy_recorder,
        token_budget=100,
    )
    second_client = ControlledAgentClient(
        result=_terminal_call("req-second-lifespan", total_tokens=4)
    )
    decision = await _recorded_model(healthy_recorder, second_gate, second_client).decide(
        [{"role": "user", "content": "second lifespan"}]
    )

    assert isinstance(decision, TerminalDecision)
    assert second_client.call_count == 1
    assert healthy_recorder.success_write_attempts == 1
    assert len(healthy_recorder.records) == 1


@pytest.mark.parametrize(
    "serialized",
    [
        "{private-invalid-json\n",
        json.dumps(
            {
                "started_at": "private-invalid-timestamp",
                "status": "success",
                "usage": {"total_tokens": 5},
            }
        )
        + "\n",
        json.dumps(
            {
                "started_at": datetime.now(UTC).isoformat(),
                "status": "success",
                "usage": {"total_tokens": -1},
            }
        )
        + "\n",
    ],
    ids=("invalid-json", "invalid-timestamp", "invalid-total"),
)
async def test_damaged_budget_ledger_blocks_model_without_rewriting(
    tmp_path: Path,
    serialized: str,
) -> None:
    path = tmp_path / "private-damaged-ledger.jsonl"
    path.write_text(serialized, encoding="utf-8")
    recorder = RunRecorder(path)
    gate = AsyncDailyTokenBudgetGate(recorder=recorder, token_budget=100)
    client = ControlledAgentClient(result=_terminal_call("req-must-not-run", 1))

    with pytest.raises(TokenBudgetLedgerError) as caught:
        await _recorded_model(recorder, gate, client).decide(
            [{"role": "user", "content": "private-prompt"}]
        )

    assert caught.value.to_record() == {
        "status": "token_budget_ledger_unavailable",
        "error_type": "TokenBudgetLedgerError",
    }
    assert "private" not in str(caught.value)
    assert client.call_count == 0
    assert path.read_text(encoding="utf-8") == serialized


@pytest.mark.parametrize("error_type", [OSError, ValueError])
async def test_budget_ledger_failure_closes_gate_for_concurrent_waiters(
    error_type: type[OSError] | type[ValueError],
) -> None:
    recorder = ControlledRecorder(read_error=error_type("private-ledger-detail"))
    gate = AsyncDailyTokenBudgetGate(  # type: ignore[arg-type]
        recorder=recorder,
        token_budget=100,
    )
    first_client = ControlledAgentClient(result=_terminal_call("req-first-must-not-run", 1))
    second_client = ControlledAgentClient(result=_terminal_call("req-second-must-not-run", 1))

    results = await asyncio.gather(
        _recorded_model(recorder, gate, first_client).decide(
            [{"role": "user", "content": "private-first"}]
        ),
        _recorded_model(recorder, gate, second_client).decide(
            [{"role": "user", "content": "private-second"}]
        ),
        return_exceptions=True,
    )

    assert all(isinstance(result, TokenBudgetLedgerError) for result in results)
    assert all("private" not in str(result) for result in results)
    assert recorder.read_attempts == 1
    assert recorder.success_write_attempts == 0
    assert recorder.error_write_attempts == 0
    assert first_client.call_count == second_client.call_count == 0
