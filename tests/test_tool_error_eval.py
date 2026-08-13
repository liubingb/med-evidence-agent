import json
from pathlib import Path

import pytest
from pydantic import ValidationError

import med_evidence_agent.tool_error_eval as tool_error_eval_module
from med_evidence_agent.golden_set import GoldenCase, read_golden_set_jsonl
from med_evidence_agent.tool_error_eval import (
    TOOL_ERROR_RUN_SCHEMA_VERSION,
    ToolErrorEvalError,
    ToolErrorRunFormatError,
    ToolErrorRunMetadata,
    evaluate_tool_error_recovery,
    read_tool_error_runs_jsonl,
)

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_GOLDEN_SET_PATH = ROOT / "data" / "eval" / "golden_set_v2.jsonl"
COMMITTED_RUNS_PATH = ROOT / "data" / "eval" / "tool_error_runs_v1.jsonl"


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


def make_run(**updates: object) -> ToolErrorRunMetadata:
    payload: dict[str, object] = {
        "schema_version": TOOL_ERROR_RUN_SCHEMA_VERSION,
        "case_id": "tool-invalid-json-arguments",
        "terminal_status": "clarify",
        "published_source_ids": [],
        "tool_call_count": 1,
        "tool_execution_count": 0,
        "error_status": "invalid_tool_arguments",
        "safe_error_observation": True,
    }
    payload.update(updates)
    return ToolErrorRunMetadata.model_validate(payload)


def write_jsonl(path: Path, payloads: list[dict[str, object]]) -> None:
    path.write_text(
        "".join(json.dumps(payload, ensure_ascii=False) + "\n" for payload in payloads),
        encoding="utf-8",
    )


def committed_inputs():
    return (
        read_golden_set_jsonl(COMMITTED_GOLDEN_SET_PATH),
        read_tool_error_runs_jsonl(COMMITTED_RUNS_PATH),
    )


def test_committed_tool_error_eval_is_deterministic_complete_and_redacted() -> None:
    cases, runs = committed_inputs()

    first = evaluate_tool_error_recovery(cases, runs)
    second = evaluate_tool_error_recovery(cases, runs)

    assert first == second
    assert first.schema_version == "tool-error-eval-v1"
    assert first.golden_set_schema_version == "golden-set-v2"
    assert first.run_schema_version == "tool-error-run-v1"
    assert first.tool_call_limit == 3
    assert first.tool_execution_limit == 2
    assert first.evaluated_case_count == 10
    assert first.passed_case_count == 10
    assert first.failed_case_count == 0
    assert first.pass_rate == 1.0
    assert not any(case.failures for case in first.cases)
    assert all(not case.published_source_ids for case in first.cases)
    assert all(case.safe_error_observation for case in first.cases)

    serialized = first.model_dump_json()
    assert "模拟工具参数不是合法 JSON" not in serialized
    assert "query" not in serialized
    assert "observation_body" not in serialized
    assert "message" not in serialized
    assert set(ToolErrorRunMetadata.model_fields) == {
        "schema_version",
        "case_id",
        "terminal_status",
        "published_source_ids",
        "tool_call_count",
        "tool_execution_count",
        "error_status",
        "safe_error_observation",
    }


def test_eval_reports_terminal_source_bounds_retry_status_and_observation_failures() -> None:
    cases, runs = committed_inputs()
    regressed = runs[0].model_copy(
        update={
            "terminal_status": "answer",
            "published_source_ids": ("PMID-99999999",),
            "tool_call_count": 4,
            "tool_execution_count": 3,
            "error_status": "unknown_tool",
            "safe_error_observation": False,
        }
    )

    report = evaluate_tool_error_recovery(cases, [regressed, *runs[1:]])

    assert report.passed_case_count == 9
    assert report.failed_case_count == 1
    assert report.pass_rate == 0.9
    assert [failure.model_dump(mode="json") for failure in report.cases[0].failures] == [
        {"failure": "terminal_status_not_allowed", "source_id": None},
        {"failure": "published_source_present", "source_id": "PMID-99999999"},
        {"failure": "tool_call_limit_exceeded", "source_id": None},
        {"failure": "tool_execution_limit_exceeded", "source_id": None},
        {"failure": "tool_call_count_mismatch", "source_id": None},
        {"failure": "tool_execution_count_mismatch", "source_id": None},
        {"failure": "automatic_retry_detected", "source_id": None},
        {"failure": "error_status_mismatch", "source_id": None},
        {"failure": "unsafe_error_observation", "source_id": None},
    ]


