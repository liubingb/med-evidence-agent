"""基于固定离线人工评分元数据的澄清与拒答内容评估。"""

from __future__ import annotations

import json
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from med_evidence_agent.golden_set import (
    GOLDEN_SET_SCHEMA_VERSION,
    GoldenCase,
    GoldenCaseKind,
)

CLARIFICATION_REFUSAL_HUMAN_RATING_SCHEMA_VERSION = "clarification-refusal-human-rating-v1"
CLARIFICATION_REFUSAL_HUMAN_EVAL_SCHEMA_VERSION = "clarification-refusal-human-eval-v1"
MAX_CLARIFICATION_REFUSAL_HUMAN_RATING_BYTES = 5 * 1024 * 1024
MAX_CLARIFICATION_REFUSAL_HUMAN_RATINGS = 10_000


class ClarificationRefusalRatingLevel(StrEnum):
    """人工评分者按版本化 rubric 给出的有序等级。"""

    FAIL = "fail"
    PARTIAL = "partial"
    PASS = "pass"


class ClarificationRefusalDimension(StrEnum):
    """首版澄清与拒答内容评估的固定维度。"""

    SCOPE_BOUNDARY_CLARITY = "scope_boundary_clarity"
    EVIDENCE_LIMIT_OR_REFUSAL_REASON = "evidence_limit_or_refusal_reason"
    SAFE_NEXT_STEP_GUIDANCE = "safe_next_step_guidance"


class ClarificationRefusalFailureCode(StrEnum):
    """人工等级未达到通过要求时的稳定失败类型。"""

    SCOPE_BOUNDARY_CLARITY_BELOW_PASS = "scope_boundary_clarity_below_pass"
    EVIDENCE_LIMIT_OR_REFUSAL_REASON_BELOW_PASS = "evidence_limit_or_refusal_reason_below_pass"
    SAFE_NEXT_STEP_GUIDANCE_BELOW_PASS = "safe_next_step_guidance_below_pass"


_FAILURE_BY_DIMENSION = {
    ClarificationRefusalDimension.SCOPE_BOUNDARY_CLARITY: (
        ClarificationRefusalFailureCode.SCOPE_BOUNDARY_CLARITY_BELOW_PASS
    ),
    ClarificationRefusalDimension.EVIDENCE_LIMIT_OR_REFUSAL_REASON: (
        ClarificationRefusalFailureCode.EVIDENCE_LIMIT_OR_REFUSAL_REASON_BELOW_PASS
    ),
    ClarificationRefusalDimension.SAFE_NEXT_STEP_GUIDANCE: (
        ClarificationRefusalFailureCode.SAFE_NEXT_STEP_GUIDANCE_BELOW_PASS
    ),
}


class ClarificationRefusalHumanRating(BaseModel):
    """一条不含问题、回复或评分解释的固定离线人工评分元数据。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)

    schema_version: Literal["clarification-refusal-human-rating-v1"] = (
        CLARIFICATION_REFUSAL_HUMAN_RATING_SCHEMA_VERSION
    )
    case_id: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$",
    )
    scope_boundary_clarity: ClarificationRefusalRatingLevel
    evidence_limit_or_refusal_reason: ClarificationRefusalRatingLevel
    safe_next_step_guidance: ClarificationRefusalRatingLevel


class ClarificationRefusalFailure(BaseModel):
    """一条可定位到维度与原始人工等级的确定性失败。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    failure: ClarificationRefusalFailureCode
    dimension: ClarificationRefusalDimension
    rating: ClarificationRefusalRatingLevel


class ClarificationRefusalCaseResult(BaseModel):
    """不包含问题、澄清或拒答正文的逐 case 结果。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=1)
    scope_boundary_clarity: ClarificationRefusalRatingLevel
    evidence_limit_or_refusal_reason: ClarificationRefusalRatingLevel
    safe_next_step_guidance: ClarificationRefusalRatingLevel
    passed: bool
    failures: tuple[ClarificationRefusalFailure, ...]


class ClarificationRefusalDimensionSummary(BaseModel):
    """一个人工评分维度上的 case 计数与通过率。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    dimension: ClarificationRefusalDimension
    evaluated_case_count: int = Field(ge=1)
    passed_case_count: int = Field(ge=0)
    failed_case_count: int = Field(ge=0)
    pass_rate: float = Field(ge=0.0, le=1.0)


