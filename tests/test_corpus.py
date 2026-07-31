import json
from pathlib import Path

import pytest

import med_evidence_agent.corpus as corpus_module
from med_evidence_agent.bm25 import BM25Index, tokenize_for_bm25
from med_evidence_agent.corpus import (
    CORPUS_SCHEMA_VERSION,
    ChunkingConfig,
    CorpusFormatError,
    build_corpus,
    chunk_evidence_record,
    clean_evidence_text,
    load_evidence_records_json,
    read_corpus_jsonl,
    write_corpus_jsonl,
)
from med_evidence_agent.models import EvidenceRecord

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_RECORDS_PATH = ROOT / "data" / "public_evidence_records.json"
COMMITTED_CORPUS_PATH = ROOT / "data" / "corpus" / "pubmed_evidence.jsonl"


def make_record(
    source_id: str = "PMID-12345678",
    *,
    title: str = "Exercise evidence",
    abstract: str | None = "Public abstract about insulin resistance.",
) -> EvidenceRecord:
    pmid = source_id.removeprefix("PMID-")
    return EvidenceRecord(
        source_id=source_id,
        source_url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
        source="pubmed",
        title=title,
        abstract=abstract,
        published_date="2026-Jul-31",
    )


def test_clean_evidence_text_normalizes_unicode_controls_and_whitespace() -> None:
    assert clean_evidence_text("ＡＢＣ\u200b\t  insulin\r\nresistance") == (
        "ABC insulin resistance"
    )


def test_chunk_is_versioned_deterministic_and_preserves_source() -> None:
    record = make_record(title="  Exercise  evidence ", abstract="Insulin\nresistance.")

    first = chunk_evidence_record(record)
    second = chunk_evidence_record(record)

    assert first == second
    assert len(first) == 1
    chunk = first[0]
    assert chunk.schema_version == CORPUS_SCHEMA_VERSION
    assert chunk.chunk_id.startswith("PMID-12345678:c0000:")
    assert chunk.source_id == record.source_id
    assert str(chunk.source_url) == str(record.source_url)
    assert chunk.text == "Exercise evidence Insulin resistance."


def test_long_record_chunks_with_bounded_overlap_and_stable_indexes() -> None:
    words = [f"term{index:03d}" for index in range(80)]
    record = make_record(abstract=" ".join(words))
    config = ChunkingConfig(max_chars=120, overlap_chars=20)

    chunks = chunk_evidence_record(record, config=config)

    assert len(chunks) > 1
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
    assert all(len(chunk.text) <= config.max_chars for chunk in chunks)
    assert all(chunk.max_chars == 120 for chunk in chunks)
    assert all(chunk.overlap_chars == 20 for chunk in chunks)


@pytest.mark.parametrize(
    ("max_chars", "overlap_chars"),
    [(99, 0), (10_001, 0), (100, -1), (100, 100), (3000, 2001)],
)
def test_chunking_config_rejects_invalid_resource_bounds(
    max_chars: int,
    overlap_chars: int,
) -> None:
    with pytest.raises(ValueError):
        ChunkingConfig(max_chars=max_chars, overlap_chars=overlap_chars)


def test_build_corpus_sorts_sources_and_rejects_duplicates() -> None:
    later = make_record("PMID-87654321")
    earlier = make_record("PMID-12345678")

    chunks = build_corpus([later, earlier])

    assert [chunk.source_id for chunk in chunks] == [
        "PMID-12345678",
        "PMID-87654321",
    ]
    with pytest.raises(ValueError, match="重复 source_id"):
        build_corpus([earlier, earlier])


def test_corpus_jsonl_round_trip_is_byte_deterministic(tmp_path: Path) -> None:
    chunks = build_corpus([make_record()])
    first_path = tmp_path / "first.jsonl"
    second_path = tmp_path / "second.jsonl"

    write_corpus_jsonl(first_path, chunks)
    write_corpus_jsonl(second_path, chunks)

    assert first_path.read_bytes() == second_path.read_bytes()
    assert read_corpus_jsonl(first_path) == chunks


def test_write_corpus_rejects_excessive_chunk_count(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chunks = build_corpus([make_record("PMID-12345678"), make_record("PMID-87654321")])
    monkeypatch.setattr(corpus_module, "MAX_CORPUS_RECORDS", 1)

    with pytest.raises(ValueError, match="语料块不能超过"):
        write_corpus_jsonl(tmp_path / "too-large.jsonl", chunks)


def test_read_corpus_rejects_tampered_text_identity(tmp_path: Path) -> None:
    path = tmp_path / "tampered.jsonl"
    write_corpus_jsonl(path, build_corpus([make_record()]))
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["text"] = "Tampered public content"
    path.write_text(json.dumps(payload) + "\n", encoding="utf-8")

    with pytest.raises(CorpusFormatError) as caught:
        read_corpus_jsonl(path)

    assert caught.value.line_number == 1


@pytest.mark.parametrize(
    ("payload", "line_number"),
    [
        ("not-json\n", 1),
        ("\n", 1),
        (
            json.dumps(
                {
                    "schema_version": "future-version",
                    "chunk_id": "PMID-12345678:c0000:123456789abc",
                }
            )
            + "\n",
            1,
        ),
    ],
)
def test_read_corpus_rejects_malformed_or_unknown_version(
    tmp_path: Path,
    payload: str,
    line_number: int,
) -> None:
    path = tmp_path / "broken.jsonl"
    path.write_text(payload, encoding="utf-8")

    with pytest.raises(CorpusFormatError) as caught:
        read_corpus_jsonl(path)

    assert caught.value.line_number == line_number


def test_bm25_tokenizer_and_expected_public_source_hit() -> None:
    records = load_evidence_records_json(PUBLIC_RECORDS_PATH)
    chunks = build_corpus(records)

    assert tokenize_for_bm25("Type-2 DIABETES") == ["type", "2", "diabetes"]
    hits = BM25Index(chunks).search(
        "structured exercise insulin resistance type 2 diabetes",
        limit=3,
    )

    assert hits[0].rank == 1
    assert hits[0].chunk.source_id == "PMID-30553010"
    assert hits[0].score > 0


@pytest.mark.parametrize(
    ("query", "limit"),
    [(" ", 1), ("---", 1), ("valid", 0), ("valid", 101)],
)
def test_bm25_rejects_invalid_query_or_limit(query: str, limit: int) -> None:
    index = BM25Index(build_corpus([make_record()]))

    with pytest.raises(ValueError):
        index.search(query, limit=limit)


def test_bm25_empty_index_returns_no_hits() -> None:
    assert BM25Index([]).search("public evidence") == []


def test_committed_corpus_matches_deterministic_rebuild(tmp_path: Path) -> None:
    records = load_evidence_records_json(PUBLIC_RECORDS_PATH)
    rebuilt_path = tmp_path / "rebuilt.jsonl"

    write_corpus_jsonl(rebuilt_path, build_corpus(records))

    assert rebuilt_path.read_bytes() == COMMITTED_CORPUS_PATH.read_bytes()
