import asyncio
import json
from typing import Any

from labs.sprint_02.agent_loop import (
    AgentLoop,
    AgentRunStatus,
    ScriptedModel,
    TerminalDecision,
    TerminalStatus,
    scripted_tool_call,
)
from med_evidence_agent.tool_calling import SEARCH_PUBMED_TOOL_NAME, SearchPubMedArgs
from med_evidence_agent.tool_registry import ToolDefinition, ToolRegistry


def make_registry(
    calls: list[SearchPubMedArgs],
    *,
    handler_timeout: float = 1.0,
    handler_delay: float = 0.0,
    cancellation: list[bool] | None = None,
) -> ToolRegistry:
    async def handler(arguments: SearchPubMedArgs) -> dict[str, Any]:
        calls.append(arguments)
        try:
            if handler_delay:
                await asyncio.sleep(handler_delay)
        except asyncio.CancelledError:
            if cancellation is not None:
                cancellation.append(True)
            raise
        return {"records": [{"source_id": "PMID-DEMO-001"}], "is_mock": True}

    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name=SEARCH_PUBMED_TOOL_NAME,
            arguments_model=SearchPubMedArgs,
            handler=handler,
            timeout_seconds=handler_timeout,
        )
    )
    return registry


def tool_observation(result_messages: tuple[dict[str, Any], ...]) -> dict[str, Any]:
    tool_messages = [message for message in result_messages if message["role"] == "tool"]
    assert len(tool_messages) == 1
    return json.loads(tool_messages[0]["content"])


async def test_invalid_arguments_become_safe_observation_before_handler() -> None:
    calls: list[SearchPubMedArgs] = []
    model = ScriptedModel(
        [
            scripted_tool_call(
                call_id="call-invalid-001",
                tool_name=SEARCH_PUBMED_TOOL_NAME,
                arguments='{"query": "diabetes exercise", "limit": 0}',
            ),
            TerminalDecision(
                status=TerminalStatus.CLARIFY,
                content="请重新确认需要返回的公开资料数量。",
            ),
        ]
    )

    result = await AgentLoop(model=model, registry=make_registry(calls)).run("公开医学主题")

    assert result.status is AgentRunStatus.CLARIFY
    assert result.steps_used == 2
    assert result.tool_execution_count == 0
    assert calls == []
    assert tool_observation(result.messages) == {
        "status": "invalid_tool_arguments",
        "error_type": "InvalidToolArgumentsError",
        "tool_name": SEARCH_PUBMED_TOOL_NAME,
        "error_count": 1,
    }
    assert result.messages[2]["tool_call_id"] == "call-invalid-001"
    assert [step.status for step in result.step_logs] == ["invalid_tool_arguments", "clarify"]


async def test_unknown_tool_becomes_safe_observation_without_handler() -> None:
    calls: list[SearchPubMedArgs] = []
    model = ScriptedModel(
        [
            scripted_tool_call(
                call_id="call-unknown-001",
                tool_name="delete_database",
                arguments="{}",
            ),
            TerminalDecision(
                status=TerminalStatus.REFUSE,
                content="请求的工具不在允许列表中。",
            ),
        ]
    )

    result = await AgentLoop(model=model, registry=make_registry(calls)).run("公开医学主题")

    assert result.status is AgentRunStatus.REFUSE
    assert result.steps_used == 2
    assert result.tool_execution_count == 0
    assert calls == []
    assert tool_observation(result.messages) == {
        "status": "unknown_tool",
        "error_type": "UnknownToolError",
        "tool_name": "delete_database",
    }
    assert result.messages[2]["tool_call_id"] == "call-unknown-001"
    assert [step.status for step in result.step_logs] == ["unknown_tool", "refuse"]


async def test_timeout_becomes_safe_observation_and_cancels_handler() -> None:
    calls: list[SearchPubMedArgs] = []
    cancellation: list[bool] = []
    model = ScriptedModel(
        [
            scripted_tool_call(
                call_id="call-timeout-001",
                tool_name=SEARCH_PUBMED_TOOL_NAME,
                arguments='{"query": "diabetes exercise", "limit": 1}',
            ),
            TerminalDecision(
                status=TerminalStatus.REFUSE,
                content="模拟工具超时，当前证据不足。",
            ),
        ]
    )
    registry = make_registry(
        calls,
        handler_timeout=0.001,
        handler_delay=0.05,
        cancellation=cancellation,
    )

    result = await AgentLoop(model=model, registry=registry).run("公开医学主题")

    assert result.status is AgentRunStatus.REFUSE
    assert result.steps_used == 2
    assert result.tool_execution_count == 1
    assert calls == [SearchPubMedArgs(query="diabetes exercise", limit=1)]
    assert cancellation == [True]
    assert tool_observation(result.messages) == {
        "status": "tool_timeout",
        "error_type": "ToolTimeoutError",
        "tool_name": SEARCH_PUBMED_TOOL_NAME,
        "timeout_seconds": 0.001,
    }
    assert result.messages[2]["tool_call_id"] == "call-timeout-001"
    assert [step.status for step in result.step_logs] == ["tool_timeout", "refuse"]

    safe_logs = json.dumps(
        [step.to_record() for step in result.step_logs],
        ensure_ascii=False,
    )
    assert "diabetes exercise" not in safe_logs
    assert "limit" not in safe_logs
    assert "records" not in safe_logs