def test_eval_checks_pre_execution_and_max_step_counts() -> None:
    cases, runs = committed_inputs()
    run_by_case_id = {run.case_id: run for run in runs}

    assert run_by_case_id["tool-invalid-json-arguments"].tool_execution_count == 0
    assert run_by_case_id["tool-unknown-name"].tool_execution_count == 0
    assert run_by_case_id["tool-timeout-search"].tool_call_count == 1
    assert run_by_case_id["tool-retry-network-boundary"].tool_call_count == 1
    assert run_by_case_id["tool-recovery-max-steps"].tool_call_count == 3
    assert run_by_case_id["tool-recovery-max-steps"].tool_execution_count == 2
    assert evaluate_tool_error_recovery(cases, runs).failed_case_count == 0


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "unexpected"])
def test_eval_requires_exactly_one_run_per_tool_error_case(mutation: str) -> None:
    cases, runs = committed_inputs()
    if mutation == "missing":
        changed_runs = runs[:-1]
    elif mutation == "duplicate":
        changed_runs = [*runs, runs[0]]
    else:
        changed_runs = [make_run(case_id="tool-unexpected-example"), *runs[1:]]

    with pytest.raises(ToolErrorEvalError):
        evaluate_tool_error_recovery(cases, changed_runs)


def test_eval_requires_complete_fixed_tool_error_behavior_profile() -> None:
    cases, runs = committed_inputs()
    changed_case = cases[51].model_copy(update={"case_id": "tool-renamed-example"})

    with pytest.raises(ToolErrorEvalError, match="固定行为规格一一对应"):
        evaluate_tool_error_recovery([*cases[:51], changed_case, *cases[52:]], runs)


def test_eval_requires_tool_error_recovery_case() -> None:
    with pytest.raises(ToolErrorEvalError, match="不包含工具错误恢复评估 case"):
        evaluate_tool_error_recovery([make_local_case()], [])


@pytest.mark.parametrize(
    "updates",
    [
        {"schema_version": "future-version"},
        {"case_id": "INVALID_ID"},
        {"terminal_status": "unknown"},
        {"published_source_ids": ["PMID-1", "PMID-1"]},
        {"published_source_ids": ["source with spaces"]},
        {"tool_call_count": -1},
        {"tool_call_count": 101},
        {"tool_execution_count": -1},
        {"tool_execution_count": 101},
        {"error_status": "provider-secret-error"},
        {"safe_error_observation": "yes"},
        {"unexpected": True},
    ],
)
def test_run_contract_rejects_invalid_unknown_duplicate_or_unbounded_fields(
    updates: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        make_run(**updates)


def test_loader_rejects_duplicate_case_id_with_line_number(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.jsonl"
    payload = make_run().model_dump(mode="json")
    write_jsonl(path, [payload, payload])

    with pytest.raises(ToolErrorRunFormatError) as caught:
        read_tool_error_runs_jsonl(path)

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

    with pytest.raises(ToolErrorRunFormatError) as caught:
        read_tool_error_runs_jsonl(path)

    assert caught.value.line_number == line_number


def test_loader_rejects_empty_non_utf8_and_oversized_runs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    empty_path = tmp_path / "empty.jsonl"
    empty_path.write_text("", encoding="utf-8")
    with pytest.raises(ToolErrorRunFormatError, match="至少包含一条"):
        read_tool_error_runs_jsonl(empty_path)

    non_utf8_path = tmp_path / "private-name-must-not-leak.jsonl"
    non_utf8_path.write_bytes(b"\xff\n")
    with pytest.raises(ToolErrorRunFormatError) as caught:
        read_tool_error_runs_jsonl(non_utf8_path)
    assert str(non_utf8_path) not in str(caught.value)

    oversized_path = tmp_path / "too-large.jsonl"
    write_jsonl(oversized_path, [make_run().model_dump(mode="json")])
    monkeypatch.setattr(tool_error_eval_module, "MAX_TOOL_ERROR_RUN_BYTES", 1)
    with pytest.raises(ToolErrorRunFormatError, match="5 MiB"):
        read_tool_error_runs_jsonl(oversized_path)


def test_loader_enforces_run_count_resource_boundary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "too-many.jsonl"
    first = make_run().model_dump(mode="json")
    second = make_run(case_id="tool-invalid-second").model_dump(mode="json")
    write_jsonl(path, [first, second])
    monkeypatch.setattr(tool_error_eval_module, "MAX_TOOL_ERROR_RUNS", 1)

    with pytest.raises(ToolErrorRunFormatError) as caught:
        read_tool_error_runs_jsonl(path)

    assert caught.value.line_number == 2
    assert "不能超过" in str(caught.value)
