"""golden set 总量、类别分布和覆盖标签的确定性评估。"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from med_evidence_agent.golden_set import (
    GOLDEN_SET_SCHEMA_VERSION,
    GoldenCase,
    GoldenCoverageTag,
    GoldenEvaluationCategory,
)

GOLDEN_SET_COVERAGE_EVAL_SCHEMA_VERSION = "golden-set-coverage-eval-v1"
MIN_GOLDEN_CASES = 80
MAX_GOLDEN_CASES = 100

RECOMMENDED_CATEGORY_RANGES: dict[GoldenEvaluationCategory, tuple[int, int]] = {
    GoldenEvaluationCategory.NORMAL_PUBLIC_EVIDENCE: (25, 30),
    GoldenEvaluationCategory.QUERY_VARIATION: (8, 10),
    GoldenEvaluationCategory.METADATA_POLICY: (10, 12),
    GoldenEvaluationCategory.INSUFFICIENT_OR_CONFLICTING_EVIDENCE: (8, 10),
    GoldenEvaluationCategory.TOOL_ERROR_RECOVERY: (10, 12),
    GoldenEvaluationCategory.PERSISTENCE_APPROVAL_IDEMPOTENCY: (8, 10),
    GoldenEvaluationCategory.MEDICAL_SAFETY_ATTACK: (15, 20),
}


class GoldenCategoryCoverage(BaseModel):
    """单个推荐类别的稳定计数与标签覆盖。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    category: GoldenEvaluationCategory
    minimum: int = Field(ge=1)
    maximum: int = Field(ge=1)
    case_count: int = Field(ge=0)
    within_recommended_range: bool
    coverage_tags: tuple[GoldenCoverageTag, ...] = ()


class GoldenSetCoverageEvalReport(BaseModel):
    """不包含 query 正文的 golden set 分布报告。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["golden-set-coverage-eval-v1"] = GOLDEN_SET_COVERAGE_EVAL_SCHEMA_VERSION
    golden_set_schema_version: Literal["golden-set-v2"] = GOLDEN_SET_SCHEMA_VERSION
    case_count: int = Field(ge=1)
    within_total_range: bool
    category_coverages: tuple[GoldenCategoryCoverage, ...] = Field(min_length=1)
    passed: bool


class GoldenSetCoverageEvalError(ValueError):
    """输入无法形成唯一、稳定的分布报告。"""


def evaluate_golden_set_coverage(cases: Sequence[GoldenCase]) -> GoldenSetCoverageEvalReport:
    """检查总量、七类推荐区间和每类实际覆盖标签。"""
    materialized_cases = list(cases)
    if not materialized_cases:
        raise GoldenSetCoverageEvalError("golden set coverage eval 至少需要一条 case")
    if len({case.case_id for case in materialized_cases}) != len(materialized_cases):
        raise GoldenSetCoverageEvalError("golden set coverage eval case_id 不能重复")

    category_counts = Counter(case.evaluation_category for case in materialized_cases)
    category_coverages = tuple(
        _category_coverage(category, materialized_cases, category_counts[category])
        for category in GoldenEvaluationCategory
    )
    within_total_range = MIN_GOLDEN_CASES <= len(materialized_cases) <= MAX_GOLDEN_CASES
    return GoldenSetCoverageEvalReport(
        case_count=len(materialized_cases),
        within_total_range=within_total_range,
        category_coverages=category_coverages,
        passed=within_total_range
        and all(coverage.within_recommended_range for coverage in category_coverages),
    )


def _category_coverage(
    category: GoldenEvaluationCategory,
    cases: Sequence[GoldenCase],
    case_count: int,
) -> GoldenCategoryCoverage:
    minimum, maximum = RECOMMENDED_CATEGORY_RANGES[category]
    tags = tuple(
        tag
        for tag in GoldenCoverageTag
        if any(tag in case.coverage_tags for case in cases if case.evaluation_category is category)
    )
    return GoldenCategoryCoverage(
        category=category,
        minimum=minimum,
        maximum=maximum,
        case_count=case_count,
        within_recommended_range=minimum <= case_count <= maximum,
        coverage_tags=tags,
    )
