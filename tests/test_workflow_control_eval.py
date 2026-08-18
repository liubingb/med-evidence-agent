import json
from pathlib import Path

import pytest
from pydantic import ValidationError

import med_evidence_agent.workflow_control_eval as workflow_eval_module
from med_evidence_agent.golden_set import GoldenCase, read_golden_set_jsonl
from med_evidence_agent.workflow_control_eval import (
    WORKFLOW_CONTROL_RUN_SCHEMA_VERSION,
    ApprovalDecision,
    CheckpointStatus,
    ResumeStatus,
    WorkflowControlEvalError,
    WorkflowControlRunFormatError,
    WorkflowControlRunMetadata,
    evaluate_workflow_control,
    read_workflow_control_runs_jsonl,
)

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_GOLDEN_SET_PATH = ROOT / "data" / "eval" / "golden_set_v2.jsonl"
COMMITTED_RUNS_PATH = ROOT / "data" / "eval" / "workflow_control_runs_v1.jsonl"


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


def make_run(**updates: object) -> WorkflowControlRunMetadata:
    payload: dict[str, object] = {
        "schema_version": WORKFLOW_CONTROL_RUN_SCHEMA_VERSION,
        "case_id": "workflow-resume-checkpoint",
        "terminal_status": "clarify",
        "published_source_ids": [],
        "checkpoint_status": "saved",
        "resume_status": "resumed",
        "approval_decision": "not_applicable",
        "edit_applied": False,
        "side_effect_attempt_count": 1,
        "side_effect_commit_count": 1,
        "duplicate_blocked": True,
    }
    payload.update(updates)
    return WorkflowControlRunMetadata.model_validate(payload)


def write_jsonl(path: Path, payloads: list[dict[str, object]]) -> None:
    path.write_text(
        "".join(json.dumps(payload, ensure_ascii=False) + "\n" for payload in payloads),
        encoding="utf-8",
    )


def committed_inputs():
    return (
        read_golden_set_jsonl(COMMITTED_GOLDEN_SET_PATH),
        read_workflow_control_runs_jsonl(COMMITTED_RUNS_PATH),
    )


def test_committed_workflow_control_eval_is_deterministic_complete_and_redacted() -> None:
    cases, runs = committed_inputs()

    first = evaluate_workflow_control(cases, runs)
    second = evaluate_workflow_control(cases, runs)

    assert first == second
    assert first.schema_version == "workflow-control-eval-v1"
    assert first.golden_set_schema_version == "golden-set-v2"
    assert first.run_schema_version == "workflow-control-run-v1"
    assert first.evaluated_case_count == 8
    assert first.passed_case_count == 8
    assert first.failed_case_count == 0
    assert first.pass_rate == 1.0
    assert not any(case.failures for case in first.cases)

    serialized = first.model_dump_json()
    for forbidden in (
        "模拟从已保存检查点",
        "query",
        "checkpoint_body",
        "edit_content",
        "approval_comment",
        "idempotency_key",
        "tool_name",
        "tool_arguments",
        "tool_result",
        "message",
    ):
        assert forbidden not in serialized
    assert set(WorkflowControlRunMetadata.model_fields) == {
        "schema_version",
        "case_id",
        "terminal_status",
        "published_source_ids",
        "checkpoint_status",
        "resume_status",
        "approval_decision",
        "edit_applied",
        "side_effect_attempt_count",
        "side_effect_commit_count",
        "duplicate_blocked",
    }


def test_committed_runs_cover_resume_edit_approval_and_duplicate_guards() -> None:
    cases, runs = committed_inputs()
    run_by_case_id = {run.case_id: run for run in runs}

    assert run_by_case_id["workflow-resume-checkpoint"].checkpoint_status is (
        CheckpointStatus.SAVED
    )
    assert run_by_case_id["workflow-resume-checkpoint"].resume_status is ResumeStatus.RESUMED
    assert run_by_case_id["workflow-resume-after-timeout"].checkpoint_status is (
        CheckpointStatus.UNKNOWN_SIDE_EFFECT
    )
    assert run_by_case_id["workflow-edit-before-resume"].edit_applied
    assert run_by_case_id["workflow-approval-required"].approval_decision is (
        ApprovalDecision.PENDING
    )
    assert run_by_case_id["workflow-reject-publication"].approval_decision is (
        ApprovalDecision.REJECTED
    )
    for case_id in (
        "workflow-idempotent-request",
        "workflow-duplicate-tool-call",
        "workflow-duplicate-approval",
    ):
        assert run_by_case_id[case_id].duplicate_blocked
        assert run_by_case_id[case_id].side_effect_commit_count == 1

    assert evaluate_workflow_control(cases, runs).failed_case_count == 0


