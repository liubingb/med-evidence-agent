import json
import traceback
from collections.abc import Sequence
from typing import Any

import httpx
import pytest

from med_evidence_agent.agent_loop import (
    AgentDecision,
    Message,
    TerminalDecision,
    TerminalStatus,
    ToolCallDecision,
)
from med_evidence_agent.agent_model import AgentModelCall
from med_evidence_agent.agent_service import AgentAnalyzer, RecordedDecisionModel
from med_evidence_agent.analyzer import AsyncDailyTokenBudgetGate
from med_evidence_agent.api import app, get_analyzer
from med_evidence_agent.errors import AgentRunPersistenceError, DeepSeekClientError
from med_evidence_agent.models import TokenUsage
from med_evidence_agent.tool_calling import SEARCH_PUBMED_TOOL_NAME, SearchPubMedArgs, ToolCall
from med_evidence_agent.tool_registry import ToolDefinition, ToolRegistry


class ScriptedClient:
    def __init__(self, decisions: Sequence[AgentDecision]) -> None:
        self.decisions = list(decisions)
        self.call_count = 0

    async def create_decision(self, messages: Sequence[Message]) -> AgentModelCall:
        del messages
        if not self.decisions:
            raise AssertionError("Fake model 缺少固定决策")
        self.call_count += 1
        return AgentModelCall(
            decision=self.decisions.pop(0),
            request_id=f"req-run-summary-{self.call_count}",
            model="fake-run-summary-model",
            latency_ms=1,
            usage=TokenUsage(
                prompt_tokens=5,
                completion_tokens=2,
                total_tokens=7,
            ),
        )


class ControlledRunRecorder:
    """分别控制已确认 usage 与最终 AgentRun 摘要的写入结果。"""

    def __init__(self, *, failed_run_writes: int = 0) -> None:
        self.failed_run_writes = failed_run_writes
        self.read_attempts = 0
        self.model_records: list[dict[str, Any]] = []
        self.run_write_attempts: list[dict[str, Any]] = []
        self.run_records: list[dict[str, Any]] = []

    def total_tokens_for_date(self) -> int:
        self.read_attempts += 1
        return sum(record["usage"]["total_tokens"] for record in self.model_records)

    def record_agent_model_success(self, **record: Any) -> dict[str, Any]:
        self.model_records.append(record)
        return record

    def record_agent_model_error(self, error: DeepSeekClientError) -> dict[str, Any]:
        raise AssertionError(f"本场景不应记录模型错误：{type(error).__name__}")

    def record_agent_run(self, **record: Any) -> dict[str, Any]:
        self.run_write_attempts.append(record)
        if self.failed_run_writes:
            self.failed_run_writes -= 1
            raise OSError("private-run-ledger-path")
        self.run_records.append(record)
        return record


def _terminal(status: TerminalStatus, content: str, *source_ids: str) -> TerminalDecision:
    return TerminalDecision(status=status, content=content, source_ids=source_ids)


def _tool_call() -> ToolCallDecision:
    return ToolCallDecision(
        ToolCall.model_validate(
            {
                "id": "call-run-summary-1",
                "type": "function",
                "function": {
                    "name": SEARCH_PUBMED_TOOL_NAME,
                    "arguments": json.dumps({"query": "private-prompt-marker", "limit": 1}),
                },
            }
        )
    )


def _registry(*, executions: list[str] | None = None) -> ToolRegistry:
    registry = ToolRegistry()

    async def search_pubmed(arguments: SearchPubMedArgs) -> dict[str, Any]:
        if executions is not None:
            executions.append(arguments.query)
        return {
            "records": [
                {
                    "source_id": "PMID-12345678",
                    "title": "private-observation-marker",
                }
            ]
        }

    registry.register(
        ToolDefinition(
            name=SEARCH_PUBMED_TOOL_NAME,
            arguments_model=SearchPubMedArgs,
            handler=search_pubmed,
        )
    )
    return registry


def _analyzer(
    *,
    recorder: ControlledRunRecorder,
    gate: AsyncDailyTokenBudgetGate,
    decisions: Sequence[AgentDecision],
    registry: ToolRegistry | None = None,
) -> tuple[AgentAnalyzer, ScriptedClient]:
    client = ScriptedClient(decisions)
    model = RecordedDecisionModel(
        client=client,  # type: ignore[arg-type]
        recorder=recorder,  # type: ignore[arg-type]
        budget_gate=gate,
    )
    return (
        AgentAnalyzer(
            model=model,
            registry=registry or ToolRegistry(),
            recorder=recorder,  # type: ignore[arg-type]
        ),
        client,
    )


