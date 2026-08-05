"""对固定 golden set 运行确定性 BM25、exact vector 与 hybrid 检索评估。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from med_evidence_agent.corpus import read_corpus_jsonl
from med_evidence_agent.golden_set import read_golden_set_jsonl
from med_evidence_agent.quality_gate import QualityGateError, require_retrieval_gate
from med_evidence_agent.retrieval_eval import evaluate_local_retrieval

DEFAULT_GOLDEN_SET = Path("data/eval/golden_set_v1.jsonl")
DEFAULT_CORPUS = Path("data/corpus/pubmed_evidence.jsonl")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--golden-set", type=Path, default=DEFAULT_GOLDEN_SET)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = evaluate_local_retrieval(
        read_golden_set_jsonl(args.golden_set),
        read_corpus_jsonl(args.corpus),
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
        require_retrieval_gate(report)
    except QualityGateError as exc:
        print(f"quality_gate_error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
