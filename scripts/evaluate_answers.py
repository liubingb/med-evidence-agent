"""对固定离线结果运行确定性回答终态与引用合同评估。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from med_evidence_agent.answer_eval import (
    evaluate_answer_contracts,
    read_answer_contract_results_jsonl,
)
from med_evidence_agent.golden_set import read_golden_set_jsonl
from med_evidence_agent.quality_gate import QualityGateError, require_answer_contract_gate

DEFAULT_GOLDEN_SET = Path("data/eval/golden_set_v1.jsonl")
DEFAULT_RESULTS = Path("data/eval/answer_contract_results_v1.jsonl")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--golden-set", type=Path, default=DEFAULT_GOLDEN_SET)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = evaluate_answer_contracts(
        read_golden_set_jsonl(args.golden_set),
        read_answer_contract_results_jsonl(args.results),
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
        require_answer_contract_gate(report)
    except QualityGateError as exc:
        print(f"quality_gate_error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
