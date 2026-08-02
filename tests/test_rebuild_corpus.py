import json
import sys
from pathlib import Path

from scripts import rebuild_corpus


def test_rebuild_cli_outputs_comparable_bm25_vector_and_hybrid_rankings(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    output_path = tmp_path / "corpus.jsonl"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rebuild_corpus.py",
            "--output",
            str(output_path),
            "--verify-query",
            "structured exercise insulin resistance type 2 diabetes",
            "--expected-source-id",
            "PMID-30553010",
        ],
    )

    rebuild_corpus.main()

    lines = capsys.readouterr().out.splitlines()
    comparison = json.loads(lines[1])
    assert output_path.exists()
    assert comparison["embedding"] == {
        "dimensions": 256,
        "model": "unicode-token-hashing",
        "normalization": "l2",
        "provider": "local",
        "version": "token-hashing-l2-v1",
    }
    assert comparison["fusion"] == {
        "rrf_k": 60,
        "version": "reciprocal-rank-fusion-v1",
    }
    assert set(comparison["rankings"]) == {"bm25", "vector", "hybrid"}
    assert comparison["rankings"]["bm25"][0]["source_id"] == "PMID-30553010"
    assert comparison["rankings"]["vector"][0]["source_id"] == "PMID-30553010"
    assert comparison["rankings"]["hybrid"][0]["source_id"] == "PMID-30553010"
    assert set(comparison["rankings"]["vector"][0]) == {
        "chunk_id",
        "rank",
        "score",
        "source_id",
    }
    assert lines[-3:] == [
        "BM25 verification passed: PMID-30553010",
        "vector verification passed: PMID-30553010",
        "hybrid verification passed: PMID-30553010",
    ]
