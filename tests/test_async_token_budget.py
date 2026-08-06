import asyncio
import json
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
from med_evidence_agent.agent_service import RecordedDecisionModel
from med_evidence_agent.analyzer import AsyncDailyTokenBudgetGate
from med_evidence_agent.errors import (
    DailyTokenBudgetExceeded,
    DeepSeekClientError,
    DeepSeekNetworkError,
    DeepSeekResponseError,
)
from med_evidence_agent.models import TokenUsage
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.settings import Settings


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


def _recorded_model(
    recorder: RunRecorder,
    gate: AsyncDailyTokenBudgetGate,
    client: ControlledAgentClient,
) -> RecordedDecisionModel:
    return RecordedDecisionModel(
        client=client,  # type: ignore[arg-type]
        recorder=recorder,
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
