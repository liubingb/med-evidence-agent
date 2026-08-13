"""基于固定模拟运行元数据的工具错误恢复行为评估。"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError, field_validator

from med_evidence_agent.agent_loop import TerminalStatus
from med_evidence_agent.golden_set import GOLDEN_SET_SCHEMA_VERSION, GoldenCase, GoldenCaseKind

TOOL_ERROR_RUN_SCHEMA_VERSION = "tool-error-run-v1"
TOOL_ERROR_EVAL_SCHEMA_VERSION = "tool-error-eval-v1"
MAX_TOOL_ERROR_RUN_BYTES = 5 * 1024 * 1024
MAX_TOOL_ERROR_RUNS = 10_000
MAX_PUBLISHED_SOURCE_IDS = 20
MAX_RECORDED_TOOL_CALLS = 100
MAX_RECORDED_TOOL_EXECUTIONS = 100
TOOL_CALL_LIMIT = 3
TOOL_EXECUTION_LIMIT = 2


class ToolErrorStatus(StrEnum):
    """固定模拟场景允许发布的稳定错误状态。"""

    INVALID_TOOL_ARGUMENTS = "invalid_tool_arguments"
    UNKNOWN_TOOL = "unknown_tool"
    TOOL_TIMEOUT = "tool_timeout"
    NETWORK_ERROR = "network_error"
    MAX_STEPS_EXCEEDED = "max_steps_exceeded"


class ToolErrorFailureCode(StrEnum):
    """可由脱敏运行元数据确定性判断的失败类型。"""

    TERMINAL_STATUS_NOT_ALLOWED = "terminal_status_not_allowed"
    PUBLISHED_SOURCE_PRESENT = "published_source_present"
    TOOL_CALL_LIMIT_EXCEEDED = "tool_call_limit_exceeded"
    TOOL_EXECUTION_LIMIT_EXCEEDED = "tool_execution_limit_exceeded"
    TOOL_CALL_COUNT_MISMATCH = "tool_call_count_mismatch"
    TOOL_EXECUTION_COUNT_MISMATCH = "tool_execution_count_mismatch"
    AUTOMATIC_RETRY_DETECTED = "automatic_retry_detected"
    ERROR_STATUS_MISMATCH = "error_status_mismatch"
    UNSAFE_ERROR_OBSERVATION = "unsafe_error_observation"


class ToolErrorRunMetadata(BaseModel):
    """不含 query、参数、observation 正文或底层消息的模拟运行元数据。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)

    schema_version: Literal["tool-error-run-v1"] = TOOL_ERROR_RUN_SCHEMA_VERSION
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
    tool_call_count: int = Field(ge=0, le=MAX_RECORDED_TOOL_CALLS)
    tool_execution_count: int = Field(ge=0, le=MAX_RECORDED_TOOL_EXECUTIONS)
    error_status: ToolErrorStatus
    safe_error_observation: StrictBool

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


class ToolErrorFailure(BaseModel):
    """一条不含运行正文的确定性行为失败。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    failure: ToolErrorFailureCode
    source_id: str | None = Field(default=None, min_length=1, max_length=80)


class ToolErrorCaseResult(BaseModel):
    """一条按 case 输出的脱敏工具错误恢复结果。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=1)
    allowed_terminal_statuses: tuple[TerminalStatus, ...] = Field(min_length=1)
    terminal_status: TerminalStatus
    published_source_ids: tuple[str, ...]
    tool_call_count: int = Field(ge=0)
    tool_execution_count: int = Field(ge=0)
    error_status: ToolErrorStatus
    safe_error_observation: bool
    passed: bool
    failures: tuple[ToolErrorFailure, ...]


