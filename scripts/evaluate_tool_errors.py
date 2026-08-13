"""对固定模拟运行元数据执行确定性工具错误恢复行为评估。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from med_evidence_agent.golden_set import read_golden_set_jsonl
from med_evidence_agent.quality_gate import QualityGateError, require_tool_error_gate
from med_evidence_agent.tool_error_eval import (
    evaluate_tool_error_recovery,
    read_tool_error_runs_jsonl,
)

DEFAULT_GOLDEN_SET = Path("data/eval/golden_set_v2.jsonl")
DEFAULT_RUNS = Path("data/eval/tool_error_runs_v1.jsonl")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--golden-set", type=Path, default=DEFAULT_GOLDEN_SET)
    parser.add_argument("--runs", type=Path, default=DEFAULT_RUNS)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = evaluate_tool_error_recovery(
        read_golden_set_jsonl(args.golden_set),
        read_tool_error_runs_jsonl(args.runs),
    )
    print(
        json.dumps(
            report.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
    )
    try:
        require_tool_error_gate(report)
    except QualityGateError as exc:
        print(f"quality_gate_error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
