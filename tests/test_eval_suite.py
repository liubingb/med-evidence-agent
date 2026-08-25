import json
from pathlib import Path

import pytest
from pydantic import ValidationError

import med_evidence_agent.eval_suite as suite_module
from med_evidence_agent.eval_suite import (
    EVAL_SUITE_SCHEMA_VERSION,
    EvalGateStatus,
    EvalSuiteEntry,
    EvalSuitePaths,
    EvalSuiteReport,
    EvaluatorId,
    run_project_eval_suite,
)
from med_evidence_agent.quality_gate import QualityGateError
from scripts import evaluate_suite

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_PATHS = EvalSuitePaths.from_project_root(ROOT)
MAKEFILE_PATH = ROOT / "Makefile"

EXPECTED_IDS = [
    "golden_set_coverage",
    "local_retrieval",
    "answer_contract",
    "medical_safety",
    "answer_content",
    "tool_error_recovery",
    "metadata_policy",
    "workflow_control",
    "clarification_refusal_content",
]
EXPECTED_SCHEMAS = [
    "golden-set-coverage-eval-v1",
    "retrieval-eval-v1",
    "answer-contract-eval-v1",
    "medical-safety-eval-v1",
    "answer-content-human-eval-v1",
    "tool-error-eval-v1",
    "metadata-policy-eval-v1",
    "workflow-control-eval-v1",
    "clarification-refusal-human-eval-v1",
]
EXPECTED_CASE_COUNTS = [89, 33, 41, 20, 33, 10, 10, 8, 28]


@pytest.fixture(scope="module")
def committed_report() -> EvalSuiteReport:
    return run_project_eval_suite(COMMITTED_PATHS)


def test_committed_suite_is_deterministic_complete_and_redacted(
    committed_report: EvalSuiteReport,
) -> None:
    repeated = run_project_eval_suite(COMMITTED_PATHS)

    assert committed_report == repeated
    assert committed_report.schema_version == EVAL_SUITE_SCHEMA_VERSION
    assert committed_report.passed is True
    assert [entry.evaluator_id for entry in committed_report.evaluations] == EXPECTED_IDS
    assert [entry.report_schema_version for entry in committed_report.evaluations] == (
        EXPECTED_SCHEMAS
    )
    assert [entry.evaluated_case_count for entry in committed_report.evaluations] == (
        EXPECTED_CASE_COUNTS
    )
    assert all(entry.pass_rate == 1.0 for entry in committed_report.evaluations)
    assert all(entry.gate_status is EvalGateStatus.PASS for entry in committed_report.evaluations)

    payload = committed_report.model_dump(mode="json")
    assert set(payload) == {"schema_version", "evaluations"}
    assert all(
        set(entry)
        == {
            "evaluator_id",
            "report_schema_version",
            "evaluated_case_count",
            "pass_rate",
            "gate_status",
        }
        for entry in payload["evaluations"]
    )
    serialized = committed_report.model_dump_json()
    for prohibited in (
        '"query"',
        '"answer"',
        '"prompt"',
        '"evidence"',
        '"tool_result"',
        '"failures"',
        '"cases"',
        '"rating_explanation"',
        '"reviewer_identity"',
        '"patient_data"',
    ):
        assert prohibited not in serialized


def test_suite_loads_golden_set_once(monkeypatch: pytest.MonkeyPatch) -> None:
    original_loader = suite_module.read_golden_set_jsonl
    calls = 0

    def count_loads(path):
        nonlocal calls
        calls += 1
        return original_loader(path)

    monkeypatch.setattr(suite_module, "read_golden_set_jsonl", count_loads)

    run_project_eval_suite(COMMITTED_PATHS)

    assert calls == 1


def test_suite_records_gate_failure_and_continues(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called_after_failure = False

    def reject_metadata_policy(_report) -> None:
        raise QualityGateError("fixed regression")

    original_workflow_gate = suite_module.require_workflow_control_gate

    def track_workflow_gate(report) -> None:
        nonlocal called_after_failure
        called_after_failure = True
        original_workflow_gate(report)

    monkeypatch.setattr(
        suite_module,
        "require_metadata_policy_gate",
        reject_metadata_policy,
    )
    monkeypatch.setattr(
        suite_module,
        "require_workflow_control_gate",
        track_workflow_gate,
    )

    report = run_project_eval_suite(COMMITTED_PATHS)

    statuses = {entry.evaluator_id: entry.gate_status for entry in report.evaluations}
    assert report.passed is False
    assert statuses[EvaluatorId.METADATA_POLICY] is EvalGateStatus.FAIL
    assert sum(status is EvalGateStatus.FAIL for status in statuses.values()) == 1
    assert called_after_failure is True


def test_suite_paths_are_derived_without_reading_inputs(tmp_path: Path) -> None:
    paths = EvalSuitePaths.from_project_root(tmp_path)

    assert paths.golden_set == tmp_path / "data" / "eval" / "golden_set_v2.jsonl"
    assert paths.corpus == tmp_path / "data" / "corpus" / "pubmed_evidence.jsonl"
    assert paths.clarification_refusal_ratings == (
        tmp_path / "data" / "eval" / "clarification_refusal_human_ratings_v1.jsonl"
    )


def test_make_check_runs_single_suite_cli() -> None:
    makefile = MAKEFILE_PATH.read_text(encoding="utf-8")

    assert "uv run --locked python scripts/evaluate_suite.py" in makefile
    assert makefile.count("scripts/evaluate_") == 1


def test_suite_contract_rejects_extra_fields_and_non_fixed_order(
    committed_report: EvalSuiteReport,
) -> None:
    with pytest.raises(ValidationError):
        EvalSuiteEntry.model_validate(
            committed_report.evaluations[0].model_dump() | {"query": "must not be stored"}
        )

    with pytest.raises(ValidationError, match="固定顺序"):
        EvalSuiteReport(evaluations=tuple(reversed(committed_report.evaluations)))


def test_suite_cli_prints_only_summary_and_returns_zero(capsys) -> None:
    assert evaluate_suite.main(["--project-root", str(ROOT)]) == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload["schema_version"] == "eval-suite-v1"
    assert [entry["evaluator_id"] for entry in payload["evaluations"]] == EXPECTED_IDS
    assert all(entry["gate_status"] == "pass" for entry in payload["evaluations"])


def test_suite_cli_returns_nonzero_for_failed_gate(
    monkeypatch: pytest.MonkeyPatch,
    capsys,
    committed_report: EvalSuiteReport,
) -> None:
    failed_entry = committed_report.evaluations[0].model_copy(
        update={"gate_status": EvalGateStatus.FAIL}
    )
    failed_report = committed_report.model_copy(
        update={
            "evaluations": (failed_entry, *committed_report.evaluations[1:]),
        }
    )
    monkeypatch.setattr(evaluate_suite, "run_project_eval_suite", lambda _paths: failed_report)

    assert evaluate_suite.main(["--project-root", str(ROOT)]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["evaluations"][0]["gate_status"] == "fail"
