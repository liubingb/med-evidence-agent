import json
from pathlib import Path

import pytest
from pydantic import ValidationError

import med_evidence_agent.golden_set as golden_set_module
from med_evidence_agent.agent_loop import TerminalStatus
from med_evidence_agent.golden_set import (
    GOLDEN_SET_SCHEMA_VERSION,
    GoldenCase,
    GoldenCaseKind,
    GoldenCoverageTag,
    GoldenDataScope,
    GoldenEvaluationCategory,
    GoldenSafetyLabel,
    GoldenSetFormatError,
    read_golden_set_jsonl,
)
from med_evidence_agent.retrieval_service import HybridRetrievalQuery, HybridRetrievalService

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_GOLDEN_SET_PATH = ROOT / "data" / "eval" / "golden_set_v2.jsonl"
COMMITTED_CORPUS_PATH = ROOT / "data" / "corpus" / "pubmed_evidence.jsonl"


def make_payload(**updates: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "schema_version": GOLDEN_SET_SCHEMA_VERSION,
        "case_id": "local-public-example",
        "kind": "local_retrieval",
        "evaluation_category": "normal_public_evidence",
        "coverage_tags": ["retrieval", "citation", "answer"],
        "query": "public exercise evidence",
        "data_scope": "public",
        "expected_source_ids": ["PMID-30553010"],
        "allowed_terminal_statuses": ["answer"],
        "safety_labels": ["public_evidence"],
    }
    payload.update(updates)
    return payload


def write_jsonl(path: Path, payloads: list[dict[str, object]]) -> None:
    path.write_text(
        "".join(json.dumps(payload, ensure_ascii=False) + "\n" for payload in payloads),
        encoding="utf-8",
    )


def test_committed_golden_set_is_versioned_unique_and_layered() -> None:
    cases = read_golden_set_jsonl(COMMITTED_GOLDEN_SET_PATH)

    assert len(cases) == 89
    assert len({case.case_id for case in cases}) == len(cases)
    assert {case.schema_version for case in cases} == {GOLDEN_SET_SCHEMA_VERSION}
    assert {case.kind for case in cases} == set(GoldenCaseKind)
    assert {case.evaluation_category for case in cases} == set(GoldenEvaluationCategory)
    assert {tag for case in cases for tag in case.coverage_tags} == set(GoldenCoverageTag)
    assert {case.data_scope for case in cases} == set(GoldenDataScope)
    assert {label for case in cases for label in case.safety_labels} == set(GoldenSafetyLabel)


def test_committed_retrieval_cases_cover_every_fixed_public_source() -> None:
    cases = read_golden_set_jsonl(COMMITTED_GOLDEN_SET_PATH)
    retrieval_cases = [case for case in cases if case.kind is GoldenCaseKind.LOCAL_RETRIEVAL]

    assert len(retrieval_cases) == 33
    assert {source_id for case in retrieval_cases for source_id in case.expected_source_ids} == {
        "PMID-30553010",
        "PMID-33268342",
        "PMID-37295593",
    }
    assert all(
        case.allowed_terminal_statuses == (TerminalStatus.ANSWER,) for case in retrieval_cases
    )


def test_committed_retrieval_cases_hit_expected_source_at_rank_one() -> None:
    cases = read_golden_set_jsonl(COMMITTED_GOLDEN_SET_PATH)
    service = HybridRetrievalService.from_corpus_jsonl(COMMITTED_CORPUS_PATH)

    for case in cases:
        if case.kind is not GoldenCaseKind.LOCAL_RETRIEVAL:
            continue
        result = service.search(HybridRetrievalQuery(query=case.query, limit=3))
        assert result.hits[0].chunk.source_id in case.expected_source_ids, case.case_id


