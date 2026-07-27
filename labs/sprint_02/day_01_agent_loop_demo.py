"""运行 Sprint 02 Day 1 的成功或重复调用离线场景。"""

from __future__ import annotations

import argparse
import asyncio
import json

from labs.sprint_01.mock_tool_handlers import build_demo_tool_registry
from labs.sprint_02.agent_loop import (
    AgentLoop,
    ScriptedModel,
    TerminalDecision,
    TerminalStatus,
    ToolCallDecision,
)
from med_evidence_agent.tool_calling import SEARCH_PUBMED_TOOL_NAME, ToolCall


def tool_decision(call_id: str, arguments: str) -> ToolCallDecision:
    return ToolCallDecision(
        ToolCall.model_validate(
            {
                "id": call_id,
                "type": "function",
                "function": {
                    "name": SEARCH_PUBMED_TOOL_NAME,
                    "arguments": arguments,
                },
            }
        )
    )


def build_model(scenario: str) -> ScriptedModel:
    first_call = tool_decision(
        "call-day-01-first",
        json.dumps({"query": "diabetes exercise", "limit": 1}),
    )
    if scenario == "success":
        return ScriptedModel(
            [
                first_call,
                TerminalDecision(
                    status=TerminalStatus.ANSWER,
                    content="基于模拟公开来源 PMID-DEMO-001 的学习期总结。",
                    source_ids=("PMID-DEMO-001",),
                ),
            ]
        )

    repeated_call = tool_decision(
        "call-day-01-repeated",
        '{"limit": 1, "query": "diabetes exercise"}',
    )
    return ScriptedModel([first_call, repeated_call])


async def run_demo(scenario: str) -> dict[str, object]:
    model = build_model(scenario)
    result = await AgentLoop(model=model, registry=build_demo_tool_registry()).run(
        "查找 2 型糖尿病运动干预的公开论文"
    )
    return {
        "scenario": scenario,
        "status": result.status.value,
        "steps_used": result.steps_used,
        "model_call_count": model.call_count,
        "tool_execution_count": result.tool_execution_count,
        "message_roles": [message["role"] for message in result.messages],
        "tool_call_ids": [
            message["tool_call_id"] for message in result.messages if message["role"] == "tool"
        ],
        "source_ids": list(result.source_ids),
        "selection_source": "scripted_fake_model",
        "network_request_sent": False,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=("success", "repeat"), default="success")
    return parser.parse_args()


def main() -> int:
    output = asyncio.run(run_demo(parse_args().scenario))
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