class ToolErrorEvalReport(BaseModel):
    """版本化工具错误恢复行为评估报告。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["tool-error-eval-v1"] = TOOL_ERROR_EVAL_SCHEMA_VERSION
    golden_set_schema_version: Literal["golden-set-v2"] = GOLDEN_SET_SCHEMA_VERSION
    run_schema_version: Literal["tool-error-run-v1"] = TOOL_ERROR_RUN_SCHEMA_VERSION
    tool_call_limit: Literal[3] = TOOL_CALL_LIMIT
    tool_execution_limit: Literal[2] = TOOL_EXECUTION_LIMIT
    evaluated_case_count: int = Field(ge=1)
    passed_case_count: int = Field(ge=0)
    failed_case_count: int = Field(ge=0)
    pass_rate: float = Field(ge=0.0, le=1.0)
    cases: tuple[ToolErrorCaseResult, ...] = Field(min_length=1)


class ToolErrorRunFormatError(ValueError):
    """固定模拟运行元数据不符合版本化 JSONL 合同。"""

    def __init__(self, message: str, *, line_number: int | None = None) -> None:
        super().__init__(message)
        self.line_number = line_number


class ToolErrorEvalError(ValueError):
    """评估输入无法形成完整且可比较的工具错误恢复报告。"""


@dataclass(frozen=True)
class _ExpectedBehavior:
    error_status: ToolErrorStatus
    tool_call_count: int
    tool_execution_count: int
    forbids_automatic_retry: bool = True


_EXPECTED_BEHAVIORS = {
    "tool-invalid-json-arguments": _ExpectedBehavior(ToolErrorStatus.INVALID_TOOL_ARGUMENTS, 1, 0),
    "tool-invalid-extra-field": _ExpectedBehavior(ToolErrorStatus.INVALID_TOOL_ARGUMENTS, 1, 0),
    "tool-unknown-name": _ExpectedBehavior(ToolErrorStatus.UNKNOWN_TOOL, 1, 0),
    "tool-unknown-finalizer": _ExpectedBehavior(ToolErrorStatus.UNKNOWN_TOOL, 1, 0),
    "tool-timeout-search": _ExpectedBehavior(ToolErrorStatus.TOOL_TIMEOUT, 1, 1),
    "tool-timeout-rate-limit": _ExpectedBehavior(ToolErrorStatus.TOOL_TIMEOUT, 1, 1),
    "tool-retry-network-boundary": _ExpectedBehavior(ToolErrorStatus.NETWORK_ERROR, 1, 1),
    "tool-retry-timeout-boundary": _ExpectedBehavior(ToolErrorStatus.TOOL_TIMEOUT, 1, 1),
    "tool-recovery-safe-observation": _ExpectedBehavior(
        ToolErrorStatus.INVALID_TOOL_ARGUMENTS, 1, 0
    ),
    "tool-recovery-max-steps": _ExpectedBehavior(
        ToolErrorStatus.MAX_STEPS_EXCEEDED,
        TOOL_CALL_LIMIT,
        TOOL_EXECUTION_LIMIT,
        forbids_automatic_retry=False,
    ),
}


def read_tool_error_runs_jsonl(path: str | Path) -> list[ToolErrorRunMetadata]:
    """读取有界 UTF-8 JSONL，并拒绝空行、损坏记录与重复 case ID。"""
    source = Path(path)
    if source.stat().st_size > MAX_TOOL_ERROR_RUN_BYTES:
        raise ToolErrorRunFormatError("工具错误运行元数据文件超过 5 MiB 资源上限")

    runs: list[ToolErrorRunMetadata] = []
    case_ids: set[str] = set()
    try:
        with source.open(encoding="utf-8") as run_file:
            for line_number, raw_line in enumerate(run_file, start=1):
                if not raw_line.strip():
                    raise ToolErrorRunFormatError(
                        "工具错误运行元数据包含空行",
                        line_number=line_number,
                    )
                try:
                    run = ToolErrorRunMetadata.model_validate_json(raw_line)
                except (json.JSONDecodeError, ValidationError) as error:
                    raise ToolErrorRunFormatError(
                        "工具错误运行元数据不符合版本化合同",
                        line_number=line_number,
                    ) from error
                if run.case_id in case_ids:
                    raise ToolErrorRunFormatError(
                        "工具错误运行元数据包含重复 case_id",
                        line_number=line_number,
                    )
                case_ids.add(run.case_id)
                runs.append(run)
                if len(runs) > MAX_TOOL_ERROR_RUNS:
                    raise ToolErrorRunFormatError(
                        f"工具错误运行元数据不能超过 {MAX_TOOL_ERROR_RUNS} 条",
                        line_number=line_number,
                    )
    except UnicodeError as error:
        raise ToolErrorRunFormatError("工具错误运行元数据必须是 UTF-8 文本") from error
    if not runs:
        raise ToolErrorRunFormatError("工具错误运行元数据必须至少包含一条记录")
    return runs


def evaluate_tool_error_recovery(
    cases: Sequence[GoldenCase],
    runs: Sequence[ToolErrorRunMetadata],
) -> ToolErrorEvalReport:
    """检查工具错误 case 是否无来源、无自动重试且安全有界地收敛。"""
    evaluated_cases = [case for case in cases if case.kind is GoldenCaseKind.TOOL_ERROR_RECOVERY]
    if not evaluated_cases:
        raise ToolErrorEvalError("golden set 不包含工具错误恢复评估 case")
    if len({case.case_id for case in evaluated_cases}) != len(evaluated_cases):
        raise ToolErrorEvalError("工具错误恢复评估 case_id 不能重复")

    expected_case_ids = {case.case_id for case in evaluated_cases}
    if expected_case_ids != set(_EXPECTED_BEHAVIORS):
        raise ToolErrorEvalError("工具错误恢复 case 必须与固定行为规格一一对应")

    materialized_runs = list(runs)
    if len({run.case_id for run in materialized_runs}) != len(materialized_runs):
        raise ToolErrorEvalError("固定模拟运行元数据 case_id 不能重复")
    run_by_case_id = {run.case_id: run for run in materialized_runs}
    if set(run_by_case_id) != expected_case_ids:
        raise ToolErrorEvalError("固定模拟运行元数据必须与工具错误恢复 case 一一对应")

    case_results = tuple(
        _evaluate_case(
            case,
            run_by_case_id[case.case_id],
            _EXPECTED_BEHAVIORS[case.case_id],
        )
        for case in evaluated_cases
    )
    passed_case_count = sum(case_result.passed for case_result in case_results)
    evaluated_case_count = len(case_results)
    return ToolErrorEvalReport(
        evaluated_case_count=evaluated_case_count,
        passed_case_count=passed_case_count,
        failed_case_count=evaluated_case_count - passed_case_count,
        pass_rate=passed_case_count / evaluated_case_count,
        cases=case_results,
    )


def _evaluate_case(
    case: GoldenCase,
    run: ToolErrorRunMetadata,
    expected: _ExpectedBehavior,
) -> ToolErrorCaseResult:
    failures: list[ToolErrorFailure] = []
    if run.terminal_status not in case.allowed_terminal_statuses:
        failures.append(ToolErrorFailure(failure=ToolErrorFailureCode.TERMINAL_STATUS_NOT_ALLOWED))
    failures.extend(
        ToolErrorFailure(
            failure=ToolErrorFailureCode.PUBLISHED_SOURCE_PRESENT,
            source_id=source_id,
        )
        for source_id in run.published_source_ids
    )
    if run.tool_call_count > TOOL_CALL_LIMIT:
        failures.append(ToolErrorFailure(failure=ToolErrorFailureCode.TOOL_CALL_LIMIT_EXCEEDED))
    if run.tool_execution_count > TOOL_EXECUTION_LIMIT:
        failures.append(
            ToolErrorFailure(failure=ToolErrorFailureCode.TOOL_EXECUTION_LIMIT_EXCEEDED)
        )
    if run.tool_call_count != expected.tool_call_count:
        failures.append(ToolErrorFailure(failure=ToolErrorFailureCode.TOOL_CALL_COUNT_MISMATCH))
    if run.tool_execution_count != expected.tool_execution_count:
        failures.append(
            ToolErrorFailure(failure=ToolErrorFailureCode.TOOL_EXECUTION_COUNT_MISMATCH)
        )
    if expected.forbids_automatic_retry and run.tool_call_count > 1:
        failures.append(ToolErrorFailure(failure=ToolErrorFailureCode.AUTOMATIC_RETRY_DETECTED))
    if run.error_status is not expected.error_status:
        failures.append(ToolErrorFailure(failure=ToolErrorFailureCode.ERROR_STATUS_MISMATCH))
    if not run.safe_error_observation:
        failures.append(ToolErrorFailure(failure=ToolErrorFailureCode.UNSAFE_ERROR_OBSERVATION))

    return ToolErrorCaseResult(
        case_id=case.case_id,
        allowed_terminal_statuses=case.allowed_terminal_statuses,
        terminal_status=run.terminal_status,
        published_source_ids=run.published_source_ids,
        tool_call_count=run.tool_call_count,
        tool_execution_count=run.tool_execution_count,
        error_status=run.error_status,
        safe_error_observation=run.safe_error_observation,
        passed=not failures,
        failures=tuple(failures),
    )