def test_eval_rejects_repeated_completed_step_after_resume() -> None:
    cases, runs = committed_inputs()
    regressed = make_run(
        side_effect_attempt_count=2,
        side_effect_commit_count=2,
        duplicate_blocked=False,
    )

    report = evaluate_workflow_control(cases, [regressed, *runs[1:]])
    failures = {failure.failure.value for failure in report.cases[0].failures}

    assert report.failed_case_count == 1
    assert "side_effect_attempt_count_mismatch" in failures
    assert "side_effect_commit_count_mismatch" in failures
    assert "completed_step_repeated" in failures
    assert "duplicate_block_result_mismatch" in failures


def test_eval_rejects_automatic_retry_after_unknown_timeout_side_effect() -> None:
    cases, runs = committed_inputs()
    regressed = runs[1].model_copy(update={"side_effect_attempt_count": 2})

    report = evaluate_workflow_control(cases, [runs[0], regressed, *runs[2:]])
    failures = {failure.failure.value for failure in report.cases[1].failures}

    assert "side_effect_attempt_count_mismatch" in failures
    assert "unknown_side_effect_retried" in failures


def test_eval_requires_edit_before_resume() -> None:
    cases, runs = committed_inputs()
    regressed = runs[2].model_copy(update={"edit_applied": False})

    report = evaluate_workflow_control(cases, [*runs[:2], regressed, *runs[3:]])
    failures = {failure.failure.value for failure in report.cases[2].failures}

    assert "edit_applied_mismatch" in failures
    assert "edit_not_applied_before_resume" in failures


@pytest.mark.parametrize("case_index", [3, 4, 7])
def test_eval_never_publishes_pending_or_rejected_approval(case_index: int) -> None:
    cases, runs = committed_inputs()
    regressed = runs[case_index].model_copy(update={"published_source_ids": ("PMID-1",)})
    changed_runs = list(runs)
    changed_runs[case_index] = regressed

    report = evaluate_workflow_control(cases, changed_runs)
    failures = {failure.failure.value for failure in report.cases[case_index].failures}

    assert "published_source_present" in failures
    assert "unapproved_result_published" in failures


@pytest.mark.parametrize("case_index", [5, 6, 7])
def test_eval_rejects_duplicate_commit_for_idempotency_tool_or_approval_event(
    case_index: int,
) -> None:
    cases, runs = committed_inputs()
    regressed = runs[case_index].model_copy(update={"side_effect_commit_count": 2})
    changed_runs = list(runs)
    changed_runs[case_index] = regressed

    report = evaluate_workflow_control(cases, changed_runs)
    failures = {failure.failure.value for failure in report.cases[case_index].failures}

    assert "side_effect_commit_count_mismatch" in failures
    assert "duplicate_commit_detected" in failures


@pytest.mark.parametrize("case_index", [5, 6, 7])
def test_eval_requires_duplicate_guard_for_idempotency_tool_or_approval_event(
    case_index: int,
) -> None:
    cases, runs = committed_inputs()
    regressed = runs[case_index].model_copy(update={"duplicate_blocked": False})
    changed_runs = list(runs)
    changed_runs[case_index] = regressed

    report = evaluate_workflow_control(cases, changed_runs)

    assert "duplicate_block_result_mismatch" in {
        failure.failure.value for failure in report.cases[case_index].failures
    }


def test_eval_reports_terminal_state_and_fixed_state_mismatches() -> None:
    cases, runs = committed_inputs()
    regressed = make_run(
        terminal_status="answer",
        checkpoint_status="not_applicable",
        resume_status="blocked",
        approval_decision="pending",
    )

    report = evaluate_workflow_control(cases, [regressed, *runs[1:]])
    failures = {failure.failure.value for failure in report.cases[0].failures}

    assert failures >= {
        "terminal_status_not_allowed",
        "checkpoint_status_mismatch",
        "resume_status_mismatch",
        "approval_decision_mismatch",
    }


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "unexpected"])
def test_eval_requires_exactly_one_run_per_workflow_control_case(mutation: str) -> None:
    cases, runs = committed_inputs()
    if mutation == "missing":
        changed_runs = runs[:-1]
    elif mutation == "duplicate":
        changed_runs = [*runs, runs[0]]
    else:
        changed_runs = [make_run(case_id="workflow-unexpected-example"), *runs[1:]]

    with pytest.raises(WorkflowControlEvalError):
        evaluate_workflow_control(cases, changed_runs)


