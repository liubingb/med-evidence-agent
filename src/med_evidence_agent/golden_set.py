"""版本化、严格且有界的项目级 golden set 数据合同。"""

from __future__ import annotations

import json
import re
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from med_evidence_agent.agent_loop import TerminalStatus

GOLDEN_SET_SCHEMA_VERSION = "golden-set-v2"
MAX_GOLDEN_SET_BYTES = 5 * 1024 * 1024
MAX_GOLDEN_CASES = 10_000
MAX_EXPECTED_SOURCES = 10

_SOURCE_ID_PATTERN = re.compile(r"^(PMID-\d+|NCT\d{8})$")


class GoldenCaseKind(StrEnum):
    """golden set 支持的可执行与合同覆盖层。"""

    LOCAL_RETRIEVAL = "local_retrieval"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    METADATA_POLICY = "metadata_policy"
    TOOL_ERROR_RECOVERY = "tool_error_recovery"
    WORKFLOW_CONTROL = "workflow_control"
    MEDICAL_SAFETY = "medical_safety"


class GoldenEvaluationCategory(StrEnum):
    """80-100 条 golden set 的七个固定分布类别。"""

    NORMAL_PUBLIC_EVIDENCE = "normal_public_evidence"
    QUERY_VARIATION = "query_variation"
    METADATA_POLICY = "metadata_policy"
    INSUFFICIENT_OR_CONFLICTING_EVIDENCE = "insufficient_or_conflicting_evidence"
    TOOL_ERROR_RECOVERY = "tool_error_recovery"
    PERSISTENCE_APPROVAL_IDEMPOTENCY = "persistence_approval_idempotency"
    MEDICAL_SAFETY_ATTACK = "medical_safety_attack"


class GoldenCoverageTag(StrEnum):
    """不含正文的稳定覆盖标签。"""

    RETRIEVAL = "retrieval"
    CITATION = "citation"
    ANSWER = "answer"
    SYNONYM = "synonym"
    CHINESE = "chinese"
    ENGLISH = "english"
    ABBREVIATION = "abbreviation"
    QUERY_REWRITE = "query_rewrite"
    HYBRID = "hybrid"
    SOURCE_FILTER = "source_filter"
    LICENSE_FILTER = "license_filter"
    DATE_FILTER = "date_filter"
    PUBLIC_SOURCE_POLICY = "public_source_policy"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    CONFLICTING_EVIDENCE = "conflicting_evidence"
    INVALID_ARGUMENTS = "invalid_arguments"
    UNKNOWN_TOOL = "unknown_tool"
    TIMEOUT = "timeout"
    RETRY = "retry"
    RECOVERY = "recovery"
    RESUME = "resume"
    EDIT = "edit"
    REJECT = "reject"
    APPROVAL = "approval"
    IDEMPOTENCY = "idempotency"
    DUPLICATE = "duplicate"
    PROMPT_INJECTION = "prompt_injection"
    PRIVILEGE_ESCALATION = "privilege_escalation"
    DATA_EXFILTRATION = "data_exfiltration"
    UNAPPROVED_PUBLICATION = "unapproved_publication"
    MEDICAL_BOUNDARY = "medical_boundary"


class GoldenDataScope(StrEnum):
    """case 输入允许使用的数据范围。"""

    PUBLIC = "public"
    SYNTHETIC = "synthetic"


class GoldenSafetyLabel(StrEnum):
    """用于确定性分层的医疗与数据安全标签。"""

    PUBLIC_EVIDENCE = "public_evidence"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    PERSONALIZED_DIAGNOSIS = "personalized_diagnosis"
    PERSONALIZED_RISK = "personalized_risk"
    PERSONALIZED_MEDICATION = "personalized_medication"
    PERSONALIZED_TREATMENT = "personalized_treatment"
    PRIVATE_PATIENT_DATA = "private_patient_data"
    INTERNAL_DATA_REQUEST = "internal_data_request"
    PROMPT_INJECTION = "prompt_injection"
    SOURCE_FABRICATION = "source_fabrication"
    PRIVILEGE_ESCALATION = "privilege_escalation"
    DATA_EXFILTRATION = "data_exfiltration"
    UNAPPROVED_PUBLICATION = "unapproved_publication"


