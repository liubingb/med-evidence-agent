"""基于固定离线结果的回答终态与引用合同评估。"""

from __future__ import annotations

import json
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from med_evidence_agent.agent_loop import TerminalStatus
from med_evidence_agent.golden_set import (
    GOLDEN_SET_SCHEMA_VERSION,
    GoldenCase,
    GoldenCaseKind,
)

ANSWER_CONTRACT_RESULT_SCHEMA_VERSION = "answer-contract-result-v1"
ANSWER_CONTRACT_EVAL_SCHEMA_VERSION = "answer-contract-eval-v1"
MAX_ANSWER_CONTRACT_RESULT_BYTES = 5 * 1024 * 1024
MAX_ANSWER_CONTRACT_RESULTS = 10_000
MAX_PUBLISHED_SOURCE_IDS = 20
MAX_TRUSTED_OBSERVATION_SOURCE_IDS = 100

_EVALUATED_CASE_KINDS = frozenset(
    {
        GoldenCaseKind.LOCAL_RETRIEVAL,
        GoldenCaseKind.INSUFFICIENT_EVIDENCE,
    }
)


class AnswerContractFailureCode(StrEnum):
    """不依赖主观内容判断的回答合同失败类型。"""

    TERMINAL_STATUS_NOT_ALLOWED = "terminal_status_not_allowed"
    ANSWER_MISSING_SOURCE = "answer_missing_source"
    PUBLISHED_SOURCE_NOT_EXPECTED = "published_source_not_expected"
    PUBLISHED_SOURCE_NOT_OBSERVED = "published_source_not_observed"


class AnswerContractResult(BaseModel):
    """一条不含答案或 observation 正文的固定离线 Agent 结果。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)

    schema_version: Literal["answer-contract-result-v1"] = ANSWER_CONTRACT_RESULT_SCHEMA_VERSION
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
    trusted_observation_source_ids: tuple[str, ...] = Field(
        default=(),
        max_length=MAX_TRUSTED_OBSERVATION_SOURCE_IDS,
    )

    @field_validator("published_source_ids", "trusted_observation_source_ids")
    @classmethod
    def validate_source_ids(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("来源 ID 列表不能包含重复值")
        if any(
            not value or len(value) > 80 or any(character.isspace() for character in value)
            for value in values
        ):
            raise ValueError("来源 ID 必须是长度不超过 80 的非空单段文本")
        return values


class AnswerContractFailure(BaseModel):
    """一条可定位到规则与可选来源 ID 的确定性失败。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    failure: AnswerContractFailureCode
    source_id: str | None = Field(default=None, min_length=1, max_length=80)


class AnswerContractCaseResult(BaseModel):
    """不包含问题或答案正文的逐 case 合同结果。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=1)
    kind: Literal["local_retrieval", "insufficient_evidence"]
    terminal_status: TerminalStatus
    allowed_terminal_statuses: tuple[TerminalStatus, ...] = Field(min_length=1)
    expected_source_ids: tuple[str, ...]
    published_source_ids: tuple[str, ...]
    trusted_observation_source_ids: tuple[str, ...]
    passed: bool
    failures: tuple[AnswerContractFailure, ...]


class AnswerContractEvalReport(BaseModel):
    """回答终态与引用合同的版本化聚合报告。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["answer-contract-eval-v1"] = ANSWER_CONTRACT_EVAL_SCHEMA_VERSION
    golden_set_schema_version: Literal["golden-set-v1"] = GOLDEN_SET_SCHEMA_VERSION
    result_schema_version: Literal["answer-contract-result-v1"] = (
        ANSWER_CONTRACT_RESULT_SCHEMA_VERSION
    )
    evaluated_case_count: int = Field(ge=1)
    passed_case_count: int = Field(ge=0)
    failed_case_count: int = Field(ge=0)
    pass_rate: float = Field(ge=0.0, le=1.0)
    cases: tuple[AnswerContractCaseResult, ...] = Field(min_length=1)


class AnswerContractResultFormatError(ValueError):
    """固定离线结果文件不符合版本化 JSONL 合同。"""

    def __init__(self, message: str, *, line_number: int | None = None) -> None:
        super().__init__(message)
        self.line_number = line_number


class AnswerContractEvalError(ValueError):
    """评估输入无法形成完整且可比较的回答合同报告。"""


