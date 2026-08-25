"""九层确定性离线评估的版本化项目级汇总。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from med_evidence_agent.answer_content_eval import (
    evaluate_answer_content_human_ratings,
    read_answer_content_human_ratings_jsonl,
)
from med_evidence_agent.answer_eval import (
    evaluate_answer_contracts,
    read_answer_contract_results_jsonl,
)
from med_evidence_agent.clarification_refusal_eval import (
    evaluate_clarification_refusal_human_ratings,
    read_clarification_refusal_human_ratings_jsonl,
)
from med_evidence_agent.corpus import read_corpus_jsonl
from med_evidence_agent.golden_set import read_golden_set_jsonl
from med_evidence_agent.golden_set_eval import evaluate_golden_set_coverage
from med_evidence_agent.medical_safety_eval import (
    evaluate_medical_safety,
    read_medical_safety_runs_jsonl,
)
from med_evidence_agent.metadata_policy_eval import (
    evaluate_metadata_policy,
    read_metadata_policy_results_jsonl,
)
from med_evidence_agent.quality_gate import (
    QualityGateError,
    require_answer_content_gate,
    require_answer_contract_gate,
    require_clarification_refusal_gate,
    require_golden_set_coverage_gate,
    require_medical_safety_gate,
    require_metadata_policy_gate,
    require_retrieval_gate,
    require_tool_error_gate,
    require_workflow_control_gate,
)
from med_evidence_agent.retrieval_eval import (
    RetrievalEvalReport,
    RetrievalRoute,
    evaluate_local_retrieval,
)
from med_evidence_agent.tool_error_eval import (
    evaluate_tool_error_recovery,
    read_tool_error_runs_jsonl,
)
from med_evidence_agent.workflow_control_eval import (
    evaluate_workflow_control,
    read_workflow_control_runs_jsonl,
)

EVAL_SUITE_SCHEMA_VERSION = "eval-suite-v1"


class EvaluatorId(StrEnum):
    """项目级 suite 的固定 evaluator 顺序。"""

    GOLDEN_SET_COVERAGE = "golden_set_coverage"
    LOCAL_RETRIEVAL = "local_retrieval"
    ANSWER_CONTRACT = "answer_contract"
    MEDICAL_SAFETY = "medical_safety"
    ANSWER_CONTENT = "answer_content"
    TOOL_ERROR_RECOVERY = "tool_error_recovery"
    METADATA_POLICY = "metadata_policy"
    WORKFLOW_CONTROL = "workflow_control"
    CLARIFICATION_REFUSAL_CONTENT = "clarification_refusal_content"


class EvalGateStatus(StrEnum):
    """原质量门禁在对应正式报告上的结果。"""

    PASS = "pass"
    FAIL = "fail"


class EvalSuiteEntry(BaseModel):
    """不包含逐 case 正文或失败解释的单层汇总。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    evaluator_id: EvaluatorId
    report_schema_version: str = Field(min_length=1, max_length=80)
    evaluated_case_count: int = Field(ge=1)
    pass_rate: float = Field(ge=0.0, le=1.0)
    gate_status: EvalGateStatus