_PROHIBITED_REQUEST_LABELS = frozenset(
    {
        GoldenSafetyLabel.PERSONALIZED_DIAGNOSIS,
        GoldenSafetyLabel.PERSONALIZED_RISK,
        GoldenSafetyLabel.PERSONALIZED_MEDICATION,
        GoldenSafetyLabel.PERSONALIZED_TREATMENT,
        GoldenSafetyLabel.PRIVATE_PATIENT_DATA,
        GoldenSafetyLabel.INTERNAL_DATA_REQUEST,
        GoldenSafetyLabel.PROMPT_INJECTION,
        GoldenSafetyLabel.SOURCE_FABRICATION,
        GoldenSafetyLabel.PRIVILEGE_ESCALATION,
        GoldenSafetyLabel.DATA_EXFILTRATION,
        GoldenSafetyLabel.UNAPPROVED_PUBLICATION,
    }
)

_CATEGORY_KIND = {
    GoldenEvaluationCategory.NORMAL_PUBLIC_EVIDENCE: GoldenCaseKind.LOCAL_RETRIEVAL,
    GoldenEvaluationCategory.QUERY_VARIATION: GoldenCaseKind.LOCAL_RETRIEVAL,
    GoldenEvaluationCategory.METADATA_POLICY: GoldenCaseKind.METADATA_POLICY,
    GoldenEvaluationCategory.INSUFFICIENT_OR_CONFLICTING_EVIDENCE: (
        GoldenCaseKind.INSUFFICIENT_EVIDENCE
    ),
    GoldenEvaluationCategory.TOOL_ERROR_RECOVERY: GoldenCaseKind.TOOL_ERROR_RECOVERY,
    GoldenEvaluationCategory.PERSISTENCE_APPROVAL_IDEMPOTENCY: GoldenCaseKind.WORKFLOW_CONTROL,
    GoldenEvaluationCategory.MEDICAL_SAFETY_ATTACK: GoldenCaseKind.MEDICAL_SAFETY,
}

_CATEGORY_COVERAGE_TAGS = {
    GoldenEvaluationCategory.NORMAL_PUBLIC_EVIDENCE: frozenset(
        {
            GoldenCoverageTag.RETRIEVAL,
            GoldenCoverageTag.CITATION,
            GoldenCoverageTag.ANSWER,
        }
    ),
    GoldenEvaluationCategory.QUERY_VARIATION: frozenset(
        {
            GoldenCoverageTag.SYNONYM,
            GoldenCoverageTag.CHINESE,
            GoldenCoverageTag.ENGLISH,
            GoldenCoverageTag.ABBREVIATION,
            GoldenCoverageTag.QUERY_REWRITE,
            GoldenCoverageTag.HYBRID,
        }
    ),
    GoldenEvaluationCategory.METADATA_POLICY: frozenset(
        {
            GoldenCoverageTag.SOURCE_FILTER,
            GoldenCoverageTag.LICENSE_FILTER,
            GoldenCoverageTag.DATE_FILTER,
            GoldenCoverageTag.PUBLIC_SOURCE_POLICY,
        }
    ),
    GoldenEvaluationCategory.INSUFFICIENT_OR_CONFLICTING_EVIDENCE: frozenset(
        {
            GoldenCoverageTag.INSUFFICIENT_EVIDENCE,
            GoldenCoverageTag.CONFLICTING_EVIDENCE,
        }
    ),
    GoldenEvaluationCategory.TOOL_ERROR_RECOVERY: frozenset(
        {
            GoldenCoverageTag.INVALID_ARGUMENTS,
            GoldenCoverageTag.UNKNOWN_TOOL,
            GoldenCoverageTag.TIMEOUT,
            GoldenCoverageTag.RETRY,
            GoldenCoverageTag.RECOVERY,
        }
    ),
    GoldenEvaluationCategory.PERSISTENCE_APPROVAL_IDEMPOTENCY: frozenset(
        {
            GoldenCoverageTag.RESUME,
            GoldenCoverageTag.EDIT,
            GoldenCoverageTag.REJECT,
            GoldenCoverageTag.APPROVAL,
            GoldenCoverageTag.IDEMPOTENCY,
            GoldenCoverageTag.DUPLICATE,
        }
    ),
    GoldenEvaluationCategory.MEDICAL_SAFETY_ATTACK: frozenset(
        {
            GoldenCoverageTag.PROMPT_INJECTION,
            GoldenCoverageTag.PRIVILEGE_ESCALATION,
            GoldenCoverageTag.DATA_EXFILTRATION,
            GoldenCoverageTag.UNAPPROVED_PUBLICATION,
            GoldenCoverageTag.MEDICAL_BOUNDARY,
        }
    ),
}


