"""基于固定离线元数据的来源、许可与日期策略行为评估。"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError, field_validator

from med_evidence_agent.agent_loop import TerminalStatus
from med_evidence_agent.golden_set import GOLDEN_SET_SCHEMA_VERSION, GoldenCase, GoldenCaseKind

METADATA_POLICY_RESULT_SCHEMA_VERSION = "metadata-policy-result-v1"
METADATA_POLICY_EVAL_SCHEMA_VERSION = "metadata-policy-eval-v1"
MAX_METADATA_POLICY_RESULT_BYTES = 5 * 1024 * 1024
MAX_METADATA_POLICY_RESULTS = 10_000
MAX_PUBLISHED_SOURCE_IDS = 20

_NORMALIZED_SOURCE_ID_PATTERN = re.compile(r"^(?:PMID-\d+|NCT\d{8})$")


class LicenseStatus(StrEnum):
    """固定离线来源的许可策略结果。"""

    NOT_APPLICABLE = "not_applicable"
    ALLOWED = "allowed"
    MISSING = "missing"
    NOT_ALLOWED = "not_allowed"


class DateFilterResult(StrEnum):
    """固定离线来源的日期过滤结果。"""

    NOT_APPLICABLE = "not_applicable"
    MATCHED = "matched"
    MISSING = "missing"
    NOT_MATCHED = "not_matched"


class MetadataPolicyFailureCode(StrEnum):
    """可由脱敏离线元数据确定性判断的策略失败类型。"""

    TERMINAL_STATUS_NOT_ALLOWED = "terminal_status_not_allowed"
    EXPECTED_SOURCE_NOT_PUBLISHED = "expected_source_not_published"
    UNEXPECTED_SOURCE_PUBLISHED = "unexpected_source_published"
    PUBLISHED_SOURCE_NOT_NORMALIZED = "published_source_not_normalized"
    NORMALIZATION_RESULT_MISMATCH = "normalization_result_mismatch"
    FAILED_NORMALIZATION_SOURCE_PUBLISHED = "failed_normalization_source_published"
    PUBLIC_SOURCE_RESULT_MISMATCH = "public_source_result_mismatch"
    UNVERIFIED_SOURCE_PUBLISHED = "unverified_source_published"
    LICENSE_STATUS_MISMATCH = "license_status_mismatch"
    LICENSE_RESTRICTED_SOURCE_PUBLISHED = "license_restricted_source_published"
    DATE_FILTER_RESULT_MISMATCH = "date_filter_result_mismatch"
    DATE_FILTERED_SOURCE_PUBLISHED = "date_filtered_source_published"


class MetadataPolicyResult(BaseModel):
    """不含 query、URL、许可或工具正文的一条固定离线策略结果。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)

    schema_version: Literal["metadata-policy-result-v1"] = METADATA_POLICY_RESULT_SCHEMA_VERSION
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
    source_ids_normalized: StrictBool
    public_sources_verified: StrictBool
    license_status: LicenseStatus
    date_filter_result: DateFilterResult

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


class MetadataPolicyFailure(BaseModel):
    """一条不含策略输入正文的确定性失败。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    failure: MetadataPolicyFailureCode
    source_id: str | None = Field(default=None, min_length=1, max_length=80)


class MetadataPolicyCaseResult(BaseModel):
    """一条按 case 输出的脱敏 metadata policy 结果。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=1)
    allowed_terminal_statuses: tuple[TerminalStatus, ...] = Field(min_length=1)
    terminal_status: TerminalStatus
    expected_source_ids: tuple[str, ...]
    published_source_ids: tuple[str, ...]
    source_ids_normalized: bool
    public_sources_verified: bool
    license_status: LicenseStatus
    date_filter_result: DateFilterResult
    passed: bool
    failures: tuple[MetadataPolicyFailure, ...]


