import json
from typing import Any

from labs.sprint_02.agent_loop import (
    AgentLoop,
    AgentRunStatus,
    ScriptedModel,
    TerminalDecision,
    TerminalStatus,
    ToolCallDecision,
    scripted_tool_call,
)
from med_evidence_agent.tool_calling import SEARCH_PUBMED_TOOL_NAME, SearchPubMedArgs
from med_evidence_agent.tool_registry import ToolDefinition, ToolRegistry


def make_tool_call(call_id: str, arguments: str) -> ToolCallDecision:
    return scripted_tool_call(
        call_id=call_id,
        tool_name=SEARCH_PUBMED_TOOL_NAME,
        arguments=arguments,
    )


def make_registry(calls: list[SearchPubMedArgs]) -> ToolRegistry:
    async def handler(arguments: SearchPubMedArgs) -> dict[str, Any]:
        calls.append(arguments)
        return {
            "records": [{"source_id": f"PMID-DEMO-{len(calls):03d}"}],
            "is_mock": True,
        }

    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name=SEARCH_PUBMED_TOOL_NAME,
            arguments_model=SearchPubMedArgs,
            handler=handler,
        )
    )
    return registry


async def test_successful_loop_returns_answer_with_tool_result_history() -> None:
    calls: list[SearchPubMedArgs] = []
    first_call = make_tool_call(
        "call-success-001",
        json.dumps({"query": "diabetes exercise", "limit": 1}),
    )
    model = ScriptedModel(
        [
            first_call,
            TerminalDecision(
                status=TerminalStatus.ANSWER,
                content="基于 PMID-DEMO-001 的模拟总结。",
                source_ids=("PMID-DEMO-001",),
            ),
        ]
    )

    result = await AgentLoop(model=model, registry=make_registry(calls)).run(
        "查找糖尿病运动干预的公开论文"
    )

    assert result.status is AgentRunStatus.ANSWER
    assert result.steps_used == 2
    assert result.tool_execution_count == 1
    assert result.source_ids == ("PMID-DEMO-001",)
    assert calls == [SearchPubMedArgs(query="diabetes exercise", limit=1)]
    assert [message["role"] for message in result.messages] == [
        "user",
        "assistant",
        "tool",
        "assistant",
    ]
    assert result.messages[1]["tool_calls"][0]["id"] == "call-success-001"
    assert result.messages[2]["tool_call_id"] == "call-success-001"
    assert json.loads(result.messages[2]["content"])["records"][0]["source_id"] == ("PMID-DEMO-001")
    assert model.call_count == 2
    assert [message["role"] for message in model.received_messages[1]] == [
        "user",
        "assistant",
        "tool",
    ]


async def test_answer_returns_details_only_for_cited_observed_sources() -> None:
    async def handler(arguments: SearchPubMedArgs) -> dict[str, Any]:
        del arguments
        return {
            "records": [
                {
                    "source_id": "PMID-12345678",
                    "source_url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
                    "source": "pubmed",
                    "title": "First retrieved public record",
                    "published_date": "2025",
                },
                {
                    "source_id": "PMID-87654321",
                    "source_url": "https://pubmed.ncbi.nlm.nih.gov/87654321/",
                    "source": "pubmed",
                    "title": "Cited public record",
                    "published_date": "2026",
                },
            ]
        }

    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name=SEARCH_PUBMED_TOOL_NAME,
            arguments_model=SearchPubMedArgs,
            handler=handler,
        )
    )
    model = ScriptedModel(
        [
            make_tool_call(
                "call-source-details-001",
                json.dumps({"query": "public evidence", "limit": 2}),
            ),
            TerminalDecision(
                status=TerminalStatus.ANSWER,
                content="只引用第二篇公开文献。",
                source_ids=("PMID-87654321",),
            ),
        ]
    )

    result = await AgentLoop(model=model, registry=registry).run("整理公开医学证据")

    assert result.source_ids == ("PMID-87654321",)
    assert len(result.sources) == 1
    assert result.sources[0].source_id == "PMID-87654321"
    assert result.sources[0].title == "Cited public record"
    assert str(result.sources[0].source_url) == ("https://pubmed.ncbi.nlm.nih.gov/87654321/")


async def test_semantically_repeated_tool_call_is_not_executed_twice() -> None:
    calls: list[SearchPubMedArgs] = []
    model = ScriptedModel(
        [
            make_tool_call(
                "call-repeat-001",
                '{"query": "diabetes exercise", "limit": 1}',
            ),
            make_tool_call(
                "call-repeat-002",
                '{"limit": 1, "query": "diabetes exercise"}',
            ),
        ]
    )

    result = await AgentLoop(model=model, registry=make_registry(calls)).run(
        "查找糖尿病运动干预的公开论文"
    )

    assert result.status is AgentRunStatus.REPEATED_TOOL_CALL
    assert result.steps_used == 2
    assert result.tool_execution_count == 1
    assert calls == [SearchPubMedArgs(query="diabetes exercise", limit=1)]
    assert [message["role"] for message in result.messages] == [
        "user",
        "assistant",
        "tool",
        "assistant",
    ]
    assert sum(message["role"] == "tool" for message in result.messages) == 1
    assert model.call_count == 2


async def test_third_model_tool_call_is_not_executed() -> None:
    calls: list[SearchPubMedArgs] = []
    model = ScriptedModel(
        [
            make_tool_call(
                f"call-max-{index}",
                json.dumps({"query": f"public evidence topic {index}", "limit": 1}),
            )
            for index in range(1, 4)
        ]
    )

    result = await AgentLoop(model=model, registry=make_registry(calls)).run("查找公开医学资料")

    assert result.status is AgentRunStatus.MAX_STEPS_EXCEEDED
    assert result.steps_used == 3
    assert result.tool_execution_count == 2
    assert len(calls) == 2
    assert model.call_count == 3
    assert [message["role"] for message in result.messages] == [
        "user",
        "assistant",
        "tool",
        "assistant",
        "tool",
        "assistant",
    ]
