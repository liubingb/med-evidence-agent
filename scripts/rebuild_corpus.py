"""重建公开证据语料并可选比较 BM25、exact vector 与 RRF hybrid 排名。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from med_evidence_agent.bm25 import BM25Index, BM25SearchHit
from med_evidence_agent.corpus import (
    ChunkingConfig,
    build_corpus,
    load_evidence_records_json,
    write_corpus_jsonl,
)
from med_evidence_agent.hybrid_search import (
    DEFAULT_RRF_K,
    RRF_VERSION,
    HybridSearchHit,
    reciprocal_rank_fusion,
)
from med_evidence_agent.vector_search import (
    ExactVectorIndex,
    HashingEmbeddingProvider,
    VectorSearchHit,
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
        bm25_hits = BM25Index(chunks).search(args.verify_query, limit=3)
        vector_index = ExactVectorIndex(chunks, HashingEmbeddingProvider())
        vector_hits = vector_index.search(args.verify_query, limit=3)
        hybrid_hits = reciprocal_rank_fusion(bm25_hits, vector_hits, limit=3)
        comparison = {
            "query": args.verify_query,
            "embedding": vector_index.metadata.model_dump(mode="json"),
            "fusion": {"version": RRF_VERSION, "rrf_k": DEFAULT_RRF_K},
            "rankings": {
                "bm25": [_ranking_item(hit) for hit in bm25_hits],
                "vector": [_ranking_item(hit) for hit in vector_hits],
                "hybrid": [_ranking_item(hit) for hit in hybrid_hits],
            },
        }
        print(json.dumps(comparison, ensure_ascii=False, sort_keys=True))
        for name, hits in (
            ("BM25", bm25_hits),
            ("vector", vector_hits),
            ("hybrid", hybrid_hits),
        ):
            actual_source_id = hits[0].chunk.source_id if hits else None
            if actual_source_id != args.expected_source_id:
                raise SystemExit(
                    f"{name} verification failed: expected {args.expected_source_id}, "
                    f"got {actual_source_id}"
                )
            print(f"{name} verification passed: {actual_source_id}")


def _ranking_item(
    hit: BM25SearchHit | VectorSearchHit | HybridSearchHit,
) -> dict[str, object]:
    return {
        "rank": hit.rank,
        "score": hit.score,
        "chunk_id": hit.chunk.chunk_id,
        "source_id": hit.chunk.source_id,
    }


if __name__ == "__main__":
    main()
