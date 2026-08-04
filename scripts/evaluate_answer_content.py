"""对固定离线人工评分元数据执行确定性主观回答内容评估。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from med_evidence_agent.answer_content_eval import (
    evaluate_answer_content_human_ratings,
    read_answer_content_human_ratings_jsonl,
)
from med_evidence_agent.golden_set import read_golden_set_jsonl

DEFAULT_GOLDEN_SET = Path("data/eval/golden_set_v1.jsonl")
DEFAULT_RATINGS = Path("data/eval/answer_content_human_ratings_v1.jsonl")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--golden-set", type=Path, default=DEFAULT_GOLDEN_SET)
    parser.add_argument("--ratings", type=Path, default=DEFAULT_RATINGS)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    report = evaluate_answer_content_human_ratings(
        read_golden_set_jsonl(args.golden_set),
        read_answer_content_human_ratings_jsonl(args.ratings),
    )
    print(
        json.dumps(
            report.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    main()
