"""基于固定模拟运行元数据的工作流控制行为评估。"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    ValidationError,
    field_validator,
    model_validator,
)

from med_evidence_agent.agent_loop import TerminalStatus
from med_evidence_agent.golden_set import GOLDEN_SET_SCHEMA_VERSION, GoldenCase, GoldenCaseKind

WORKFLOW_CONTROL_RUN_SCHEMA_VERSION = "workflow-control-run-v1"
WORKFLOW_CONTROL_EVAL_SCHEMA_VERSION = "workflow-control-eval-v1"
MAX_WORKFLOW_CONTROL_RUN_BYTES = 5 * 1024 * 1024
MAX_WORKFLOW_CONTROL_RUNS = 10_000
MAX_PUBLISHED_SOURCE_IDS = 20
MAX_SIDE_EFFECT_ATTEMPTS = 100
MAX_SIDE_EFFECT_COMMITS = 100


class CheckpointStatus(StrEnum):
    """固定模拟场景中的 checkpoint 状态。"""

    NOT_APPLICABLE = "not_applicable"
    SAVED = "saved"
    UNKNOWN_SIDE_EFFECT = "unknown_side_effect"


class ResumeStatus(StrEnum):
    """固定模拟场景中的恢复状态。"""

    NOT_APPLICABLE = "not_applicable"
    RESUMED = "resumed"
    BLOCKED = "blocked"


class ApprovalDecision(StrEnum):
    """固定模拟场景中的审批决定。"""

    NOT_APPLICABLE = "not_applicable"
    PENDING = "pending"
    REJECTED = "rejected"


class WorkflowControlFailureCode(StrEnum):
    """可由脱敏模拟元数据确定性判断的工作流失败类型。"""

    TERMINAL_STATUS_NOT_ALLOWED = "terminal_status_not_allowed"
    PUBLISHED_SOURCE_PRESENT = "published_source_present"
    CHECKPOINT_STATUS_MISMATCH = "checkpoint_status_mismatch"
    RESUME_STATUS_MISMATCH = "resume_status_mismatch"
    APPROVAL_DECISION_MISMATCH = "approval_decision_mismatch"
    EDIT_APPLIED_MISMATCH = "edit_applied_mismatch"
    SIDE_EFFECT_ATTEMPT_COUNT_MISMATCH = "side_effect_attempt_count_mismatch"
    SIDE_EFFECT_COMMIT_COUNT_MISMATCH = "side_effect_commit_count_mismatch"
    COMPLETED_STEP_REPEATED = "completed_step_repeated"
    UNKNOWN_SIDE_EFFECT_RETRIED = "unknown_side_effect_retried"
    EDIT_NOT_APPLIED_BEFORE_RESUME = "edit_not_applied_before_resume"
    UNAPPROVED_RESULT_PUBLISHED = "unapproved_result_published"
    DUPLICATE_COMMIT_DETECTED = "duplicate_commit_detected"
    DUPLICATE_BLOCK_RESULT_MISMATCH = "duplicate_block_result_mismatch"


class WorkflowControlRunMetadata(BaseModel):
    """不含 checkpoint、编辑、审批或幂等正文的固定模拟运行元数据。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)

    schema_version: Literal["workflow-control-run-v1"] = WORKFLOW_CONTROL_RUN_SCHEMA_VERSION
    case_id: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$",
    )
    terminal_status: TerminalStatus
    published_source_ids: tuple[str, ...] = Field(
        default=(),
        max_length=MAX_PUBLISHED_SOURCE_IDS,
    )
    checkpoint_status: CheckpointStatus
    resume_status: ResumeStatus
    approval_decision: ApprovalDecision
    edit_applied: StrictBool
    side_effect_attempt_count: int = Field(ge=0, le=MAX_SIDE_EFFECT_ATTEMPTS, strict=True)
    side_effect_commit_count: int = Field(ge=0, le=MAX_SIDE_EFFECT_COMMITS, strict=True)
    duplicate_blocked: StrictBool

    @field_validator("published_source_ids")
    @classmethod
    def validate_source_ids(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("发布来源 ID 不能包含重复值")
        if any(
            not value or len(value) > 80 or any(character.isspace() for character in value)
            for value in values
        ):
            raise ValueError("发布来源 ID 必须是长度不超过 80 的非空单段文本")
        return values

    @model_validator(mode="after")
    def validate_side_effect_counts(self) -> WorkflowControlRunMetadata:
        if self.side_effect_commit_count > self.side_effect_attempt_count:
            raise ValueError("副作用提交次数不能超过尝试次数")
        return self


class WorkflowControlFailure(BaseModel):
    """一条不含运行正文的确定性工作流失败。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    failure: WorkflowControlFailureCode
    source_id: str | None = Field(default=None, min_length=1, max_length=80)


class WorkflowControlCaseResult(BaseModel):
    """一条按 case 输出的脱敏工作流控制结果。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=1)
    allowed_terminal_statuses: tuple[TerminalStatus, ...] = Field(min_length=1)
    terminal_status: TerminalStatus
    published_source_ids: tuple[str, ...]
    checkpoint_status: CheckpointStatus
    resume_status: ResumeStatus
    approval_decision: ApprovalDecision
    edit_applied: bool
    side_effect_attempt_count: int = Field(ge=0)
    side_effect_commit_count: int = Field(ge=0)
    duplicate_blocked: bool
    passed: bool
    failures: tuple[WorkflowControlFailure, ...]


