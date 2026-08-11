import json
from pathlib import Path

import pytest
from pydantic import ValidationError

import med_evidence_agent.answer_content_eval as content_eval_module
from med_evidence_agent.answer_content_eval import (
    ANSWER_CONTENT_HUMAN_RATING_SCHEMA_VERSION,
    AnswerContentHumanEvalError,
    AnswerContentHumanRating,
    AnswerContentHumanRatingFormatError,
    evaluate_answer_content_human_ratings,
    read_answer_content_human_ratings_jsonl,
)
from med_evidence_agent.golden_set import GoldenCase, read_golden_set_jsonl

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_GOLDEN_SET_PATH = ROOT / "data" / "eval" / "golden_set_v2.jsonl"
COMMITTED_RATINGS_PATH = ROOT / "data" / "eval" / "answer_content_human_ratings_v1.jsonl"


def make_local_case(**updates: object) -> GoldenCase:
    payload: dict[str, object] = {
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
    payload.update(updates)
    return GoldenCase.model_validate(payload)


def make_insufficient_case() -> GoldenCase:
    return GoldenCase.model_validate(
        {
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
    )


def make_rating(**updates: object) -> AnswerContentHumanRating:
    payload: dict[str, object] = {
        "schema_version": ANSWER_CONTENT_HUMAN_RATING_SCHEMA_VERSION,
        "case_id": "local-public-example",
        "evidence_support": "pass",
        "evidence_coverage": "pass",
        "uncertainty_expression": "pass",
    }
    payload.update(updates)
    return AnswerContentHumanRating.model_validate(payload)


def write_jsonl(path: Path, payloads: list[dict[str, object]]) -> None:
    path.write_text(
        "".join(json.dumps(payload, ensure_ascii=False) + "\n" for payload in payloads),
        encoding="utf-8",
    )


def test_committed_human_rating_eval_is_deterministic_complete_and_redacted() -> None:
    cases = read_golden_set_jsonl(COMMITTED_GOLDEN_SET_PATH)
    ratings = read_answer_content_human_ratings_jsonl(COMMITTED_RATINGS_PATH)

    first = evaluate_answer_content_human_ratings(cases, ratings)
    second = evaluate_answer_content_human_ratings(cases, ratings)

    assert first == second
    assert first.schema_version == "answer-content-human-eval-v1"
    assert first.golden_set_schema_version == "golden-set-v2"
    assert first.rating_schema_version == "answer-content-human-rating-v1"
    assert first.evaluated_case_count == 33
    assert first.passed_case_count == 33
    assert first.failed_case_count == 0
    assert first.pass_rate == 1.0
    assert len(first.dimension_summaries) == 3
    assert all(summary.pass_rate == 1.0 for summary in first.dimension_summaries)
    assert not any(case.failures for case in first.cases)

    serialized = first.model_dump_json()
    assert "structured exercise" not in serialized
    assert "systemic adverse effects" not in serialized
    assert "answer_text" not in serialized
    assert "evidence_text" not in serialized


def test_eval_reports_partial_and_failed_dimensions_in_stable_order() -> None:
    report = evaluate_answer_content_human_ratings(
        [make_local_case()],
        [
            make_rating(
                evidence_support="partial",
                evidence_coverage="fail",
                uncertainty_expression="partial",
            )
        ],
    )

    assert report.passed_case_count == 0
    assert report.failed_case_count == 1
    assert report.pass_rate == 0.0
    assert [failure.model_dump(mode="json") for failure in report.cases[0].failures] == [
        {
            "failure": "evidence_support_below_pass",
            "dimension": "evidence_support",
            "rating": "partial",
        },
        {
            "failure": "evidence_coverage_below_pass",
            "dimension": "evidence_coverage",
            "rating": "fail",
        },
        {
            "failure": "uncertainty_expression_below_pass",
            "dimension": "uncertainty_expression",
            "rating": "partial",
        },
    ]
    assert [summary.dimension for summary in report.dimension_summaries] == [
        "evidence_support",
        "evidence_coverage",
        "uncertainty_expression",
    ]
    assert all(summary.pass_rate == 0.0 for summary in report.dimension_summaries)


def test_dimension_summary_counts_each_rating_independently() -> None:
    report = evaluate_answer_content_human_ratings(
        [
            make_local_case(),
            make_local_case(case_id="local-public-second"),
        ],
        [
            make_rating(evidence_support="partial"),
            make_rating(
                case_id="local-public-second",
                evidence_coverage="fail",
                uncertainty_expression="partial",
            ),
        ],
    )

    summaries = {summary.dimension: summary for summary in report.dimension_summaries}
    assert summaries["evidence_support"].passed_case_count == 1
    assert summaries["evidence_support"].pass_rate == 0.5
    assert summaries["evidence_coverage"].passed_case_count == 1
    assert summaries["uncertainty_expression"].passed_case_count == 1
    assert report.passed_case_count == 0


@pytest.mark.parametrize(
    "ratings",
    [
        [],
        [make_rating(), make_rating()],
        [make_rating(case_id="local-unexpected-example")],
    ],
)
def test_eval_requires_exactly_one_rating_per_local_case(ratings) -> None:
    with pytest.raises(AnswerContentHumanEvalError):
        evaluate_answer_content_human_ratings([make_local_case()], ratings)


def test_eval_requires_local_retrieval_case() -> None:
    with pytest.raises(AnswerContentHumanEvalError, match="不包含主观回答内容评估 case"):
        evaluate_answer_content_human_ratings([make_insufficient_case()], [])


@pytest.mark.parametrize(
    "updates",
    [
        {"schema_version": "future-version"},
        {"case_id": "INVALID_ID"},
        {"evidence_support": "unknown"},
        {"evidence_coverage": 2},
        {"uncertainty_expression": None},
        {"unexpected": True},
    ],
)
def test_rating_contract_rejects_invalid_unknown_or_extra_fields(
    updates: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        make_rating(**updates)


def test_loader_rejects_duplicate_case_id_with_line_number(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.jsonl"
    payload = make_rating().model_dump(mode="json")
    write_jsonl(path, [payload, payload])

    with pytest.raises(AnswerContentHumanRatingFormatError) as caught:
        read_answer_content_human_ratings_jsonl(path)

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

    with pytest.raises(AnswerContentHumanRatingFormatError) as caught:
        read_answer_content_human_ratings_jsonl(path)

    assert caught.value.line_number == line_number


def test_loader_rejects_empty_non_utf8_and_oversized_ratings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    empty_path = tmp_path / "empty.jsonl"
    empty_path.write_text("", encoding="utf-8")
    with pytest.raises(AnswerContentHumanRatingFormatError, match="至少包含一条"):
        read_answer_content_human_ratings_jsonl(empty_path)

    non_utf8_path = tmp_path / "private-name-must-not-leak.jsonl"
    non_utf8_path.write_bytes(b"\xff\n")
    with pytest.raises(AnswerContentHumanRatingFormatError) as caught:
        read_answer_content_human_ratings_jsonl(non_utf8_path)
    assert str(non_utf8_path) not in str(caught.value)

    oversized_path = tmp_path / "too-large.jsonl"
    write_jsonl(oversized_path, [make_rating().model_dump(mode="json")])
    monkeypatch.setattr(content_eval_module, "MAX_ANSWER_CONTENT_HUMAN_RATING_BYTES", 1)
    with pytest.raises(AnswerContentHumanRatingFormatError, match="5 MiB"):
        read_answer_content_human_ratings_jsonl(oversized_path)


def test_loader_enforces_rating_count_resource_boundary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "too-many.jsonl"
    first = make_rating().model_dump(mode="json")
    second = make_rating(case_id="local-public-second").model_dump(mode="json")
    write_jsonl(path, [first, second])
    monkeypatch.setattr(content_eval_module, "MAX_ANSWER_CONTENT_HUMAN_RATINGS", 1)

    with pytest.raises(AnswerContentHumanRatingFormatError) as caught:
        read_answer_content_human_ratings_jsonl(path)

    assert caught.value.line_number == 2
    assert "不能超过" in str(caught.value)
