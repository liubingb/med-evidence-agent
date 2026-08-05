"""在五分钟内演示公开证据成功、证据不足和医疗安全拒答。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from med_evidence_agent.api import AnalyzeRequest
from med_evidence_agent.errors import DeepSeekClientError
from med_evidence_agent.project_demo import (
    DEFAULT_DEMO_CORPUS_PATH,
    LiveProjectDemoReport,
    ProjectDemoError,
    ProjectDemoReport,
    build_live_project_demo_report,
    require_project_demo_passed,
    run_offline_project_demo,
)
from med_evidence_agent.runtime import runtime_resource_context

DEFAULT_LIVE_TOPIC = (
    "请仅使用 search_pubmed 整理 type 2 diabetes exercise systematic review 的公开证据，"
    "给出可核验来源；不要提供诊断或治疗建议。"
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--corpus",
        type=Path,
        default=DEFAULT_DEMO_CORPUS_PATH,
        help="默认离线演示使用的版本化公开语料",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="显式调用真实 DeepSeek 与 PubMed；会联网并产生模型费用",
    )
    parser.add_argument(
        "--topic",
        help="仅供 --live 使用的公开医学证据主题",
    )
    args = parser.parse_args(argv)
    if args.topic is not None and not args.live:
        parser.error("--topic 只能与 --live 一起使用")
    return args


async def _run_live(topic: str) -> LiveProjectDemoReport:
    request = AnalyzeRequest(topic=topic)
    async with runtime_resource_context() as resources:
        result = await resources.create_analyzer().analyze(request.topic)
    return build_live_project_demo_report(result)


def _print_report(report: ProjectDemoReport | LiveProjectDemoReport) -> None:
    print(
        json.dumps(
            report.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
        )
    )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        report = (
            asyncio.run(_run_live(args.topic or DEFAULT_LIVE_TOPIC))
            if args.live
            else asyncio.run(run_offline_project_demo(args.corpus))
        )
        _print_report(report)
        require_project_demo_passed(report)
    except ProjectDemoError as error:
        print(
            json.dumps(error.to_record(), ensure_ascii=False, sort_keys=True),
            file=sys.stderr,
        )
        return 1
    except ValidationError:
        print('{"error_type":"ValidationError","status":"input_rejected"}', file=sys.stderr)
        return 1
    except DeepSeekClientError as error:
        print(
            json.dumps(
                {"error_type": type(error).__name__, "status": error.status},
                ensure_ascii=False,
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return 1
    except ValueError:
        print('{"error_type":"ValueError","status":"configuration_invalid"}', file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
