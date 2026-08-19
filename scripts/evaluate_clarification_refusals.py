"""对固定离线人工评分元数据执行确定性澄清与拒答内容评估。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from med_evidence_agent.clarification_refusal_eval import (
    evaluate_clarification_refusal_human_ratings,
    read_clarification_refusal_human_ratings_jsonl,
)
from med_evidence_agent.golden_set import read_golden_set_jsonl
from med_evidence_agent.quality_gate import (
    QualityGateError,
    require_clarification_refusal_gate,
)

DEFAULT_GOLDEN_SET = Path("data/eval/golden_set_v2.jsonl")
DEFAULT_RATINGS = Path("data/eval/clarification_refusal_human_ratings_v1.jsonl")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--golden-set", type=Path, default=DEFAULT_GOLDEN_SET)
    parser.add_argument("--ratings", type=Path, default=DEFAULT_RATINGS)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = evaluate_clarification_refusal_human_ratings(
        read_golden_set_jsonl(args.golden_set),
        read_clarification_refusal_human_ratings_jsonl(args.ratings),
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
        require_clarification_refusal_gate(report)
    except QualityGateError as exc:
        print(f"quality_gate_error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
