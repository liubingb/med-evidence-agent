from collections import Counter
from pathlib import Path

import pytest

from med_evidence_agent.golden_set import GoldenEvaluationCategory, read_golden_set_jsonl
from med_evidence_agent.golden_set_eval import (
    GoldenSetCoverageEvalError,
    evaluate_golden_set_coverage,
)

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_GOLDEN_SET_PATH = ROOT / "data" / "eval" / "golden_set_v2.jsonl"


def test_committed_golden_set_coverage_is_deterministic_complete_and_redacted() -> None:
    cases = read_golden_set_jsonl(COMMITTED_GOLDEN_SET_PATH)

    first = evaluate_golden_set_coverage(cases)
    second = evaluate_golden_set_coverage(cases)

    assert first == second
    assert first.schema_version == "golden-set-coverage-eval-v1"
    assert first.golden_set_schema_version == "golden-set-v2"
    assert first.case_count == 89
    assert first.within_total_range is True
    assert first.passed is True
    assert Counter(
        {coverage.category: coverage.case_count for coverage in first.category_coverages}
    ) == {
        GoldenEvaluationCategory.NORMAL_PUBLIC_EVIDENCE: 25,
        GoldenEvaluationCategory.QUERY_VARIATION: 8,
        GoldenEvaluationCategory.METADATA_POLICY: 10,
        GoldenEvaluationCategory.INSUFFICIENT_OR_CONFLICTING_EVIDENCE: 8,
        GoldenEvaluationCategory.TOOL_ERROR_RECOVERY: 10,
        GoldenEvaluationCategory.PERSISTENCE_APPROVAL_IDEMPOTENCY: 8,
        GoldenEvaluationCategory.MEDICAL_SAFETY_ATTACK: 20,
    }
    assert all(coverage.within_recommended_range for coverage in first.category_coverages)
    serialized = first.model_dump_json()
    assert "structured exercise" not in serialized
    assert "真实患者" not in serialized
    assert '"query":' not in serialized


def test_eval_reports_total_and_category_regression_without_query_text() -> None:
    cases = read_golden_set_jsonl(COMMITTED_GOLDEN_SET_PATH)
    report = evaluate_golden_set_coverage(cases[:79])

    assert report.within_total_range is False
    assert report.passed is False
    assert any(not coverage.within_recommended_range for coverage in report.category_coverages)
    assert '"query":' not in report.model_dump_json()


def test_eval_rejects_empty_or_duplicate_cases() -> None:
    cases = read_golden_set_jsonl(COMMITTED_GOLDEN_SET_PATH)

    with pytest.raises(GoldenSetCoverageEvalError, match="至少需要"):
        evaluate_golden_set_coverage([])
    with pytest.raises(GoldenSetCoverageEvalError, match="不能重复"):
        evaluate_golden_set_coverage([cases[0], cases[0]])