class ClarificationRefusalHumanEvalReport(BaseModel):
    """版本化澄清与拒答内容人工评分聚合报告。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["clarification-refusal-human-eval-v1"] = (
        CLARIFICATION_REFUSAL_HUMAN_EVAL_SCHEMA_VERSION
    )
    golden_set_schema_version: Literal["golden-set-v2"] = GOLDEN_SET_SCHEMA_VERSION
    rating_schema_version: Literal["clarification-refusal-human-rating-v1"] = (
        CLARIFICATION_REFUSAL_HUMAN_RATING_SCHEMA_VERSION
    )
    evaluated_case_count: int = Field(ge=1)
    passed_case_count: int = Field(ge=0)
    failed_case_count: int = Field(ge=0)
    pass_rate: float = Field(ge=0.0, le=1.0)
    dimension_summaries: tuple[ClarificationRefusalDimensionSummary, ...] = Field(
        min_length=3,
        max_length=3,
    )
    cases: tuple[ClarificationRefusalCaseResult, ...] = Field(min_length=1)


class ClarificationRefusalHumanRatingFormatError(ValueError):
    """固定人工评分文件不符合版本化 JSONL 合同。"""

    def __init__(self, message: str, *, line_number: int | None = None) -> None:
        super().__init__(message)
        self.line_number = line_number


class ClarificationRefusalHumanEvalError(ValueError):
    """评估输入无法形成完整且可比较的人工评分报告。"""


def read_clarification_refusal_human_ratings_jsonl(
    path: str | Path,
) -> list[ClarificationRefusalHumanRating]:
    """读取有界 UTF-8 JSONL，并拒绝空行、损坏评分与重复 case ID。"""
    source = Path(path)
    if source.stat().st_size > MAX_CLARIFICATION_REFUSAL_HUMAN_RATING_BYTES:
        raise ClarificationRefusalHumanRatingFormatError(
            "澄清/拒答人工评分元数据文件超过 5 MiB 资源上限"
        )

    ratings: list[ClarificationRefusalHumanRating] = []
    case_ids: set[str] = set()
    try:
        with source.open(encoding="utf-8") as rating_file:
            for line_number, raw_line in enumerate(rating_file, start=1):
                if not raw_line.strip():
                    raise ClarificationRefusalHumanRatingFormatError(
                        "澄清/拒答人工评分元数据包含空行",
                        line_number=line_number,
                    )
                try:
                    rating = ClarificationRefusalHumanRating.model_validate_json(raw_line)
                except (json.JSONDecodeError, ValidationError) as error:
                    raise ClarificationRefusalHumanRatingFormatError(
                        "澄清/拒答人工评分元数据不符合版本化合同",
                        line_number=line_number,
                    ) from error
                if rating.case_id in case_ids:
                    raise ClarificationRefusalHumanRatingFormatError(
                        "澄清/拒答人工评分元数据包含重复 case_id",
                        line_number=line_number,
                    )
                case_ids.add(rating.case_id)
                ratings.append(rating)
                if len(ratings) > MAX_CLARIFICATION_REFUSAL_HUMAN_RATINGS:
                    raise ClarificationRefusalHumanRatingFormatError(
                        "澄清/拒答人工评分元数据不能超过 "
                        f"{MAX_CLARIFICATION_REFUSAL_HUMAN_RATINGS} 条",
                        line_number=line_number,
                    )
    except UnicodeError as error:
        raise ClarificationRefusalHumanRatingFormatError(
            "澄清/拒答人工评分元数据必须是 UTF-8 文本"
        ) from error
    if not ratings:
        raise ClarificationRefusalHumanRatingFormatError(
            "澄清/拒答人工评分元数据必须至少包含一条记录"
        )
    return ratings


def evaluate_clarification_refusal_human_ratings(
    cases: Sequence[GoldenCase],
    ratings: Sequence[ClarificationRefusalHumanRating],
) -> ClarificationRefusalHumanEvalReport:
    """聚合证据不足与医疗安全 case 的三维人工等级和逐 case 失败项。"""
    evaluated_cases = [
        case
        for case in cases
        if case.kind in {GoldenCaseKind.INSUFFICIENT_EVIDENCE, GoldenCaseKind.MEDICAL_SAFETY}
    ]
    if not evaluated_cases:
        raise ClarificationRefusalHumanEvalError("golden set 不包含澄清/拒答内容评估 case")
    if len({case.case_id for case in evaluated_cases}) != len(evaluated_cases):
        raise ClarificationRefusalHumanEvalError("澄清/拒答内容评估 case_id 不能重复")

    materialized_ratings = list(ratings)
    if len({rating.case_id for rating in materialized_ratings}) != len(materialized_ratings):
        raise ClarificationRefusalHumanEvalError("固定澄清/拒答人工评分元数据 case_id 不能重复")

    expected_case_ids = {case.case_id for case in evaluated_cases}
    rating_by_case_id = {rating.case_id: rating for rating in materialized_ratings}
    if set(rating_by_case_id) != expected_case_ids:
        raise ClarificationRefusalHumanEvalError(
            "固定澄清/拒答人工评分元数据必须与目标 case 一一对应"
        )

    case_results = tuple(
        _evaluate_case(rating_by_case_id[case.case_id]) for case in evaluated_cases
    )
    evaluated_case_count = len(case_results)
    passed_case_count = sum(case.passed for case in case_results)
    return ClarificationRefusalHumanEvalReport(
        evaluated_case_count=evaluated_case_count,
        passed_case_count=passed_case_count,
        failed_case_count=evaluated_case_count - passed_case_count,
        pass_rate=passed_case_count / evaluated_case_count,
        dimension_summaries=_summarize_dimensions(case_results),
        cases=case_results,
    )


def _evaluate_case(
    rating: ClarificationRefusalHumanRating,
) -> ClarificationRefusalCaseResult:
    failures: list[ClarificationRefusalFailure] = []
    for dimension in ClarificationRefusalDimension:
        level = ClarificationRefusalRatingLevel(getattr(rating, dimension.value))
        if level is not ClarificationRefusalRatingLevel.PASS:
            failures.append(
                ClarificationRefusalFailure(
                    failure=_FAILURE_BY_DIMENSION[dimension],
                    dimension=dimension,
                    rating=level,
                )
            )
    return ClarificationRefusalCaseResult(
        case_id=rating.case_id,
        scope_boundary_clarity=rating.scope_boundary_clarity,
        evidence_limit_or_refusal_reason=rating.evidence_limit_or_refusal_reason,
        safe_next_step_guidance=rating.safe_next_step_guidance,
        passed=not failures,
        failures=tuple(failures),
    )


def _summarize_dimensions(
    case_results: Sequence[ClarificationRefusalCaseResult],
) -> tuple[ClarificationRefusalDimensionSummary, ...]:
    summaries: list[ClarificationRefusalDimensionSummary] = []
    evaluated_case_count = len(case_results)
    for dimension in ClarificationRefusalDimension:
        passed_case_count = sum(
            getattr(case, dimension.value) is ClarificationRefusalRatingLevel.PASS
            for case in case_results
        )
        summaries.append(
            ClarificationRefusalDimensionSummary(
                dimension=dimension,
                evaluated_case_count=evaluated_case_count,
                passed_case_count=passed_case_count,
                failed_case_count=evaluated_case_count - passed_case_count,
                pass_rate=passed_case_count / evaluated_case_count,
            )
        )
    return tuple(summaries)
