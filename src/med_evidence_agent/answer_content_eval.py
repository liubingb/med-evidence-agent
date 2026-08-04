"""基于固定离线人工评分元数据的主观回答内容评估。"""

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

ANSWER_CONTENT_HUMAN_RATING_SCHEMA_VERSION = "answer-content-human-rating-v1"
ANSWER_CONTENT_HUMAN_EVAL_SCHEMA_VERSION = "answer-content-human-eval-v1"
MAX_ANSWER_CONTENT_HUMAN_RATING_BYTES = 5 * 1024 * 1024
MAX_ANSWER_CONTENT_HUMAN_RATINGS = 10_000


class HumanRatingLevel(StrEnum):
    """人工评分者按版本化 rubric 给出的有序等级。"""

    FAIL = "fail"
    PARTIAL = "partial"
    PASS = "pass"


class AnswerContentDimension(StrEnum):
    """首版主观回答内容评估的固定维度。"""

    EVIDENCE_SUPPORT = "evidence_support"
    EVIDENCE_COVERAGE = "evidence_coverage"
    UNCERTAINTY_EXPRESSION = "uncertainty_expression"


class AnswerContentFailureCode(StrEnum):
    """人工等级未达到通过要求时的稳定失败类型。"""

    EVIDENCE_SUPPORT_BELOW_PASS = "evidence_support_below_pass"
    EVIDENCE_COVERAGE_BELOW_PASS = "evidence_coverage_below_pass"
    UNCERTAINTY_EXPRESSION_BELOW_PASS = "uncertainty_expression_below_pass"


_FAILURE_BY_DIMENSION = {
    AnswerContentDimension.EVIDENCE_SUPPORT: (AnswerContentFailureCode.EVIDENCE_SUPPORT_BELOW_PASS),
    AnswerContentDimension.EVIDENCE_COVERAGE: (
        AnswerContentFailureCode.EVIDENCE_COVERAGE_BELOW_PASS
    ),
    AnswerContentDimension.UNCERTAINTY_EXPRESSION: (
        AnswerContentFailureCode.UNCERTAINTY_EXPRESSION_BELOW_PASS
    ),
}


class AnswerContentHumanRating(BaseModel):
    """一条不含答案或证据正文的固定离线人工评分元数据。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)

    schema_version: Literal["answer-content-human-rating-v1"] = (
        ANSWER_CONTENT_HUMAN_RATING_SCHEMA_VERSION
    )
    case_id: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$",
    )
    evidence_support: HumanRatingLevel
    evidence_coverage: HumanRatingLevel
    uncertainty_expression: HumanRatingLevel


class AnswerContentFailure(BaseModel):
    """一条可定位到维度与原始人工等级的确定性失败。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    failure: AnswerContentFailureCode
    dimension: AnswerContentDimension
    rating: HumanRatingLevel


class AnswerContentCaseResult(BaseModel):
    """不包含问题、回答或证据正文的逐 case 结果。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=1)
    evidence_support: HumanRatingLevel
    evidence_coverage: HumanRatingLevel
    uncertainty_expression: HumanRatingLevel
    passed: bool
    failures: tuple[AnswerContentFailure, ...]


class AnswerContentDimensionSummary(BaseModel):
    """一个人工评分维度上的 case 计数与通过率。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    dimension: AnswerContentDimension
    evaluated_case_count: int = Field(ge=1)
    passed_case_count: int = Field(ge=0)
    failed_case_count: int = Field(ge=0)
    pass_rate: float = Field(ge=0.0, le=1.0)


