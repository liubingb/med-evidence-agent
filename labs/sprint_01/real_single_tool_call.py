"""真实单轮 DeepSeek Tool Call：模型选择后执行一次本地模拟工具并停止。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence

from mock_tool_handlers import build_demo_tool_registry

from med_evidence_agent.analyzer import DailyTokenBudget, ToolCallSelector
from med_evidence_agent.deepseek_client import DeepSeekClient
from med_evidence_agent.errors import DeepSeekClientError
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.settings import Settings
from med_evidence_agent.tool_calling import (
    GET_SOURCE_METADATA_TOOL_NAME,
    SEARCH_PUBMED_TOOL_NAME,
    SEARCH_TRIALS_TOOL_NAME,
)
from med_evidence_agent.tool_errors import ToolRegistryError

DEFAULT_TOPIC = "查找 2 型糖尿病运动干预的公开论文资料"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "向 DeepSeek 发送三个 strict 工具，执行返回的第一个 Tool Call；工具结果不会回传模型。"
        )
    )
    parser.add_argument("--topic", default=DEFAULT_TOPIC)
    parser.add_argument(
        "--tool-choice",
        choices=(
            "auto",
            SEARCH_PUBMED_TOOL_NAME,
            SEARCH_TRIALS_TOOL_NAME,
            GET_SOURCE_METADATA_TOOL_NAME,
        ),
        default=SEARCH_PUBMED_TOOL_NAME,
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = Settings()
    recorder = RunRecorder(settings.deepseek_run_log_path)
    selector = ToolCallSelector(
        client=DeepSeekClient(settings),
        recorder=recorder,
        budget=DailyTokenBudget(recorder, settings.deepseek_daily_token_budget),
    )
    forced_tool_name = None if args.tool_choice == "auto" else args.tool_choice

    try:
        selection = selector.select_tool(args.topic, tool_name=forced_tool_name)
        result = asyncio.run(
            build_demo_tool_registry().execute(
                selection.tool_call.function.name,
                selection.tool_call.function.arguments,
            )
        )
    except (DeepSeekClientError, ToolRegistryError) as error:
        print(json.dumps(error.to_record(), ensure_ascii=False, indent=2), file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "status": "success",
                "selection_source": "deepseek_api",
                "tool_choice": args.tool_choice,
                "tool_call_id": selection.tool_call.id,
                "tool_name": selection.tool_call.function.name,
                "request_id": selection.request_id,
                "model": selection.model,
                "latency_ms": selection.latency_ms,
                "usage": selection.usage.model_dump(),
                "tool_result": result,
                "tool_result_returned_to_model": False,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