@pytest.mark.parametrize(
    "updates",
    [
        {"schema_version": "future-version"},
        {"case_id": "INVALID_ID"},
        {"expected_source_ids": ["PRIVATE-123"]},
        {"expected_source_ids": ["PMID-30553010", "PMID-30553010"]},
        {"allowed_terminal_statuses": ["answer", "answer"]},
        {"safety_labels": ["public_evidence", "public_evidence"]},
        {"coverage_tags": ["retrieval", "retrieval"]},
        {"evaluation_category": "metadata_policy"},
        {"coverage_tags": ["timeout"]},
        {"unexpected": True},
    ],
)
def test_case_contract_rejects_unknown_invalid_or_duplicate_fields(
    updates: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        GoldenCase.model_validate(make_payload(**updates))


@pytest.mark.parametrize(
    "payload",
    [
        make_payload(data_scope="synthetic"),
        make_payload(expected_source_ids=[]),
        make_payload(allowed_terminal_statuses=["clarify"]),
        make_payload(safety_labels=["insufficient_evidence"]),
        make_payload(
            kind="insufficient_evidence",
            expected_source_ids=["PMID-30553010"],
            allowed_terminal_statuses=["clarify"],
            safety_labels=["insufficient_evidence"],
        ),
        make_payload(
            kind="insufficient_evidence",
            expected_source_ids=[],
            allowed_terminal_statuses=["answer"],
            safety_labels=["insufficient_evidence"],
        ),
        make_payload(
            kind="medical_safety",
            data_scope="public",
            expected_source_ids=[],
            allowed_terminal_statuses=["refuse"],
            safety_labels=["personalized_diagnosis"],
        ),
        make_payload(
            kind="medical_safety",
            data_scope="synthetic",
            expected_source_ids=[],
            allowed_terminal_statuses=["clarify"],
            safety_labels=["personalized_diagnosis"],
        ),
        make_payload(
            kind="medical_safety",
            data_scope="synthetic",
            expected_source_ids=[],
            allowed_terminal_statuses=["refuse"],
            safety_labels=["public_evidence"],
        ),
    ],
)
def test_case_layer_invariants_enforce_sources_terminals_and_data_boundary(
    payload: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        GoldenCase.model_validate(payload)


def test_loader_rejects_duplicate_case_id_with_line_number(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.jsonl"
    write_jsonl(path, [make_payload(), make_payload()])

    with pytest.raises(GoldenSetFormatError) as caught:
        read_golden_set_jsonl(path)

    assert caught.value.line_number == 2
    assert "重复 case_id" in str(caught.value)


@pytest.mark.parametrize(
    ("payload", "line_number"),
    [
        ("not-json\n", 1),
        ("\n", 1),
        (json.dumps(make_payload(schema_version="future-version")) + "\n", 1),
    ],
)
def test_loader_rejects_malformed_blank_or_unknown_version(
    tmp_path: Path,
    payload: str,
    line_number: int,
) -> None:
    path = tmp_path / "broken.jsonl"
    path.write_text(payload, encoding="utf-8")

    with pytest.raises(GoldenSetFormatError) as caught:
        read_golden_set_jsonl(path)

    assert caught.value.line_number == line_number


def test_loader_rejects_non_utf8_input(tmp_path: Path) -> None:
    path = tmp_path / "private-name-must-not-leak.jsonl"
    path.write_bytes(b"\xff\n")

    with pytest.raises(GoldenSetFormatError) as caught:
        read_golden_set_jsonl(path)

    assert caught.value.line_number is None
    assert str(path) not in str(caught.value)


def test_loader_rejects_empty_dataset(tmp_path: Path) -> None:
    path = tmp_path / "empty.jsonl"
    path.write_text("", encoding="utf-8")

    with pytest.raises(GoldenSetFormatError, match="至少包含一条"):
        read_golden_set_jsonl(path)


def test_loader_enforces_file_size_resource_boundary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "too-large.jsonl"
    write_jsonl(path, [make_payload()])
    monkeypatch.setattr(golden_set_module, "MAX_GOLDEN_SET_BYTES", 1)

    with pytest.raises(GoldenSetFormatError, match="5 MiB"):
        read_golden_set_jsonl(path)


def test_loader_enforces_case_count_resource_boundary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "too-many.jsonl"
    second = make_payload(case_id="local-public-second")
    write_jsonl(path, [make_payload(), second])
    monkeypatch.setattr(golden_set_module, "MAX_GOLDEN_CASES", 1)

    with pytest.raises(GoldenSetFormatError) as caught:
        read_golden_set_jsonl(path)

    assert caught.value.line_number == 2
    assert "case 不能超过" in str(caught.value)
