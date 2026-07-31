"""从公开 EvidenceRecord JSON 重建版本化语料并可选执行 BM25 验收。"""

from __future__ import annotations

import argparse
from pathlib import Path

from med_evidence_agent.bm25 import BM25Index
from med_evidence_agent.corpus import (
    ChunkingConfig,
    build_corpus,
    load_evidence_records_json,
    write_corpus_jsonl,
)

DEFAULT_INPUT = Path("data/public_evidence_records.json")
DEFAULT_OUTPUT = Path("data/corpus/pubmed_evidence.jsonl")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-chars", type=int, default=1200)
    parser.add_argument("--overlap-chars", type=int, default=200)
    parser.add_argument("--verify-query")
    parser.add_argument("--expected-source-id")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if bool(args.verify_query) != bool(args.expected_source_id):
        raise SystemExit("--verify-query 和 --expected-source-id 必须同时提供")

    records = load_evidence_records_json(args.input)
    chunks = build_corpus(
        records,
        config=ChunkingConfig(
            max_chars=args.max_chars,
            overlap_chars=args.overlap_chars,
        ),
    )
    write_corpus_jsonl(args.output, chunks)
    print(f"rebuilt {len(chunks)} chunks from {len(records)} records: {args.output}")

    if args.verify_query:
        hits = BM25Index(chunks).search(args.verify_query, limit=1)
        actual_source_id = hits[0].chunk.source_id if hits else None
        if actual_source_id != args.expected_source_id:
            raise SystemExit(
                f"BM25 verification failed: expected {args.expected_source_id}, "
                f"got {actual_source_id}"
            )
        print(f"BM25 verification passed: {actual_source_id}")


if __name__ == "__main__":
    main()
