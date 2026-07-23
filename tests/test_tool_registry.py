import asyncio
import json
from typing import Any

import pytest

from med_evidence_agent.tool_calling import SEARCH_PUBMED_TOOL_NAME, SearchPubMedArgs
from med_evidence_agent.tool_errors import (
    InvalidToolArgumentsError,
    ToolTimeoutError,
    UnknownToolError,
)
from med_evidence_agent.tool_registry import ToolDefinition, ToolRegistry


def make_registry(calls: list[SearchPubMedArgs]) -> ToolRegistry:
    async def handler(arguments: SearchPubMedArgs) -> dict[str, Any]:
        calls.append(arguments)
        return {
            "query": arguments.query,
            "record_count": arguments.limit,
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


async def test_registry_dispatches_validated_arguments_to_registered_handler() -> None:
    calls: list[SearchPubMedArgs] = []
    registry = make_registry(calls)

    result = await registry.execute(
        SEARCH_PUBMED_TOOL_NAME,
        json.dumps({"query": "  diabetes exercise  ", "limit": 2}),
    )

    assert result == {"query": "diabetes exercise", "record_count": 2}
    assert calls == [SearchPubMedArgs(query="diabetes exercise", limit=2)]
    assert registry.registered_names == (SEARCH_PUBMED_TOOL_NAME,)


@pytest.mark.parametrize(
    "arguments",
    [
        "not-json",
        json.dumps({"query": "diabetes", "limit": 0}),
        json.dumps({"query": "diabetes", "limit": 2, "diagnosis": "forbidden"}),
    ],
)
async def test_registry_rejects_invalid_arguments_without_calling_handler(
    arguments: str,
) -> None:
    calls: list[SearchPubMedArgs] = []
    registry = make_registry(calls)

    with pytest.raises(InvalidToolArgumentsError) as caught:
        await registry.execute(SEARCH_PUBMED_TOOL_NAME, arguments)

    assert caught.value.tool_name == SEARCH_PUBMED_TOOL_NAME
    assert caught.value.error_count >= 1
    assert caught.value.to_record()["status"] == "invalid_tool_arguments"
    assert calls == []


async def test_registry_rejects_unknown_tool_without_calling_registered_handler() -> None:
    calls: list[SearchPubMedArgs] = []
    registry = make_registry(calls)

    with pytest.raises(UnknownToolError) as caught:
        await registry.execute("delete_database", "{}")

    assert caught.value.tool_name == "delete_database"
    assert caught.value.to_record() == {
        "status": "unknown_tool",
        "error_type": "UnknownToolError",
        "tool_name": "delete_database",
    }
    assert calls == []


def test_registry_rejects_duplicate_tool_name() -> None:
    calls: list[SearchPubMedArgs] = []
    registry = make_registry(calls)
    original = registry.get(SEARCH_PUBMED_TOOL_NAME)

    with pytest.raises(ValueError, match="已注册"):
        registry.register(original)

    assert registry.get(SEARCH_PUBMED_TOOL_NAME) is original


async def test_registry_times_out_slow_handler() -> None:
    completed = False

    async def slow_handler(arguments: SearchPubMedArgs) -> dict[str, Any]:
        nonlocal completed
        await asyncio.sleep(0.05)
        completed = True
        return {"query": arguments.query}

    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name=SEARCH_PUBMED_TOOL_NAME,
            arguments_model=SearchPubMedArgs,
            handler=slow_handler,
            timeout_seconds=0.001,
        )
    )

    with pytest.raises(ToolTimeoutError) as caught:
        await registry.execute(
            SEARCH_PUBMED_TOOL_NAME,
            json.dumps({"query": "diabetes", "limit": 1}),
        )

    assert caught.value.timeout_seconds == 0.001
    assert caught.value.to_record()["status"] == "tool_timeout"
    assert completed is False


def test_tool_definition_rejects_non_positive_timeout() -> None:
    async def handler(arguments: SearchPubMedArgs) -> dict[str, Any]:
        return {"query": arguments.query}

    with pytest.raises(ValueError, match="timeout_seconds"):
        ToolDefinition(
            name=SEARCH_PUBMED_TOOL_NAME,
            arguments_model=SearchPubMedArgs,
            handler=handler,
            timeout_seconds=0,
        )
