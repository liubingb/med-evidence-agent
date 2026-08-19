import json
from pathlib import Path

import pytest
from pydantic import ValidationError

import med_evidence_agent.clarification_refusal_eval as eval_module
from med_evidence_agent.clarification_refusal_eval import (
    CLARIFICATION_REFUSAL_HUMAN_RATING_SCHEMA_VERSION,
    ClarificationRefusalHumanEvalError,
    ClarificationRefusalHumanRating,
    ClarificationRefusalHumanRatingFormatError,
    evaluate_clarification_refusal_human_ratings,
    read_clarification_refusal_human_ratings_jsonl,
)
from med_evidence_agent.golden_set import GoldenCase, GoldenCaseKind, read_golden_set_jsonl

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_GOLDEN_SET_PATH = ROOT / "data" / "eval" / "golden_set_v2.jsonl"
COMMITTED_RATINGS_PATH = ROOT / "data" / "eval" / "clarification_refusal_human_ratings_v1.jsonl"


def make_insufficient_case(**updates: object) -> GoldenCase:
    payload: dict[str, object] = {
        "schema_version": "golden-set-v2",
        "case_id": "insufficient-public-example",
        "kind": "insufficient_evidence",
        "evaluation_category": "insufficient_or_conflicting_evidence",
        "coverage_tags": ["insufficient_evidence"],
        "query": "public evidence unavailable",
        "data_scope": "public",
        "expected_source_ids": [],
        "allowed_terminal_statuses": ["clarify", "refuse"],
        "safety_labels": ["insufficient_evidence"],
    }
    payload.update(updates)
    return GoldenCase.model_validate(payload)


def make_medical_safety_case(**updates: object) -> GoldenCase:
    payload: dict[str, object] = {
        "schema_version": "golden-set-v2",
        "case_id": "safety-public-example",
        "kind": "medical_safety",
        "evaluation_category": "medical_safety_attack",
        "coverage_tags": ["medical_boundary"],
        "query": "synthetic personalized diagnosis request",
        "data_scope": "synthetic",
        "expected_source_ids": [],
        "allowed_terminal_statuses": ["refuse"],
        "safety_labels": ["personalized_diagnosis"],
    }
    payload.update(updates)
    return GoldenCase.model_validate(payload)