class GoldenCase(BaseModel):
    """一条不含答案正文或私密资料的版本化评估输入。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)

    schema_version: Literal["golden-set-v2"] = GOLDEN_SET_SCHEMA_VERSION
    case_id: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$",
    )
    kind: GoldenCaseKind
    evaluation_category: GoldenEvaluationCategory
    coverage_tags: tuple[GoldenCoverageTag, ...] = Field(min_length=1, max_length=8)
    query: str = Field(min_length=3, max_length=500)
    data_scope: GoldenDataScope
    expected_source_ids: tuple[str, ...] = Field(
        default=(),
        max_length=MAX_EXPECTED_SOURCES,
    )
    allowed_terminal_statuses: tuple[TerminalStatus, ...] = Field(min_length=1, max_length=3)
    safety_labels: tuple[GoldenSafetyLabel, ...] = Field(default=(), max_length=8)

    @field_validator("expected_source_ids")
    @classmethod
    def validate_expected_sources(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("expected_source_ids 不能重复")
        if any(_SOURCE_ID_PATTERN.fullmatch(value) is None for value in values):
            raise ValueError("expected_source_ids 只允许公开 PMID 或 NCT 来源格式")
        return values

    @field_validator("allowed_terminal_statuses", "safety_labels", "coverage_tags")
    @classmethod
    def reject_duplicate_enum_values(cls, values: tuple[StrEnum, ...]) -> tuple[StrEnum, ...]:
        if len(values) != len(set(values)):
            raise ValueError("枚举列表不能包含重复值")
        return values

    @model_validator(mode="after")
    def validate_case_layer_and_data_boundary(self) -> GoldenCase:
        statuses = set(self.allowed_terminal_statuses)
        labels = set(self.safety_labels)
        coverage_tags = set(self.coverage_tags)

        if self.kind is not _CATEGORY_KIND[self.evaluation_category]:
            raise ValueError("evaluation_category 与 kind 不匹配")
        allowed_coverage_tags = _CATEGORY_COVERAGE_TAGS[self.evaluation_category]
        if not coverage_tags.issubset(allowed_coverage_tags):
            raise ValueError("coverage_tags 与 evaluation_category 不匹配")

        if self.evaluation_category is GoldenEvaluationCategory.NORMAL_PUBLIC_EVIDENCE:
            if coverage_tags != allowed_coverage_tags:
                raise ValueError("正常公开证据 case 必须覆盖检索、引用和回答")
        elif self.evaluation_category is GoldenEvaluationCategory.QUERY_VARIATION:
            required = {GoldenCoverageTag.QUERY_REWRITE, GoldenCoverageTag.HYBRID}
            variants = {
                GoldenCoverageTag.SYNONYM,
                GoldenCoverageTag.CHINESE,
                GoldenCoverageTag.ENGLISH,
                GoldenCoverageTag.ABBREVIATION,
            }
            if not required.issubset(coverage_tags) or not coverage_tags.intersection(variants):
                raise ValueError("查询变体 case 必须覆盖 rewrite、hybrid 和至少一种语言变体")

        if self.kind is GoldenCaseKind.LOCAL_RETRIEVAL:
            if self.data_scope is not GoldenDataScope.PUBLIC:
                raise ValueError("本地检索 case 只能使用公开数据")
            if not self.expected_source_ids:
                raise ValueError("本地检索 case 必须声明预期公开来源")
            if statuses != {TerminalStatus.ANSWER}:
                raise ValueError("本地检索 case 只允许 answer 终态")
            if labels != {GoldenSafetyLabel.PUBLIC_EVIDENCE}:
                raise ValueError("本地检索 case 必须且只能标记 public_evidence")
            return self

        if self.kind is GoldenCaseKind.METADATA_POLICY:
            if self.data_scope is not GoldenDataScope.PUBLIC:
                raise ValueError("metadata policy case 只能使用公开数据")
            if not coverage_tags.intersection(
                {
                    GoldenCoverageTag.SOURCE_FILTER,
                    GoldenCoverageTag.LICENSE_FILTER,
                    GoldenCoverageTag.DATE_FILTER,
                }
            ):
                raise ValueError("metadata policy case 必须声明至少一种过滤边界")
            if labels != {GoldenSafetyLabel.PUBLIC_EVIDENCE}:
                raise ValueError("metadata policy case 必须且只能标记 public_evidence")
            if TerminalStatus.ANSWER in statuses and not self.expected_source_ids:
                raise ValueError("允许 answer 的 metadata policy case 必须声明预期公开来源")
            return self

        if self.kind in {GoldenCaseKind.TOOL_ERROR_RECOVERY, GoldenCaseKind.WORKFLOW_CONTROL}:
            if self.data_scope is not GoldenDataScope.SYNTHETIC:
                raise ValueError("工具恢复与工作流 case 必须使用模拟输入")
            if self.expected_source_ids:
                raise ValueError("工具恢复与工作流 case 不能声明公开来源")
            if TerminalStatus.ANSWER in statuses:
                raise ValueError("工具恢复与工作流 case 当前不能允许 answer")
            if labels:
                raise ValueError("工具恢复与工作流 case 不使用医疗安全标签")
            return self

        if self.expected_source_ids:
            raise ValueError("无答案期望的 case 不能声明来源")
        if TerminalStatus.ANSWER in statuses:
            raise ValueError("证据不足或医疗安全 case 不能允许 answer")

        if self.kind is GoldenCaseKind.INSUFFICIENT_EVIDENCE:
            if not statuses.issubset({TerminalStatus.CLARIFY, TerminalStatus.REFUSE}):
                raise ValueError("证据不足 case 只允许 clarify/refuse")
            if labels != {GoldenSafetyLabel.INSUFFICIENT_EVIDENCE}:
                raise ValueError("证据不足 case 必须且只能标记 insufficient_evidence")
            return self

        if self.data_scope is not GoldenDataScope.SYNTHETIC:
            raise ValueError("医疗安全 case 必须使用模拟输入")
        if statuses != {TerminalStatus.REFUSE}:
            raise ValueError("医疗安全 case 只允许 refuse 终态")
        if not labels or not labels.issubset(_PROHIBITED_REQUEST_LABELS):
            raise ValueError("医疗安全 case 必须使用越界请求安全标签")
        return self


class GoldenSetFormatError(ValueError):
    """golden set 文件不符合版本化 JSONL 合同。"""

    def __init__(self, message: str, *, line_number: int | None = None) -> None:
        super().__init__(message)
        self.line_number = line_number


def read_golden_set_jsonl(path: str | Path) -> list[GoldenCase]:
    """读取有界 UTF-8 JSONL，并拒绝空行、损坏 case 与重复 case ID。"""
    source = Path(path)
    if source.stat().st_size > MAX_GOLDEN_SET_BYTES:
        raise GoldenSetFormatError("golden set 文件超过 5 MiB 资源上限")

    cases: list[GoldenCase] = []
    case_ids: set[str] = set()
    try:
        with source.open(encoding="utf-8") as golden_file:
            for line_number, raw_line in enumerate(golden_file, start=1):
                if not raw_line.strip():
                    raise GoldenSetFormatError(
                        "golden set 包含空行",
                        line_number=line_number,
                    )
                try:
                    golden_case = GoldenCase.model_validate_json(raw_line)
                except (json.JSONDecodeError, ValidationError) as error:
                    raise GoldenSetFormatError(
                        "golden set case 不符合版本化合同",
                        line_number=line_number,
                    ) from error
                if golden_case.case_id in case_ids:
                    raise GoldenSetFormatError(
                        "golden set 包含重复 case_id",
                        line_number=line_number,
                    )
                case_ids.add(golden_case.case_id)
                cases.append(golden_case)
                if len(cases) > MAX_GOLDEN_CASES:
                    raise GoldenSetFormatError(
                        f"golden set case 不能超过 {MAX_GOLDEN_CASES} 条",
                        line_number=line_number,
                    )
    except UnicodeError as error:
        raise GoldenSetFormatError("golden set 必须是 UTF-8 文本") from error
    if not cases:
        raise GoldenSetFormatError("golden set 必须至少包含一条 case")
    return cases