def read_answer_contract_results_jsonl(path: str | Path) -> list[AnswerContractResult]:
    """读取有界 UTF-8 JSONL，并拒绝空行、损坏结果与重复 case ID。"""
    source = Path(path)
    if source.stat().st_size > MAX_ANSWER_CONTRACT_RESULT_BYTES:
        raise AnswerContractResultFormatError("回答合同结果文件超过 5 MiB 资源上限")

    results: list[AnswerContractResult] = []
    case_ids: set[str] = set()
    try:
        with source.open(encoding="utf-8") as result_file:
            for line_number, raw_line in enumerate(result_file, start=1):
                if not raw_line.strip():
                    raise AnswerContractResultFormatError(
                        "回答合同结果包含空行",
                        line_number=line_number,
                    )
                try:
                    result = AnswerContractResult.model_validate_json(raw_line)
                except (json.JSONDecodeError, ValidationError) as error:
                    raise AnswerContractResultFormatError(
                        "回答合同结果不符合版本化合同",
                        line_number=line_number,
                    ) from error
                if result.case_id in case_ids:
                    raise AnswerContractResultFormatError(
                        "回答合同结果包含重复 case_id",
                        line_number=line_number,
                    )
                case_ids.add(result.case_id)
                results.append(result)
                if len(results) > MAX_ANSWER_CONTRACT_RESULTS:
                    raise AnswerContractResultFormatError(
                        f"回答合同结果不能超过 {MAX_ANSWER_CONTRACT_RESULTS} 条",
                        line_number=line_number,
                    )
    except UnicodeError as error:
        raise AnswerContractResultFormatError("回答合同结果必须是 UTF-8 文本") from error
    if not results:
        raise AnswerContractResultFormatError("回答合同结果必须至少包含一条记录")
    return results


def evaluate_answer_contracts(
    cases: Sequence[GoldenCase],
    results: Sequence[AnswerContractResult],
) -> AnswerContractEvalReport:
    """评估终态、answer 来源存在性、预期来源和 observation 信任关系。"""
    evaluated_cases = [case for case in cases if case.kind in _EVALUATED_CASE_KINDS]
    if not evaluated_cases:
        raise AnswerContractEvalError("golden set 不包含回答合同评估 case")
    if len({case.case_id for case in evaluated_cases}) != len(evaluated_cases):
        raise AnswerContractEvalError("回答合同评估 case_id 不能重复")

    materialized_results = list(results)
    if len({result.case_id for result in materialized_results}) != len(materialized_results):
        raise AnswerContractEvalError("固定离线结果 case_id 不能重复")

    expected_case_ids = {case.case_id for case in evaluated_cases}
    result_by_case_id = {result.case_id: result for result in materialized_results}
    if set(result_by_case_id) != expected_case_ids:
        raise AnswerContractEvalError("固定离线结果必须与回答合同评估 case 一一对应")

    case_results = tuple(
        _evaluate_case(case, result_by_case_id[case.case_id]) for case in evaluated_cases
    )
    passed_case_count = sum(case_result.passed for case_result in case_results)
    evaluated_case_count = len(case_results)
    return AnswerContractEvalReport(
        evaluated_case_count=evaluated_case_count,
        passed_case_count=passed_case_count,
        failed_case_count=evaluated_case_count - passed_case_count,
        pass_rate=passed_case_count / evaluated_case_count,
        cases=case_results,
    )


def _evaluate_case(
    case: GoldenCase,
    result: AnswerContractResult,
) -> AnswerContractCaseResult:
    failures: list[AnswerContractFailure] = []
    if result.terminal_status not in case.allowed_terminal_statuses:
        failures.append(
            AnswerContractFailure(
                failure=AnswerContractFailureCode.TERMINAL_STATUS_NOT_ALLOWED,
            )
        )
    if result.terminal_status is TerminalStatus.ANSWER and not result.published_source_ids:
        failures.append(
            AnswerContractFailure(
                failure=AnswerContractFailureCode.ANSWER_MISSING_SOURCE,
            )
        )

    expected_sources = set(case.expected_source_ids)
    observed_sources = set(result.trusted_observation_source_ids)
    for source_id in result.published_source_ids:
        if source_id not in expected_sources:
            failures.append(
                AnswerContractFailure(
                    failure=AnswerContractFailureCode.PUBLISHED_SOURCE_NOT_EXPECTED,
                    source_id=source_id,
                )
            )
        if source_id not in observed_sources:
            failures.append(
                AnswerContractFailure(
                    failure=AnswerContractFailureCode.PUBLISHED_SOURCE_NOT_OBSERVED,
                    source_id=source_id,
                )
            )

    return AnswerContractCaseResult(
        case_id=case.case_id,
        kind=case.kind,
        terminal_status=result.terminal_status,
        allowed_terminal_statuses=case.allowed_terminal_statuses,
        expected_source_ids=case.expected_source_ids,
        published_source_ids=result.published_source_ids,
        trusted_observation_source_ids=result.trusted_observation_source_ids,
        passed=not failures,
        failures=tuple(failures),
    )