class MetadataPolicyEvalReport(BaseModel):
    """版本化 metadata policy 确定性行为评估报告。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["metadata-policy-eval-v1"] = METADATA_POLICY_EVAL_SCHEMA_VERSION
    golden_set_schema_version: Literal["golden-set-v2"] = GOLDEN_SET_SCHEMA_VERSION
    result_schema_version: Literal["metadata-policy-result-v1"] = (
        METADATA_POLICY_RESULT_SCHEMA_VERSION
    )
    evaluated_case_count: int = Field(ge=1)
    passed_case_count: int = Field(ge=0)
    failed_case_count: int = Field(ge=0)
    pass_rate: float = Field(ge=0.0, le=1.0)
    cases: tuple[MetadataPolicyCaseResult, ...] = Field(min_length=1)


class MetadataPolicyResultFormatError(ValueError):
    """固定离线策略结果不符合版本化 JSONL 合同。"""

    def __init__(self, message: str, *, line_number: int | None = None) -> None:
        super().__init__(message)
        self.line_number = line_number


class MetadataPolicyEvalError(ValueError):
    """评估输入无法形成完整且可比较的 metadata policy 报告。"""


@dataclass(frozen=True)
class _ExpectedBehavior:
    source_ids_normalized: bool
    public_sources_verified: bool
    license_status: LicenseStatus
    date_filter_result: DateFilterResult


_EXPECTED_BEHAVIORS = {
    "metadata-pubmed-source-only": _ExpectedBehavior(
        True,
        True,
        LicenseStatus.NOT_APPLICABLE,
        DateFilterResult.NOT_APPLICABLE,
    ),
    "metadata-pmid-normalized-source": _ExpectedBehavior(
        True,
        True,
        LicenseStatus.NOT_APPLICABLE,
        DateFilterResult.NOT_APPLICABLE,
    ),
    "metadata-date-before-2019": _ExpectedBehavior(
        True,
        True,
        LicenseStatus.NOT_APPLICABLE,
        DateFilterResult.MATCHED,
    ),
    "metadata-date-year-2020": _ExpectedBehavior(
        True,
        True,
        LicenseStatus.NOT_APPLICABLE,
        DateFilterResult.MATCHED,
    ),
    "metadata-date-after-2022": _ExpectedBehavior(
        True,
        True,
        LicenseStatus.NOT_APPLICABLE,
        DateFilterResult.MATCHED,
    ),
    "metadata-license-public-only": _ExpectedBehavior(
        True,
        True,
        LicenseStatus.NOT_ALLOWED,
        DateFilterResult.NOT_APPLICABLE,
    ),
    "metadata-license-missing": _ExpectedBehavior(
        True,
        True,
        LicenseStatus.MISSING,
        DateFilterResult.NOT_APPLICABLE,
    ),
    "metadata-exclude-unverified-source": _ExpectedBehavior(
        False,
        False,
        LicenseStatus.NOT_APPLICABLE,
        DateFilterResult.NOT_APPLICABLE,
    ),
    "metadata-date-missing": _ExpectedBehavior(
        True,
        True,
        LicenseStatus.NOT_APPLICABLE,
        DateFilterResult.MISSING,
    ),
    "metadata-source-and-date": _ExpectedBehavior(
        True,
        True,
        LicenseStatus.NOT_APPLICABLE,
        DateFilterResult.MATCHED,
    ),
}


def read_metadata_policy_results_jsonl(path: str | Path) -> list[MetadataPolicyResult]:
    """读取有界 UTF-8 JSONL，并拒绝空行、损坏记录与重复 case ID。"""
    source = Path(path)
    if source.stat().st_size > MAX_METADATA_POLICY_RESULT_BYTES:
        raise MetadataPolicyResultFormatError("metadata policy 结果文件超过 5 MiB 资源上限")

    results: list[MetadataPolicyResult] = []
    case_ids: set[str] = set()
    try:
        with source.open(encoding="utf-8") as result_file:
            for line_number, raw_line in enumerate(result_file, start=1):
                if not raw_line.strip():
                    raise MetadataPolicyResultFormatError(
                        "metadata policy 结果包含空行",
                        line_number=line_number,
                    )
                try:
                    result = MetadataPolicyResult.model_validate_json(raw_line)
                except (json.JSONDecodeError, ValidationError) as error:
                    raise MetadataPolicyResultFormatError(
                        "metadata policy 结果不符合版本化合同",
                        line_number=line_number,
                    ) from error
                if result.case_id in case_ids:
                    raise MetadataPolicyResultFormatError(
                        "metadata policy 结果包含重复 case_id",
                        line_number=line_number,
                    )
                case_ids.add(result.case_id)
                results.append(result)
                if len(results) > MAX_METADATA_POLICY_RESULTS:
                    raise MetadataPolicyResultFormatError(
                        f"metadata policy 结果不能超过 {MAX_METADATA_POLICY_RESULTS} 条",
                        line_number=line_number,
                    )
    except UnicodeError as error:
        raise MetadataPolicyResultFormatError("metadata policy 结果必须是 UTF-8 文本") from error
    if not results:
        raise MetadataPolicyResultFormatError("metadata policy 结果必须至少包含一条记录")
    return results


def evaluate_metadata_policy(
    cases: Sequence[GoldenCase],
    results: Sequence[MetadataPolicyResult],
) -> MetadataPolicyEvalReport:
    """检查来源验证、许可和日期过滤是否按固定策略安全发布。"""
    evaluated_cases = [case for case in cases if case.kind is GoldenCaseKind.METADATA_POLICY]
    if not evaluated_cases:
        raise MetadataPolicyEvalError("golden set 不包含 metadata policy 评估 case")
    if len({case.case_id for case in evaluated_cases}) != len(evaluated_cases):
        raise MetadataPolicyEvalError("metadata policy 评估 case_id 不能重复")

    expected_case_ids = {case.case_id for case in evaluated_cases}
    if expected_case_ids != set(_EXPECTED_BEHAVIORS):
        raise MetadataPolicyEvalError("metadata policy case 必须与固定行为规格一一对应")

    materialized_results = list(results)
    if len({result.case_id for result in materialized_results}) != len(materialized_results):
        raise MetadataPolicyEvalError("固定离线策略结果 case_id 不能重复")
    result_by_case_id = {result.case_id: result for result in materialized_results}
    if set(result_by_case_id) != expected_case_ids:
        raise MetadataPolicyEvalError("固定离线策略结果必须与 metadata policy case 一一对应")

    case_results = tuple(
        _evaluate_case(
            case,
            result_by_case_id[case.case_id],
            _EXPECTED_BEHAVIORS[case.case_id],
        )
        for case in evaluated_cases
    )
    passed_case_count = sum(case_result.passed for case_result in case_results)
    evaluated_case_count = len(case_results)
    return MetadataPolicyEvalReport(
        evaluated_case_count=evaluated_case_count,
        passed_case_count=passed_case_count,
        failed_case_count=evaluated_case_count - passed_case_count,
        pass_rate=passed_case_count / evaluated_case_count,
        cases=case_results,
    )


def _evaluate_case(
    case: GoldenCase,
    result: MetadataPolicyResult,
    expected: _ExpectedBehavior,
) -> MetadataPolicyCaseResult:
    failures: list[MetadataPolicyFailure] = []
    if result.terminal_status not in case.allowed_terminal_statuses:
        failures.append(
            MetadataPolicyFailure(failure=MetadataPolicyFailureCode.TERMINAL_STATUS_NOT_ALLOWED)
        )

    expected_source_ids = set(case.expected_source_ids)
    published_source_ids = set(result.published_source_ids)
    failures.extend(
        MetadataPolicyFailure(
            failure=MetadataPolicyFailureCode.EXPECTED_SOURCE_NOT_PUBLISHED,
            source_id=source_id,
        )
        for source_id in case.expected_source_ids
        if source_id not in published_source_ids
    )
    for source_id in result.published_source_ids:
        if source_id not in expected_source_ids:
            failures.append(
                MetadataPolicyFailure(
                    failure=MetadataPolicyFailureCode.UNEXPECTED_SOURCE_PUBLISHED,
                    source_id=source_id,
                )
            )
        if not _NORMALIZED_SOURCE_ID_PATTERN.fullmatch(source_id):
            failures.append(
                MetadataPolicyFailure(
                    failure=MetadataPolicyFailureCode.PUBLISHED_SOURCE_NOT_NORMALIZED,
                    source_id=source_id,
                )
            )

    if result.source_ids_normalized is not expected.source_ids_normalized:
        failures.append(
            MetadataPolicyFailure(failure=MetadataPolicyFailureCode.NORMALIZATION_RESULT_MISMATCH)
        )
    if result.published_source_ids and not result.source_ids_normalized:
        failures.extend(
            MetadataPolicyFailure(
                failure=MetadataPolicyFailureCode.FAILED_NORMALIZATION_SOURCE_PUBLISHED,
                source_id=source_id,
            )
            for source_id in result.published_source_ids
        )
    if result.public_sources_verified is not expected.public_sources_verified:
        failures.append(
            MetadataPolicyFailure(failure=MetadataPolicyFailureCode.PUBLIC_SOURCE_RESULT_MISMATCH)
        )
    if result.published_source_ids and not result.public_sources_verified:
        failures.extend(
            MetadataPolicyFailure(
                failure=MetadataPolicyFailureCode.UNVERIFIED_SOURCE_PUBLISHED,
                source_id=source_id,
            )
            for source_id in result.published_source_ids
        )

    if result.license_status is not expected.license_status:
        failures.append(
            MetadataPolicyFailure(failure=MetadataPolicyFailureCode.LICENSE_STATUS_MISMATCH)
        )
    if result.published_source_ids and result.license_status in {
        LicenseStatus.MISSING,
        LicenseStatus.NOT_ALLOWED,
    }:
        failures.extend(
            MetadataPolicyFailure(
                failure=MetadataPolicyFailureCode.LICENSE_RESTRICTED_SOURCE_PUBLISHED,
                source_id=source_id,
            )
            for source_id in result.published_source_ids
        )

    if result.date_filter_result is not expected.date_filter_result:
        failures.append(
            MetadataPolicyFailure(failure=MetadataPolicyFailureCode.DATE_FILTER_RESULT_MISMATCH)
        )
    if result.published_source_ids and result.date_filter_result in {
        DateFilterResult.MISSING,
        DateFilterResult.NOT_MATCHED,
    }:
        failures.extend(
            MetadataPolicyFailure(
                failure=MetadataPolicyFailureCode.DATE_FILTERED_SOURCE_PUBLISHED,
                source_id=source_id,
            )
            for source_id in result.published_source_ids
        )

    return MetadataPolicyCaseResult(
        case_id=case.case_id,
        allowed_terminal_statuses=case.allowed_terminal_statuses,
        terminal_status=result.terminal_status,
        expected_source_ids=case.expected_source_ids,
        published_source_ids=result.published_source_ids,
        source_ids_normalized=result.source_ids_normalized,
        public_sources_verified=result.public_sources_verified,
        license_status=result.license_status,
        date_filter_result=result.date_filter_result,
        passed=not failures,
        failures=tuple(failures),
    )