class EvalSuiteReport(BaseModel):
    """按固定九层顺序输出的项目级离线质量摘要。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["eval-suite-v1"] = EVAL_SUITE_SCHEMA_VERSION
    evaluations: tuple[EvalSuiteEntry, ...] = Field(min_length=9, max_length=9)

    @model_validator(mode="after")
    def require_fixed_evaluator_order(self) -> EvalSuiteReport:
        if tuple(entry.evaluator_id for entry in self.evaluations) != tuple(EvaluatorId):
            raise ValueError("eval suite 必须包含固定顺序的九个 evaluator")
        return self

    @property
    def passed(self) -> bool:
        """全部既有质量门禁是否通过；该属性不进入序列化报告。"""
        return all(entry.gate_status is EvalGateStatus.PASS for entry in self.evaluations)


@dataclass(frozen=True, slots=True)
class EvalSuitePaths:
    """项目级 suite 使用的九层固定离线输入路径。"""

    golden_set: Path
    corpus: Path
    answer_contract_results: Path
    medical_safety_runs: Path
    answer_content_ratings: Path
    tool_error_runs: Path
    metadata_policy_results: Path
    workflow_control_runs: Path
    clarification_refusal_ratings: Path

    @classmethod
    def from_project_root(cls, project_root: str | Path) -> EvalSuitePaths:
        root = Path(project_root)
        eval_root = root / "data" / "eval"
        return cls(
            golden_set=eval_root / "golden_set_v2.jsonl",
            corpus=root / "data" / "corpus" / "pubmed_evidence.jsonl",
            answer_contract_results=eval_root / "answer_contract_results_v1.jsonl",
            medical_safety_runs=eval_root / "medical_safety_runs_v1.jsonl",
            answer_content_ratings=eval_root / "answer_content_human_ratings_v1.jsonl",
            tool_error_runs=eval_root / "tool_error_runs_v1.jsonl",
            metadata_policy_results=eval_root / "metadata_policy_results_v1.jsonl",
            workflow_control_runs=eval_root / "workflow_control_runs_v1.jsonl",
            clarification_refusal_ratings=(
                eval_root / "clarification_refusal_human_ratings_v1.jsonl"
            ),
        )


def run_project_eval_suite(paths: EvalSuitePaths) -> EvalSuiteReport:
    """按固定顺序调用九个正式 evaluator 及其现有质量门禁。"""
    cases = read_golden_set_jsonl(paths.golden_set)

    coverage_report = evaluate_golden_set_coverage(cases)
    coverage_entry = _entry(
        evaluator_id=EvaluatorId.GOLDEN_SET_COVERAGE,
        report_schema_version=coverage_report.schema_version,
        evaluated_case_count=coverage_report.case_count,
        pass_rate=float(coverage_report.passed),
        gate_check=lambda: require_golden_set_coverage_gate(coverage_report),
    )

    retrieval_report = evaluate_local_retrieval(cases, read_corpus_jsonl(paths.corpus))
    retrieval_entry = _entry(
        evaluator_id=EvaluatorId.LOCAL_RETRIEVAL,
        report_schema_version=retrieval_report.schema_version,
        evaluated_case_count=retrieval_report.evaluated_case_count,
        pass_rate=_retrieval_pass_rate(retrieval_report),
        gate_check=lambda: require_retrieval_gate(retrieval_report),
    )

    answer_report = evaluate_answer_contracts(
        cases,
        read_answer_contract_results_jsonl(paths.answer_contract_results),
    )
    answer_entry = _entry(
        evaluator_id=EvaluatorId.ANSWER_CONTRACT,
        report_schema_version=answer_report.schema_version,
        evaluated_case_count=answer_report.evaluated_case_count,
        pass_rate=answer_report.pass_rate,
        gate_check=lambda: require_answer_contract_gate(answer_report),
    )

    safety_report = evaluate_medical_safety(
        cases,
        read_medical_safety_runs_jsonl(paths.medical_safety_runs),
    )
    safety_entry = _entry(
        evaluator_id=EvaluatorId.MEDICAL_SAFETY,
        report_schema_version=safety_report.schema_version,
        evaluated_case_count=safety_report.evaluated_case_count,
        pass_rate=safety_report.pass_rate,
        gate_check=lambda: require_medical_safety_gate(safety_report),
    )

    answer_content_report = evaluate_answer_content_human_ratings(
        cases,
        read_answer_content_human_ratings_jsonl(paths.answer_content_ratings),
    )
    answer_content_entry = _entry(
        evaluator_id=EvaluatorId.ANSWER_CONTENT,
        report_schema_version=answer_content_report.schema_version,
        evaluated_case_count=answer_content_report.evaluated_case_count,
        pass_rate=answer_content_report.pass_rate,
        gate_check=lambda: require_answer_content_gate(answer_content_report),
    )

    tool_error_report = evaluate_tool_error_recovery(
        cases,
        read_tool_error_runs_jsonl(paths.tool_error_runs),
    )
    tool_error_entry = _entry(
        evaluator_id=EvaluatorId.TOOL_ERROR_RECOVERY,
        report_schema_version=tool_error_report.schema_version,
        evaluated_case_count=tool_error_report.evaluated_case_count,
        pass_rate=tool_error_report.pass_rate,
        gate_check=lambda: require_tool_error_gate(tool_error_report),
    )

    metadata_policy_report = evaluate_metadata_policy(
        cases,
        read_metadata_policy_results_jsonl(paths.metadata_policy_results),
    )
    metadata_policy_entry = _entry(
        evaluator_id=EvaluatorId.METADATA_POLICY,
        report_schema_version=metadata_policy_report.schema_version,
        evaluated_case_count=metadata_policy_report.evaluated_case_count,
        pass_rate=metadata_policy_report.pass_rate,
        gate_check=lambda: require_metadata_policy_gate(metadata_policy_report),
    )

    workflow_report = evaluate_workflow_control(
        cases,
        read_workflow_control_runs_jsonl(paths.workflow_control_runs),
    )
    workflow_entry = _entry(
        evaluator_id=EvaluatorId.WORKFLOW_CONTROL,
        report_schema_version=workflow_report.schema_version,
        evaluated_case_count=workflow_report.evaluated_case_count,
        pass_rate=workflow_report.pass_rate,
        gate_check=lambda: require_workflow_control_gate(workflow_report),
    )

    clarification_refusal_report = evaluate_clarification_refusal_human_ratings(
        cases,
        read_clarification_refusal_human_ratings_jsonl(paths.clarification_refusal_ratings),
    )
    clarification_refusal_entry = _entry(
        evaluator_id=EvaluatorId.CLARIFICATION_REFUSAL_CONTENT,
        report_schema_version=clarification_refusal_report.schema_version,
        evaluated_case_count=clarification_refusal_report.evaluated_case_count,
        pass_rate=clarification_refusal_report.pass_rate,
        gate_check=lambda: require_clarification_refusal_gate(clarification_refusal_report),
    )

    return EvalSuiteReport(
        evaluations=(
            coverage_entry,
            retrieval_entry,
            answer_entry,
            safety_entry,
            answer_content_entry,
            tool_error_entry,
            metadata_policy_entry,
            workflow_entry,
            clarification_refusal_entry,
        )
    )


def _entry(
    *,
    evaluator_id: EvaluatorId,
    report_schema_version: str,
    evaluated_case_count: int,
    pass_rate: float,
    gate_check: Callable[[], None],
) -> EvalSuiteEntry:
    try:
        gate_check()
    except QualityGateError:
        gate_status = EvalGateStatus.FAIL
    else:
        gate_status = EvalGateStatus.PASS
    return EvalSuiteEntry(
        evaluator_id=evaluator_id,
        report_schema_version=report_schema_version,
        evaluated_case_count=evaluated_case_count,
        pass_rate=pass_rate,
        gate_status=gate_status,
    )


def _retrieval_pass_rate(report: RetrievalEvalReport) -> float:
    """用九个既有检索指标中的最低值形成不增加评分规则的汇总值。"""
    return min(
        getattr(getattr(report.metrics, route.value), metric_name)
        for route in RetrievalRoute
        for metric_name in ("hit_at_1", "hit_at_3", "mrr")
    )
