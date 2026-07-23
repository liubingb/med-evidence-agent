"""离线演示白名单工具注册、参数校验和单次模拟执行。"""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from typing import Any

from mock_tool_handlers import build_demo_tool_registry

from med_evidence_agent.tool_calling import (
    GET_SOURCE_METADATA_TOOL_NAME,
    SEARCH_PUBMED_TOOL_NAME,
    SEARCH_TRIALS_TOOL_NAME,
    extract_first_tool_call,
)
from med_evidence_agent.tool_errors import InvalidToolCallError, ToolRegistryError

DEFAULT_QUERY = "type 2 diabetes exercise"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="通过本地白名单执行一个模拟 search_pubmed；不发送网络请求。"
    )
    parser.add_argument("--tool", default=SEARCH_PUBMED_TOOL_NAME)
    parser.add_argument("--query", default=DEFAULT_QUERY)
    parser.add_argument("--limit", type=int, default=2)
    parser.add_argument(
        "--scenario",
        choices=("paper", "trial", "metadata", "invalid", "unknown", "timeout"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    envelope = _simulated_response(
        scenario=args.scenario,
        direct_tool=args.tool,
        direct_query=args.query,
        direct_limit=args.limit,
    )
    registry = build_demo_tool_registry(simulate_pubmed_timeout=args.scenario == "timeout")

    try:
        tool_call = extract_first_tool_call(envelope)
        result = asyncio.run(
            registry.execute(
                tool_call.function.name,
                tool_call.function.arguments,
            )
        )
    except (InvalidToolCallError, ToolRegistryError) as error:
        print(
            json.dumps(
                {**error.to_record(), "network_request_sent": False},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 2

    print(
        json.dumps(
            {
                "status": "success",
                "tool_call_id": tool_call.id,
                "tool_name": tool_call.function.name,
                "selection_source": ("simulated_model_response" if args.scenario else "cli_direct"),
                "result": result,
                "network_request_sent": False,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def _simulated_response(
    *,
    scenario: str | None,
    direct_tool: str,
    direct_query: str,
    direct_limit: int,
) -> dict[str, Any]:
    tool_name = direct_tool
    arguments: dict[str, Any] = {"query": direct_query, "limit": direct_limit}

    if scenario == "paper":
        tool_name = SEARCH_PUBMED_TOOL_NAME
        arguments = {"query": "hypertension salt reduction", "limit": 2}
    elif scenario == "trial":
        tool_name = SEARCH_TRIALS_TOOL_NAME
        arguments = {"condition": "Alzheimer disease", "status": "recruiting", "limit": 2}
    elif scenario == "metadata":
        tool_name = GET_SOURCE_METADATA_TOOL_NAME
        arguments = {"source_id": "PMID-DEMO-001"}
    elif scenario == "invalid":
        tool_name = SEARCH_PUBMED_TOOL_NAME
        arguments = {"query": "ab", "limit": 0}
    elif scenario == "unknown":
        tool_name = "delete_database"
        arguments = {}
    elif scenario == "timeout":
        tool_name = SEARCH_PUBMED_TOOL_NAME
        arguments = {"query": "asthma adherence", "limit": 1}

    return {
        "choices": [
            {
                "message": {
                    "tool_calls": [
                        {
                            "id": f"call-{scenario or 'direct'}-001",
                            "type": "function",
                            "function": {
                                "name": tool_name,
                                "arguments": json.dumps(arguments, ensure_ascii=False),
                            },
                        }
                    ]
                }
            }
        ]
    }


if __name__ == "__main__":
    raise SystemExit(main())
