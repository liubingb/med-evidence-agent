"""输出 golden set 总量、类别分布与覆盖标签报告。"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from med_evidence_agent.golden_set import read_golden_set_jsonl
from med_evidence_agent.golden_set_eval import evaluate_golden_set_coverage
from med_evidence_agent.quality_gate import QualityGateError, require_golden_set_coverage_gate

DEFAULT_GOLDEN_SET = Path("data/eval/golden_set_v2.jsonl")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="评估版本化 golden set 的总量与类别分布")
    parser.add_argument("--golden-set", type=Path, default=DEFAULT_GOLDEN_SET)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = evaluate_golden_set_coverage(read_golden_set_jsonl(args.golden_set))
    print(report.model_dump_json())
    try:
        require_golden_set_coverage_gate(report)
    except QualityGateError as error:
        print(f"quality_gate_error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