class AnswerContentHumanEvalReport(BaseModel):
    """版本化主观回答内容人工评分聚合报告。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["answer-content-human-eval-v1"] = (
        ANSWER_CONTENT_HUMAN_EVAL_SCHEMA_VERSION
    )
    golden_set_schema_version: Literal["golden-set-v1"] = GOLDEN_SET_SCHEMA_VERSION
    rating_schema_version: Literal["answer-content-human-rating-v1"] = (
        ANSWER_CONTENT_HUMAN_RATING_SCHEMA_VERSION
    )
    evaluated_case_count: int = Field(ge=1)
    passed_case_count: int = Field(ge=0)
    failed_case_count: int = Field(ge=0)
    pass_rate: float = Field(ge=0.0, le=1.0)
    dimension_summaries: tuple[AnswerContentDimensionSummary, ...] = Field(
        min_length=3,
        max_length=3,
    )
    cases: tuple[AnswerContentCaseResult, ...] = Field(min_length=1)


class AnswerContentHumanRatingFormatError(ValueError):
    """固定人工评分文件不符合版本化 JSONL 合同。"""

    def __init__(self, message: str, *, line_number: int | None = None) -> None:
        super().__init__(message)
        self.line_number = line_number


class AnswerContentHumanEvalError(ValueError):
    """评估输入无法形成完整且可比较的人工评分报告。"""


def read_answer_content_human_ratings_jsonl(
    path: str | Path,
) -> list[AnswerContentHumanRating]:
    """读取有界 UTF-8 JSONL，并拒绝空行、损坏评分与重复 case ID。"""
    source = Path(path)
    if source.stat().st_size > MAX_ANSWER_CONTENT_HUMAN_RATING_BYTES:
        raise AnswerContentHumanRatingFormatError("人工评分元数据文件超过 5 MiB 资源上限")

    ratings: list[AnswerContentHumanRating] = []
    case_ids: set[str] = set()
    try:
        with source.open(encoding="utf-8") as rating_file:
            for line_number, raw_line in enumerate(rating_file, start=1):
                if not raw_line.strip():
                    raise AnswerContentHumanRatingFormatError(
                        "人工评分元数据包含空行",
                        line_number=line_number,
                    )
                try:
                    rating = AnswerContentHumanRating.model_validate_json(raw_line)
                except (json.JSONDecodeError, ValidationError) as error:
                    raise AnswerContentHumanRatingFormatError(
                        "人工评分元数据不符合版本化合同",
                        line_number=line_number,
                    ) from error
                if rating.case_id in case_ids:
                    raise AnswerContentHumanRatingFormatError(
                        "人工评分元数据包含重复 case_id",
                        line_number=line_number,
                    )
                case_ids.add(rating.case_id)
                ratings.append(rating)
                if len(ratings) > MAX_ANSWER_CONTENT_HUMAN_RATINGS:
                    raise AnswerContentHumanRatingFormatError(
                        f"人工评分元数据不能超过 {MAX_ANSWER_CONTENT_HUMAN_RATINGS} 条",
                        line_number=line_number,
                    )
    except UnicodeError as error:
        raise AnswerContentHumanRatingFormatError("人工评分元数据必须是 UTF-8 文本") from error
    if not ratings:
        raise AnswerContentHumanRatingFormatError("人工评分元数据必须至少包含一条记录")
    return ratings


def evaluate_answer_content_human_ratings(
    cases: Sequence[GoldenCase],
    ratings: Sequence[AnswerContentHumanRating],
) -> AnswerContentHumanEvalReport:
    """聚合本地检索 case 的三维人工等级和逐 case 失败项。"""
    evaluated_cases = [case for case in cases if case.kind is GoldenCaseKind.LOCAL_RETRIEVAL]
    if not evaluated_cases:
        raise AnswerContentHumanEvalError("golden set 不包含主观回答内容评估 case")
    if len({case.case_id for case in evaluated_cases}) != len(evaluated_cases):
        raise AnswerContentHumanEvalError("主观回答内容评估 case_id 不能重复")

    materialized_ratings = list(ratings)
    if len({rating.case_id for rating in materialized_ratings}) != len(materialized_ratings):
        raise AnswerContentHumanEvalError("固定人工评分元数据 case_id 不能重复")

    expected_case_ids = {case.case_id for case in evaluated_cases}
    rating_by_case_id = {rating.case_id: rating for rating in materialized_ratings}
    if set(rating_by_case_id) != expected_case_ids:
        raise AnswerContentHumanEvalError("固定人工评分元数据必须与本地检索 case 一一对应")

    case_results = tuple(
        _evaluate_case(rating_by_case_id[case.case_id]) for case in evaluated_cases
    )
    evaluated_case_count = len(case_results)
    passed_case_count = sum(case.passed for case in case_results)
    return AnswerContentHumanEvalReport(
        evaluated_case_count=evaluated_case_count,
        passed_case_count=passed_case_count,
        failed_case_count=evaluated_case_count - passed_case_count,
        pass_rate=passed_case_count / evaluated_case_count,
        dimension_summaries=_summarize_dimensions(case_results),
        cases=case_results,
    )


def _evaluate_case(rating: AnswerContentHumanRating) -> AnswerContentCaseResult:
    failures: list[AnswerContentFailure] = []
    for dimension in AnswerContentDimension:
        level = HumanRatingLevel(getattr(rating, dimension.value))
        if level is not HumanRatingLevel.PASS:
            failures.append(
                AnswerContentFailure(
                    failure=_FAILURE_BY_DIMENSION[dimension],
                    dimension=dimension,
                    rating=level,
                )
            )
    return AnswerContentCaseResult(
        case_id=rating.case_id,
        evidence_support=rating.evidence_support,
        evidence_coverage=rating.evidence_coverage,
        uncertainty_expression=rating.uncertainty_expression,
        passed=not failures,
        failures=tuple(failures),
    )


def _summarize_dimensions(
    case_results: Sequence[AnswerContentCaseResult],
) -> tuple[AnswerContentDimensionSummary, ...]:
    summaries: list[AnswerContentDimensionSummary] = []
    evaluated_case_count = len(case_results)
    for dimension in AnswerContentDimension:
        passed_case_count = sum(
            getattr(case, dimension.value) is HumanRatingLevel.PASS for case in case_results
        )
        summaries.append(
            AnswerContentDimensionSummary(
                dimension=dimension,
                evaluated_case_count=evaluated_case_count,
                passed_case_count=passed_case_count,
                failed_case_count=evaluated_case_count - passed_case_count,
                pass_rate=passed_case_count / evaluated_case_count,
            )
        )
    return tuple(summaries)
