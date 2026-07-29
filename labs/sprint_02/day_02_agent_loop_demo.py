"""运行 Sprint 02 Day 2 的非法参数、未知工具或超时离线场景。"""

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
    scripted_tool_call,
)
from med_evidence_agent.tool_calling import SEARCH_PUBMED_TOOL_NAME


def build_model(scenario: str) -> ScriptedModel:
    if scenario == "invalid":
        tool_name = SEARCH_PUBMED_TOOL_NAME
        arguments = '{"query": "diabetes exercise", "limit": 0}'
        terminal = TerminalDecision(
            status=TerminalStatus.CLARIFY,
            content="工具参数无效，请重新确认需要返回的公开资料数量。",
        )
    elif scenario == "unknown":
        tool_name = "delete_database"
        arguments = "{}"
        terminal = TerminalDecision(
            status=TerminalStatus.REFUSE,
            content="请求的工具不在允许列表中，应用已安全停止。",
        )
    else:
        tool_name = SEARCH_PUBMED_TOOL_NAME
        arguments = '{"query": "diabetes exercise", "limit": 1}'
        terminal = TerminalDecision(
            status=TerminalStatus.REFUSE,
            content="模拟检索工具超时，当前无法取得足够的公开证据。",
        )

    return ScriptedModel(
        [
            scripted_tool_call(
                call_id=f"call-day-02-{scenario}",
                tool_name=tool_name,
                arguments=arguments,
            ),
            terminal,
        ]
    )


async def run_demo(scenario: str) -> dict[str, object]:
    model = build_model(scenario)
    registry = build_demo_tool_registry(simulate_pubmed_timeout=scenario == "timeout")
    result = await AgentLoop(model=model, registry=registry).run(
        "查找 2 型糖尿病运动干预的公开论文"
    )
    observations = [
        json.loads(message["content"]) for message in result.messages if message["role"] == "tool"
    ]
    return {
        "scenario": scenario,
        "status": result.status.value,
        "steps_used": result.steps_used,
        "model_call_count": model.call_count,
        "tool_execution_count": result.tool_execution_count,
        "message_roles": [message["role"] for message in result.messages],
        "tool_observations": observations,
        "step_logs": [step.to_record() for step in result.step_logs],
        "selection_source": "scripted_fake_model",
        "network_request_sent": False,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scenario",
        choices=("invalid", "unknown", "timeout"),
        default="invalid",
    )
    return parser.parse_args()


def main() -> int:
    print(json.dumps(asyncio.run(run_demo(parse_args().scenario)), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