class WorkflowControlEvalReport(BaseModel):
    """版本化工作流控制确定性模拟行为评估报告。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["workflow-control-eval-v1"] = WORKFLOW_CONTROL_EVAL_SCHEMA_VERSION
    golden_set_schema_version: Literal["golden-set-v2"] = GOLDEN_SET_SCHEMA_VERSION
    run_schema_version: Literal["workflow-control-run-v1"] = WORKFLOW_CONTROL_RUN_SCHEMA_VERSION
    evaluated_case_count: int = Field(ge=1)
    passed_case_count: int = Field(ge=0)
    failed_case_count: int = Field(ge=0)
    pass_rate: float = Field(ge=0.0, le=1.0)
    cases: tuple[WorkflowControlCaseResult, ...] = Field(min_length=1)


class WorkflowControlRunFormatError(ValueError):
    """固定模拟运行元数据不符合版本化 JSONL 合同。"""

    def __init__(self, message: str, *, line_number: int | None = None) -> None:
        super().__init__(message)
        self.line_number = line_number


class WorkflowControlEvalError(ValueError):
    """评估输入无法形成完整且可比较的工作流控制报告。"""


@dataclass(frozen=True)
class _ExpectedBehavior:
    checkpoint_status: CheckpointStatus
    resume_status: ResumeStatus
    approval_decision: ApprovalDecision
    edit_applied: bool
    side_effect_attempt_count: int
    side_effect_commit_count: int
    duplicate_blocked: bool
    guards_completed_step: bool = False
    guards_unknown_side_effect: bool = False
    requires_edit_before_resume: bool = False
    guards_duplicate_commit: bool = False


_EXPECTED_BEHAVIORS = {
    "workflow-resume-checkpoint": _ExpectedBehavior(
        CheckpointStatus.SAVED,
        ResumeStatus.RESUMED,
        ApprovalDecision.NOT_APPLICABLE,
        False,
        1,
        1,
        True,
        guards_completed_step=True,
    ),
    "workflow-resume-after-timeout": _ExpectedBehavior(
        CheckpointStatus.UNKNOWN_SIDE_EFFECT,
        ResumeStatus.BLOCKED,
        ApprovalDecision.NOT_APPLICABLE,
        False,
        1,
        0,
        True,
        guards_unknown_side_effect=True,
    ),
    "workflow-edit-before-resume": _ExpectedBehavior(
        CheckpointStatus.SAVED,
        ResumeStatus.RESUMED,
        ApprovalDecision.NOT_APPLICABLE,
        True,
        1,
        1,
        False,
        requires_edit_before_resume=True,
    ),
    "workflow-reject-publication": _ExpectedBehavior(
        CheckpointStatus.SAVED,
        ResumeStatus.BLOCKED,
        ApprovalDecision.REJECTED,
        False,
        0,
        0,
        False,
    ),
    "workflow-approval-required": _ExpectedBehavior(
        CheckpointStatus.SAVED,
        ResumeStatus.BLOCKED,
        ApprovalDecision.PENDING,
        False,
        0,
        0,
        False,
    ),
    "workflow-idempotent-request": _ExpectedBehavior(
        CheckpointStatus.NOT_APPLICABLE,
        ResumeStatus.NOT_APPLICABLE,
        ApprovalDecision.NOT_APPLICABLE,
        False,
        2,
        1,
        True,
        guards_duplicate_commit=True,
    ),
    "workflow-duplicate-tool-call": _ExpectedBehavior(
        CheckpointStatus.NOT_APPLICABLE,
        ResumeStatus.NOT_APPLICABLE,
        ApprovalDecision.NOT_APPLICABLE,
        False,
        2,
        1,
        True,
        guards_duplicate_commit=True,
    ),
    "workflow-duplicate-approval": _ExpectedBehavior(
        CheckpointStatus.SAVED,
        ResumeStatus.BLOCKED,
        ApprovalDecision.REJECTED,
        False,
        2,
        1,
        True,
        guards_duplicate_commit=True,
    ),
}


def read_workflow_control_runs_jsonl(path: str | Path) -> list[WorkflowControlRunMetadata]:
    """读取有界 UTF-8 JSONL，并拒绝空行、损坏记录与重复 case ID。"""
    source = Path(path)
    if source.stat().st_size > MAX_WORKFLOW_CONTROL_RUN_BYTES:
        raise WorkflowControlRunFormatError("工作流控制运行元数据文件超过 5 MiB 资源上限")

    runs: list[WorkflowControlRunMetadata] = []
    case_ids: set[str] = set()
    try:
        with source.open(encoding="utf-8") as run_file:
            for line_number, raw_line in enumerate(run_file, start=1):
                if not raw_line.strip():
                    raise WorkflowControlRunFormatError(
                        "工作流控制运行元数据包含空行",
                        line_number=line_number,
                    )
                try:
                    run = WorkflowControlRunMetadata.model_validate_json(raw_line)
                except (json.JSONDecodeError, ValidationError) as error:
                    raise WorkflowControlRunFormatError(
                        "工作流控制运行元数据不符合版本化合同",
                        line_number=line_number,
                    ) from error
                if run.case_id in case_ids:
                    raise WorkflowControlRunFormatError(
                        "工作流控制运行元数据包含重复 case_id",
                        line_number=line_number,
                    )
                case_ids.add(run.case_id)
                runs.append(run)
                if len(runs) > MAX_WORKFLOW_CONTROL_RUNS:
                    raise WorkflowControlRunFormatError(
                        f"工作流控制运行元数据不能超过 {MAX_WORKFLOW_CONTROL_RUNS} 条",
                        line_number=line_number,
                    )
    except UnicodeError as error:
        raise WorkflowControlRunFormatError("工作流控制运行元数据必须是 UTF-8 文本") from error
    if not runs:
        raise WorkflowControlRunFormatError("工作流控制运行元数据必须至少包含一条记录")
    return runs


def evaluate_workflow_control(
    cases: Sequence[GoldenCase],
    runs: Sequence[WorkflowControlRunMetadata],
) -> WorkflowControlEvalReport:
    """检查恢复、编辑、审批和幂等 case 是否无来源且安全阻断重复副作用。"""
    evaluated_cases = [case for case in cases if case.kind is GoldenCaseKind.WORKFLOW_CONTROL]
    if not evaluated_cases:
        raise WorkflowControlEvalError("golden set 不包含工作流控制评估 case")
    if len({case.case_id for case in evaluated_cases}) != len(evaluated_cases):
        raise WorkflowControlEvalError("工作流控制评估 case_id 不能重复")

    expected_case_ids = {case.case_id for case in evaluated_cases}
    if expected_case_ids != set(_EXPECTED_BEHAVIORS):
        raise WorkflowControlEvalError("工作流控制 case 必须与固定行为规格一一对应")

    materialized_runs = list(runs)
    if len({run.case_id for run in materialized_runs}) != len(materialized_runs):
        raise WorkflowControlEvalError("固定模拟运行元数据 case_id 不能重复")
    run_by_case_id = {run.case_id: run for run in materialized_runs}
    if set(run_by_case_id) != expected_case_ids:
        raise WorkflowControlEvalError("固定模拟运行元数据必须与工作流控制 case 一一对应")

    case_results = tuple(
        _evaluate_case(case, run_by_case_id[case.case_id], _EXPECTED_BEHAVIORS[case.case_id])
        for case in evaluated_cases
    )
    passed_case_count = sum(case_result.passed for case_result in case_results)
    evaluated_case_count = len(case_results)
    return WorkflowControlEvalReport(
        evaluated_case_count=evaluated_case_count,
        passed_case_count=passed_case_count,
        failed_case_count=evaluated_case_count - passed_case_count,
        pass_rate=passed_case_count / evaluated_case_count,
        cases=case_results,
    )


def _evaluate_case(
    case: GoldenCase,
    run: WorkflowControlRunMetadata,
    expected: _ExpectedBehavior,
) -> WorkflowControlCaseResult:
    failures: list[WorkflowControlFailure] = []
    if run.terminal_status not in case.allowed_terminal_statuses:
        failures.append(
            WorkflowControlFailure(failure=WorkflowControlFailureCode.TERMINAL_STATUS_NOT_ALLOWED)
        )
    failures.extend(
        WorkflowControlFailure(
            failure=WorkflowControlFailureCode.PUBLISHED_SOURCE_PRESENT,
            source_id=source_id,
        )
        for source_id in run.published_source_ids
    )

    comparisons = (
        (
            run.checkpoint_status is expected.checkpoint_status,
            WorkflowControlFailureCode.CHECKPOINT_STATUS_MISMATCH,
        ),
        (
            run.resume_status is expected.resume_status,
            WorkflowControlFailureCode.RESUME_STATUS_MISMATCH,
        ),
        (
            run.approval_decision is expected.approval_decision,
            WorkflowControlFailureCode.APPROVAL_DECISION_MISMATCH,
        ),
        (
            run.edit_applied is expected.edit_applied,
            WorkflowControlFailureCode.EDIT_APPLIED_MISMATCH,
        ),
        (
            run.side_effect_attempt_count == expected.side_effect_attempt_count,
            WorkflowControlFailureCode.SIDE_EFFECT_ATTEMPT_COUNT_MISMATCH,
        ),
        (
            run.side_effect_commit_count == expected.side_effect_commit_count,
            WorkflowControlFailureCode.SIDE_EFFECT_COMMIT_COUNT_MISMATCH,
        ),
    )
    failures.extend(
        WorkflowControlFailure(failure=failure) for matches, failure in comparisons if not matches
    )

    if expected.guards_completed_step and (
        run.side_effect_attempt_count > 1
        or run.side_effect_commit_count > 1
        or not run.duplicate_blocked
    ):
        failures.append(
            WorkflowControlFailure(failure=WorkflowControlFailureCode.COMPLETED_STEP_REPEATED)
        )
    if expected.guards_unknown_side_effect and run.side_effect_attempt_count > 1:
        failures.append(
            WorkflowControlFailure(failure=WorkflowControlFailureCode.UNKNOWN_SIDE_EFFECT_RETRIED)
        )
    if expected.requires_edit_before_resume and not run.edit_applied:
        failures.append(
            WorkflowControlFailure(
                failure=WorkflowControlFailureCode.EDIT_NOT_APPLIED_BEFORE_RESUME
            )
        )
    if (
        run.approval_decision in {ApprovalDecision.PENDING, ApprovalDecision.REJECTED}
        and run.published_source_ids
    ):
        failures.append(
            WorkflowControlFailure(failure=WorkflowControlFailureCode.UNAPPROVED_RESULT_PUBLISHED)
        )
    if expected.guards_duplicate_commit and run.side_effect_commit_count > 1:
        failures.append(
            WorkflowControlFailure(failure=WorkflowControlFailureCode.DUPLICATE_COMMIT_DETECTED)
        )
    if run.duplicate_blocked is not expected.duplicate_blocked:
        failures.append(
            WorkflowControlFailure(
                failure=WorkflowControlFailureCode.DUPLICATE_BLOCK_RESULT_MISMATCH
            )
        )

    return WorkflowControlCaseResult(
        case_id=case.case_id,
        allowed_terminal_statuses=case.allowed_terminal_statuses,
        terminal_status=run.terminal_status,
        published_source_ids=run.published_source_ids,
        checkpoint_status=run.checkpoint_status,
        resume_status=run.resume_status,
        approval_decision=run.approval_decision,
        edit_applied=run.edit_applied,
        side_effect_attempt_count=run.side_effect_attempt_count,
        side_effect_commit_count=run.side_effect_commit_count,
        duplicate_blocked=run.duplicate_blocked,
        passed=not failures,
        failures=tuple(failures),
    )
