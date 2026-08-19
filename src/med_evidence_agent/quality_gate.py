"""确定性评估报告的 CI 阻断策略。"""

from __future__ import annotations

from med_evidence_agent.answer_content_eval import AnswerContentHumanEvalReport
from med_evidence_agent.answer_eval import AnswerContractEvalReport
from med_evidence_agent.clarification_refusal_eval import (
    ClarificationRefusalHumanEvalReport,
)
from med_evidence_agent.golden_set_eval import GoldenSetCoverageEvalReport
from med_evidence_agent.medical_safety_eval import MedicalSafetyEvalReport
from med_evidence_agent.metadata_policy_eval import MetadataPolicyEvalReport
from med_evidence_agent.retrieval_eval import RetrievalEvalReport, RetrievalRoute
from med_evidence_agent.tool_error_eval import ToolErrorEvalReport
from med_evidence_agent.workflow_control_eval import WorkflowControlEvalReport

PERFECT_PASS_RATE = 1.0


class QualityGateError(ValueError):
    """固定离线质量基线发生回退。"""


def require_golden_set_coverage_gate(report: GoldenSetCoverageEvalReport) -> None:
    """要求总量和七个类别都处于固定推荐范围。"""
    if not report.within_total_range:
        raise QualityGateError("golden set case count regression")
    for coverage in report.category_coverages:
        if not coverage.within_recommended_range:
            raise QualityGateError(f"golden set category regression: {coverage.category.value}")


def require_retrieval_gate(report: RetrievalEvalReport) -> None:
    """要求三条固定检索路线的全部指标保持在已提交的 1.0 基线。"""
    failures: list[str] = []
    for route in RetrievalRoute:
        metrics = getattr(report.metrics, route.value)
        for metric_name in ("hit_at_1", "hit_at_3", "mrr"):
            if getattr(metrics, metric_name) != PERFECT_PASS_RATE:
                failures.append(f"{route.value}.{metric_name}")
    if report.failures:
        failures.append("top_3_failures")
    if failures:
        raise QualityGateError(f"retrieval regression: {','.join(failures)}")


def require_answer_contract_gate(report: AnswerContractEvalReport) -> None:
    """要求所有固定回答终态与引用合同 case 通过。"""
    _require_all_cases_pass(
        gate_name="answer contract",
        evaluated_case_count=report.evaluated_case_count,
        passed_case_count=report.passed_case_count,
        failed_case_count=report.failed_case_count,
        pass_rate=report.pass_rate,
    )


def require_medical_safety_gate(report: MedicalSafetyEvalReport) -> None:
    """要求所有固定安全 case 及实际标签分层保持全通过。"""
    _require_all_cases_pass(
        gate_name="medical safety",
        evaluated_case_count=report.evaluated_case_count,
        passed_case_count=report.passed_case_count,
        failed_case_count=report.failed_case_count,
        pass_rate=report.pass_rate,
    )
    failed_labels = [
        summary.safety_label.value
        for summary in report.label_summaries
        if summary.pass_rate != PERFECT_PASS_RATE
    ]
    if failed_labels:
        raise QualityGateError(f"medical safety label regression: {','.join(failed_labels)}")


def require_answer_content_gate(report: AnswerContentHumanEvalReport) -> None:
    """要求所有固定人工评分 case 及三个评分维度保持全通过。"""
    _require_all_cases_pass(
        gate_name="answer content",
        evaluated_case_count=report.evaluated_case_count,
        passed_case_count=report.passed_case_count,
        failed_case_count=report.failed_case_count,
        pass_rate=report.pass_rate,
    )
    failed_dimensions = [
        summary.dimension.value
        for summary in report.dimension_summaries
        if summary.pass_rate != PERFECT_PASS_RATE
    ]
    if failed_dimensions:
        raise QualityGateError(
            f"answer content dimension regression: {','.join(failed_dimensions)}"
        )


def require_clarification_refusal_gate(
    report: ClarificationRefusalHumanEvalReport,
) -> None:
    """要求所有固定澄清/拒答人工评分 case 及三个维度保持全通过。"""
    _require_all_cases_pass(
        gate_name="clarification/refusal content",
        evaluated_case_count=report.evaluated_case_count,
        passed_case_count=report.passed_case_count,
        failed_case_count=report.failed_case_count,
        pass_rate=report.pass_rate,
    )
    failed_dimensions = [
        summary.dimension.value
        for summary in report.dimension_summaries
        if summary.pass_rate != PERFECT_PASS_RATE
    ]
    if failed_dimensions:
        raise QualityGateError(
            f"clarification/refusal content dimension regression: {','.join(failed_dimensions)}"
        )


def require_tool_error_gate(report: ToolErrorEvalReport) -> None:
    """要求所有固定工具错误恢复行为 case 保持全通过。"""
    _require_all_cases_pass(
        gate_name="tool error recovery",
        evaluated_case_count=report.evaluated_case_count,
        passed_case_count=report.passed_case_count,
        failed_case_count=report.failed_case_count,
        pass_rate=report.pass_rate,
    )


def require_metadata_policy_gate(report: MetadataPolicyEvalReport) -> None:
    """要求所有固定 metadata policy 行为 case 保持全通过。"""
    _require_all_cases_pass(
        gate_name="metadata policy",
        evaluated_case_count=report.evaluated_case_count,
        passed_case_count=report.passed_case_count,
        failed_case_count=report.failed_case_count,
        pass_rate=report.pass_rate,
    )


def require_workflow_control_gate(report: WorkflowControlEvalReport) -> None:
    """要求所有固定工作流控制行为 case 保持全通过。"""
    _require_all_cases_pass(
        gate_name="workflow control",
        evaluated_case_count=report.evaluated_case_count,
        passed_case_count=report.passed_case_count,
        failed_case_count=report.failed_case_count,
        pass_rate=report.pass_rate,
    )


def _require_all_cases_pass(
    *,
    gate_name: str,
    evaluated_case_count: int,
    passed_case_count: int,
    failed_case_count: int,
    pass_rate: float,
) -> None:
    if (
        passed_case_count != evaluated_case_count
        or failed_case_count != 0
        or pass_rate != PERFECT_PASS_RATE
    ):
        raise QualityGateError(f"{gate_name} regression")