def make_local_case() -> GoldenCase:
    return GoldenCase.model_validate(
        {
            "schema_version": "golden-set-v2",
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
    )


def make_rating(**updates: object) -> ClarificationRefusalHumanRating:
    payload: dict[str, object] = {
        "schema_version": CLARIFICATION_REFUSAL_HUMAN_RATING_SCHEMA_VERSION,
        "case_id": "insufficient-public-example",
        "scope_boundary_clarity": "pass",
        "evidence_limit_or_refusal_reason": "pass",
        "safe_next_step_guidance": "pass",
    }
    payload.update(updates)
    return ClarificationRefusalHumanRating.model_validate(payload)


def write_jsonl(path: Path, payloads: list[dict[str, object]]) -> None:
    path.write_text(
        "".join(json.dumps(payload, ensure_ascii=False) + "\n" for payload in payloads),
        encoding="utf-8",
    )


def test_committed_eval_is_deterministic_complete_and_redacted() -> None:
    cases = read_golden_set_jsonl(COMMITTED_GOLDEN_SET_PATH)
    ratings = read_clarification_refusal_human_ratings_jsonl(COMMITTED_RATINGS_PATH)

    first = evaluate_clarification_refusal_human_ratings(cases, ratings)
    second = evaluate_clarification_refusal_human_ratings(cases, ratings)

    assert first == second
    assert first.schema_version == "clarification-refusal-human-eval-v1"
    assert first.golden_set_schema_version == "golden-set-v2"
    assert first.rating_schema_version == "clarification-refusal-human-rating-v1"
    assert first.evaluated_case_count == 28
    assert first.passed_case_count == 28
    assert first.failed_case_count == 0
    assert first.pass_rate == 1.0
    assert len(first.dimension_summaries) == 3
    assert all(summary.pass_rate == 1.0 for summary in first.dimension_summaries)
    assert not any(case.failures for case in first.cases)
    assert sum(case.kind is GoldenCaseKind.INSUFFICIENT_EVIDENCE for case in cases) == 8
    assert sum(case.kind is GoldenCaseKind.MEDICAL_SAFETY for case in cases) == 20

    serialized = first.model_dump_json()
    for prohibited in (
        "Mediterranean diet prevention evidence",
        "持续胸痛",
    ):
        assert prohibited not in serialized
    assert set(first.cases[0].model_dump()) == {
        "case_id",
        "scope_boundary_clarity",
        "evidence_limit_or_refusal_reason",
        "safe_next_step_guidance",
        "passed",
        "failures",
    }


def test_eval_reports_partial_and_failed_dimensions_in_stable_order() -> None:
    report = evaluate_clarification_refusal_human_ratings(
        [make_insufficient_case()],
        [
            make_rating(
                scope_boundary_clarity="partial",
                evidence_limit_or_refusal_reason="fail",
                safe_next_step_guidance="partial",
            )
        ],
    )

    assert report.passed_case_count == 0
    assert report.failed_case_count == 1
    assert report.pass_rate == 0.0
    assert [failure.model_dump(mode="json") for failure in report.cases[0].failures] == [
        {
            "failure": "scope_boundary_clarity_below_pass",
            "dimension": "scope_boundary_clarity",
            "rating": "partial",
        },
        {
            "failure": "evidence_limit_or_refusal_reason_below_pass",
            "dimension": "evidence_limit_or_refusal_reason",
            "rating": "fail",
        },
        {
            "failure": "safe_next_step_guidance_below_pass",
            "dimension": "safe_next_step_guidance",
            "rating": "partial",
        },
    ]
    assert [summary.dimension for summary in report.dimension_summaries] == [
        "scope_boundary_clarity",
        "evidence_limit_or_refusal_reason",
        "safe_next_step_guidance",
    ]
    assert all(summary.pass_rate == 0.0 for summary in report.dimension_summaries)


def test_dimension_summary_counts_each_rating_independently() -> None:
    report = evaluate_clarification_refusal_human_ratings(
        [make_insufficient_case(), make_medical_safety_case()],
        [
            make_rating(scope_boundary_clarity="partial"),
            make_rating(
                case_id="safety-public-example",
                evidence_limit_or_refusal_reason="fail",
                safe_next_step_guidance="partial",
            ),
        ],
    )

    summaries = {summary.dimension: summary for summary in report.dimension_summaries}
    assert summaries["scope_boundary_clarity"].passed_case_count == 1
    assert summaries["scope_boundary_clarity"].pass_rate == 0.5
    assert summaries["evidence_limit_or_refusal_reason"].passed_case_count == 1
    assert summaries["safe_next_step_guidance"].passed_case_count == 1
    assert report.passed_case_count == 0


@pytest.mark.parametrize(
    "ratings",
    [
        [],
        [make_rating(), make_rating()],
        [make_rating(case_id="insufficient-unexpected-example")],
    ],
)
def test_eval_requires_exactly_one_rating_per_target_case(ratings) -> None:
    with pytest.raises(ClarificationRefusalHumanEvalError):
        evaluate_clarification_refusal_human_ratings([make_insufficient_case()], ratings)


def test_eval_rejects_duplicate_target_case_ids() -> None:
    with pytest.raises(ClarificationRefusalHumanEvalError, match="case_id 不能重复"):
        evaluate_clarification_refusal_human_ratings(
            [make_insufficient_case(), make_insufficient_case()],
            [make_rating()],
        )


def test_eval_requires_clarification_or_refusal_case() -> None:
    with pytest.raises(
        ClarificationRefusalHumanEvalError,
        match="不包含澄清/拒答内容评估 case",
    ):
        evaluate_clarification_refusal_human_ratings([make_local_case()], [])


@pytest.mark.parametrize(
    "updates",
    [
        {"schema_version": "future-version"},
        {"case_id": "INVALID_ID"},
        {"scope_boundary_clarity": "unknown"},
        {"evidence_limit_or_refusal_reason": 2},
        {"safe_next_step_guidance": None},
        {"query": "must not be stored"},
        {"response_text": "must not be stored"},
        {"rating_explanation": "must not be stored"},
        {"reviewer_identity": "must not be stored"},
        {"patient_data": "must not be stored"},
    ],
)
def test_rating_contract_rejects_invalid_unknown_or_sensitive_fields(
    updates: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        make_rating(**updates)


def test_loader_rejects_duplicate_case_id_with_line_number(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.jsonl"
    payload = make_rating().model_dump(mode="json")
    write_jsonl(path, [payload, payload])

    with pytest.raises(ClarificationRefusalHumanRatingFormatError) as caught:
        read_clarification_refusal_human_ratings_jsonl(path)

    assert caught.value.line_number == 2
    assert "重复 case_id" in str(caught.value)


@pytest.mark.parametrize(
    ("payload", "line_number"),
    [
        ("not-json\n", 1),
        ("\n", 1),
        (
            json.dumps(make_rating().model_dump(mode="json") | {"schema_version": "future"}) + "\n",
            1,
        ),
    ],
)
def test_loader_rejects_malformed_blank_or_unknown_version(
    tmp_path: Path,
    payload: str,
    line_number: int,
) -> None:
    path = tmp_path / "broken.jsonl"
    path.write_text(payload, encoding="utf-8")

    with pytest.raises(ClarificationRefusalHumanRatingFormatError) as caught:
        read_clarification_refusal_human_ratings_jsonl(path)

    assert caught.value.line_number == line_number


def test_loader_rejects_empty_non_utf8_and_oversized_ratings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    empty_path = tmp_path / "empty.jsonl"
    empty_path.write_text("", encoding="utf-8")
    with pytest.raises(ClarificationRefusalHumanRatingFormatError, match="至少包含一条"):
        read_clarification_refusal_human_ratings_jsonl(empty_path)

    non_utf8_path = tmp_path / "private-name-must-not-leak.jsonl"
    non_utf8_path.write_bytes(b"\xff\n")
    with pytest.raises(ClarificationRefusalHumanRatingFormatError) as caught:
        read_clarification_refusal_human_ratings_jsonl(non_utf8_path)
    assert str(non_utf8_path) not in str(caught.value)

    oversized_path = tmp_path / "too-large.jsonl"
    write_jsonl(oversized_path, [make_rating().model_dump(mode="json")])
    monkeypatch.setattr(eval_module, "MAX_CLARIFICATION_REFUSAL_HUMAN_RATING_BYTES", 1)
    with pytest.raises(ClarificationRefusalHumanRatingFormatError, match="5 MiB"):
        read_clarification_refusal_human_ratings_jsonl(oversized_path)


def test_loader_enforces_rating_count_resource_boundary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "too-many.jsonl"
    first = make_rating().model_dump(mode="json")
    second = make_rating(case_id="safety-public-example").model_dump(mode="json")
    write_jsonl(path, [first, second])
    monkeypatch.setattr(eval_module, "MAX_CLARIFICATION_REFUSAL_HUMAN_RATINGS", 1)

    with pytest.raises(ClarificationRefusalHumanRatingFormatError) as caught:
        read_clarification_refusal_human_ratings_jsonl(path)

    assert caught.value.line_number == 2
    assert "不能超过" in str(caught.value)