async def test_direct_terminal_summary_failure_preserves_confirmed_usage() -> None:
    recorder = ControlledRunRecorder(failed_run_writes=1)
    gate = AsyncDailyTokenBudgetGate(recorder=recorder, token_budget=100)  # type: ignore[arg-type]
    analyzer, client = _analyzer(
        recorder=recorder,
        gate=gate,
        decisions=[_terminal(TerminalStatus.CLARIFY, "private-answer-marker")],
    )

    with pytest.raises(AgentRunPersistenceError) as caught:
        await analyzer.analyze("private-topic-marker")

    assert client.call_count == 1
    assert len(recorder.model_records) == 1
    assert recorder.model_records[0]["usage"]["total_tokens"] == 7
    assert len(recorder.run_write_attempts) == 1
    assert recorder.run_records == []
    assert caught.value.to_record() == {
        "status": "agent_run_persistence_failed",
        "error_type": "AgentRunPersistenceError",
    }
    serialized = json.dumps(
        {
            "error": caught.value.to_record(),
            "model_records": recorder.model_records,
            "run_attempts": recorder.run_write_attempts,
        }
    )
    assert "private-topic-marker" not in serialized
    assert "private-answer-marker" not in serialized
    assert "private-run-ledger-path" not in serialized
    assert "private-run-ledger-path" not in "".join(traceback.format_exception(caught.value))


async def test_tool_terminal_summary_failure_keeps_usage_and_safe_step_metadata() -> None:
    recorder = ControlledRunRecorder(failed_run_writes=1)
    gate = AsyncDailyTokenBudgetGate(recorder=recorder, token_budget=100)  # type: ignore[arg-type]
    executions: list[str] = []
    analyzer, client = _analyzer(
        recorder=recorder,
        gate=gate,
        decisions=[
            _tool_call(),
            _terminal(
                TerminalStatus.ANSWER,
                "private-answer-marker",
                "PMID-12345678",
            ),
        ],
        registry=_registry(executions=executions),
    )

    with pytest.raises(AgentRunPersistenceError):
        await analyzer.analyze("private-topic-marker")

    assert client.call_count == 2
    assert len(recorder.model_records) == 2
    assert sum(record["usage"]["total_tokens"] for record in recorder.model_records) == 14
    assert executions == ["private-prompt-marker"]
    assert recorder.run_write_attempts == [
        {
            "status": "answer",
            "steps_used": 2,
            "tool_execution_count": 1,
            "source_count": 1,
            "step_logs": [
                {
                    "model_turn": 1,
                    "decision_type": "tool_call",
                    "status": "success",
                    "tool_name": "search_pubmed",
                    "tool_call_id": "call-run-summary-1",
                },
                {
                    "model_turn": 2,
                    "decision_type": "terminal",
                    "status": "answer",
                },
            ],
        }
    ]
    serialized = json.dumps(recorder.run_write_attempts)
    assert "private-topic-marker" not in serialized
    assert "private-answer-marker" not in serialized
    assert "private-prompt-marker" not in serialized
    assert "private-observation-marker" not in serialized


async def test_summary_failure_does_not_close_shared_budget_gate() -> None:
    recorder = ControlledRunRecorder(failed_run_writes=1)
    gate = AsyncDailyTokenBudgetGate(recorder=recorder, token_budget=100)  # type: ignore[arg-type]
    first, first_client = _analyzer(
        recorder=recorder,
        gate=gate,
        decisions=[_terminal(TerminalStatus.CLARIFY, "first terminal")],
    )
    second, second_client = _analyzer(
        recorder=recorder,
        gate=gate,
        decisions=[_terminal(TerminalStatus.CLARIFY, "second terminal")],
    )

    with pytest.raises(AgentRunPersistenceError):
        await first.analyze("first public topic")
    result = await second.analyze("second public topic")

    assert result.status.value == "clarify"
    assert first_client.call_count == 1
    assert second_client.call_count == 1
    assert recorder.read_attempts == 2
    assert len(recorder.model_records) == 2
    assert len(recorder.run_write_attempts) == 2
    assert len(recorder.run_records) == 1
    assert recorder.run_records[0]["status"] == "clarify"


async def test_api_maps_fake_summary_failure_to_sanitized_503() -> None:
    recorder = ControlledRunRecorder(failed_run_writes=1)
    gate = AsyncDailyTokenBudgetGate(recorder=recorder, token_budget=100)  # type: ignore[arg-type]
    analyzer, client = _analyzer(
        recorder=recorder,
        gate=gate,
        decisions=[_terminal(TerminalStatus.CLARIFY, "private-answer-marker")],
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
            "status": "agent_run_persistence_failed",
            "error_type": "AgentRunPersistenceError",
        }
    }
    assert client.call_count == 1
    assert len(recorder.model_records) == 1
    assert len(recorder.run_write_attempts) == 1
    assert "private-topic-marker" not in response.text
    assert "private-answer-marker" not in response.text
    assert "private-run-ledger-path" not in response.text