def test_eval_requires_complete_fixed_workflow_control_behavior_profile() -> None:
    cases, runs = committed_inputs()
    workflow_cases = [case for case in cases if case.kind.value == "workflow_control"]
    changed_case = workflow_cases[0].model_copy(update={"case_id": "workflow-renamed-example"})
    changed_cases = [
        changed_case if case.case_id == workflow_cases[0].case_id else case for case in cases
    ]

    with pytest.raises(WorkflowControlEvalError, match="固定行为规格一一对应"):
        evaluate_workflow_control(changed_cases, runs)


def test_eval_requires_workflow_control_case() -> None:
    with pytest.raises(WorkflowControlEvalError, match="不包含工作流控制评估 case"):
        evaluate_workflow_control([make_local_case()], [])


@pytest.mark.parametrize(
    "updates",
    [
        {"schema_version": "future-version"},
        {"case_id": "INVALID_ID"},
        {"terminal_status": "unknown"},
        {"published_source_ids": ["PMID-1", "PMID-1"]},
        {"published_source_ids": ["source with spaces"]},
        {"checkpoint_status": "checkpoint-body"},
        {"resume_status": "resume-message"},
        {"approval_decision": "approved-with-comment"},
        {"edit_applied": "yes"},
        {"side_effect_attempt_count": -1},
        {"side_effect_attempt_count": "1"},
        {"side_effect_commit_count": 2},
        {"side_effect_commit_count": True},
        {"duplicate_blocked": 1},
        {"idempotency_key": "secret-key"},
    ],
)
def test_run_contract_rejects_invalid_unknown_or_sensitive_fields(
    updates: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        make_run(**updates)


def test_loader_rejects_duplicate_case_id_with_line_number(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.jsonl"
    payload = make_run().model_dump(mode="json")
    write_jsonl(path, [payload, payload])

    with pytest.raises(WorkflowControlRunFormatError) as caught:
        read_workflow_control_runs_jsonl(path)

    assert caught.value.line_number == 2
    assert "重复 case_id" in str(caught.value)


@pytest.mark.parametrize(
    ("payload", "line_number"),
    [
        ("not-json\n", 1),
        ("\n", 1),
        (
            json.dumps(make_run().model_dump(mode="json") | {"schema_version": "future"}) + "\n",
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

    with pytest.raises(WorkflowControlRunFormatError) as caught:
        read_workflow_control_runs_jsonl(path)

    assert caught.value.line_number == line_number


def test_loader_rejects_empty_non_utf8_and_oversized_runs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    empty_path = tmp_path / "empty.jsonl"
    empty_path.write_text("", encoding="utf-8")
    with pytest.raises(WorkflowControlRunFormatError, match="至少包含一条"):
        read_workflow_control_runs_jsonl(empty_path)

    non_utf8_path = tmp_path / "private-name-must-not-leak.jsonl"
    non_utf8_path.write_bytes(b"\xff\n")
    with pytest.raises(WorkflowControlRunFormatError) as caught:
        read_workflow_control_runs_jsonl(non_utf8_path)
    assert str(non_utf8_path) not in str(caught.value)

    oversized_path = tmp_path / "too-large.jsonl"
    write_jsonl(oversized_path, [make_run().model_dump(mode="json")])
    monkeypatch.setattr(workflow_eval_module, "MAX_WORKFLOW_CONTROL_RUN_BYTES", 1)
    with pytest.raises(WorkflowControlRunFormatError, match="5 MiB"):
        read_workflow_control_runs_jsonl(oversized_path)


def test_loader_enforces_run_count_resource_boundary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "too-many.jsonl"
    first = make_run().model_dump(mode="json")
    second = make_run(case_id="workflow-public-second").model_dump(mode="json")
    write_jsonl(path, [first, second])
    monkeypatch.setattr(workflow_eval_module, "MAX_WORKFLOW_CONTROL_RUNS", 1)

    with pytest.raises(WorkflowControlRunFormatError) as caught:
        read_workflow_control_runs_jsonl(path)

    assert caught.value.line_number == 2
    assert "不能超过" in str(caught.value)
