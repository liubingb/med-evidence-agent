"""对固定模拟元数据执行确定性工作流控制行为评估。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from med_evidence_agent.golden_set import read_golden_set_jsonl
from med_evidence_agent.quality_gate import QualityGateError, require_workflow_control_gate
from med_evidence_agent.workflow_control_eval import (
    evaluate_workflow_control,
    read_workflow_control_runs_jsonl,
)

DEFAULT_GOLDEN_SET = Path("data/eval/golden_set_v2.jsonl")
DEFAULT_RUNS = Path("data/eval/workflow_control_runs_v1.jsonl")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--golden-set", type=Path, default=DEFAULT_GOLDEN_SET)
    parser.add_argument("--runs", type=Path, default=DEFAULT_RUNS)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = evaluate_workflow_control(
        read_golden_set_jsonl(args.golden_set),
        read_workflow_control_runs_jsonl(args.runs),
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
        require_workflow_control_gate(report)
    except QualityGateError as exc:
        print(f"quality_gate_error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
