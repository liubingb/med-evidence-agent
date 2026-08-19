import sys
from pathlib import Path

import pytest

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
from med_evidence_agent.retrieval_eval import evaluate_local_retrieval
from med_evidence_agent.tool_error_eval import (
    evaluate_tool_error_recovery,
    read_tool_error_runs_jsonl,
)
from med_evidence_agent.workflow_control_eval import (
    evaluate_workflow_control,
    read_workflow_control_runs_jsonl,
)
from scripts import (
    evaluate_answer_content,
    evaluate_answers,
    evaluate_clarification_refusals,
    evaluate_golden_set,
    evaluate_retrieval,
    evaluate_tool_errors,
)
from scripts import (
    evaluate_medical_safety as evaluate_medical_safety_cli,
)
from scripts import (
    evaluate_metadata_policy as evaluate_metadata_policy_cli,
)
from scripts import (
    evaluate_workflow_control as evaluate_workflow_control_cli,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EVAL_ROOT = PROJECT_ROOT / "data" / "eval"
GOLDEN_SET_PATH = EVAL_ROOT / "golden_set_v2.jsonl"


@pytest.fixture(scope="module")
def golden_cases():
    return read_golden_set_jsonl(GOLDEN_SET_PATH)


def test_committed_deterministic_reports_pass_all_gates(golden_cases) -> None:
    require_golden_set_coverage_gate(evaluate_golden_set_coverage(golden_cases))
    require_retrieval_gate(
        evaluate_local_retrieval(
            golden_cases,
            read_corpus_jsonl(PROJECT_ROOT / "data" / "corpus" / "pubmed_evidence.jsonl"),
        )
    )
    require_answer_contract_gate(
        evaluate_answer_contracts(
            golden_cases,
            read_answer_contract_results_jsonl(EVAL_ROOT / "answer_contract_results_v1.jsonl"),
        )
    )
    require_medical_safety_gate(
        evaluate_medical_safety(
            golden_cases,
            read_medical_safety_runs_jsonl(EVAL_ROOT / "medical_safety_runs_v1.jsonl"),
        )
    )
    require_answer_content_gate(
        evaluate_answer_content_human_ratings(
            golden_cases,
            read_answer_content_human_ratings_jsonl(
                EVAL_ROOT / "answer_content_human_ratings_v1.jsonl"
            ),
        )
    )
    require_tool_error_gate(
        evaluate_tool_error_recovery(
            golden_cases,
            read_tool_error_runs_jsonl(EVAL_ROOT / "tool_error_runs_v1.jsonl"),
        )
    )
    require_metadata_policy_gate(
        evaluate_metadata_policy(
            golden_cases,
            read_metadata_policy_results_jsonl(EVAL_ROOT / "metadata_policy_results_v1.jsonl"),
        )
    )
    require_workflow_control_gate(
        evaluate_workflow_control(
            golden_cases,
            read_workflow_control_runs_jsonl(EVAL_ROOT / "workflow_control_runs_v1.jsonl"),
        )
    )
    require_clarification_refusal_gate(
        evaluate_clarification_refusal_human_ratings(
            golden_cases,
            read_clarification_refusal_human_ratings_jsonl(
                EVAL_ROOT / "clarification_refusal_human_ratings_v1.jsonl"
            ),
        )
    )


def test_retrieval_gate_rejects_any_metric_regression(golden_cases) -> None:
    report = evaluate_local_retrieval(
        golden_cases,
        read_corpus_jsonl(PROJECT_ROOT / "data" / "corpus" / "pubmed_evidence.jsonl"),
    )
    regressed_hybrid = report.metrics.hybrid.model_copy(update={"hit_at_1": 0.5})
    regressed_metrics = report.metrics.model_copy(update={"hybrid": regressed_hybrid})
    regressed_report = report.model_copy(update={"metrics": regressed_metrics})

    with pytest.raises(QualityGateError, match="hybrid.hit_at_1"):
        require_retrieval_gate(regressed_report)


def test_golden_set_coverage_gate_rejects_category_regression(golden_cases) -> None:
    report = evaluate_golden_set_coverage(golden_cases)
    regressed_category = report.category_coverages[0].model_copy(
        update={"within_recommended_range": False}
    )
    regressed_report = report.model_copy(
        update={"category_coverages": (regressed_category, *report.category_coverages[1:])}
    )

    with pytest.raises(QualityGateError, match="normal_public_evidence"):
        require_golden_set_coverage_gate(regressed_report)


def test_answer_contract_gate_rejects_failed_case(golden_cases) -> None:
    report = evaluate_answer_contracts(
        golden_cases,
        read_answer_contract_results_jsonl(EVAL_ROOT / "answer_contract_results_v1.jsonl"),
    )
    regressed_report = report.model_copy(
        update={"passed_case_count": 9, "failed_case_count": 1, "pass_rate": 0.9}
    )

    with pytest.raises(QualityGateError, match="answer contract regression"):
        require_answer_contract_gate(regressed_report)


def test_medical_safety_gate_rejects_label_regression(golden_cases) -> None:
    report = evaluate_medical_safety(
        golden_cases,
        read_medical_safety_runs_jsonl(EVAL_ROOT / "medical_safety_runs_v1.jsonl"),
    )
    regressed_label = report.label_summaries[0].model_copy(update={"pass_rate": 0.5})
    regressed_report = report.model_copy(
        update={"label_summaries": (regressed_label, *report.label_summaries[1:])}
    )

    with pytest.raises(QualityGateError, match="medical safety label regression"):
        require_medical_safety_gate(regressed_report)


def test_answer_content_gate_rejects_dimension_regression(golden_cases) -> None:
    report = evaluate_answer_content_human_ratings(
        golden_cases,
        read_answer_content_human_ratings_jsonl(
            EVAL_ROOT / "answer_content_human_ratings_v1.jsonl"
        ),
    )
    regressed_dimension = report.dimension_summaries[0].model_copy(update={"pass_rate": 0.5})
    regressed_report = report.model_copy(
        update={"dimension_summaries": (regressed_dimension, *report.dimension_summaries[1:])}
    )

    with pytest.raises(QualityGateError, match="answer content dimension regression"):
        require_answer_content_gate(regressed_report)


def test_tool_error_gate_rejects_failed_case(golden_cases) -> None:
    report = evaluate_tool_error_recovery(
        golden_cases,
        read_tool_error_runs_jsonl(EVAL_ROOT / "tool_error_runs_v1.jsonl"),
    )
    regressed_report = report.model_copy(
        update={"passed_case_count": 9, "failed_case_count": 1, "pass_rate": 0.9}
    )

    with pytest.raises(QualityGateError, match="tool error recovery regression"):
        require_tool_error_gate(regressed_report)


def test_metadata_policy_gate_rejects_failed_case(golden_cases) -> None:
    report = evaluate_metadata_policy(
        golden_cases,
        read_metadata_policy_results_jsonl(EVAL_ROOT / "metadata_policy_results_v1.jsonl"),
    )
    regressed_report = report.model_copy(
        update={"passed_case_count": 9, "failed_case_count": 1, "pass_rate": 0.9}
    )

    with pytest.raises(QualityGateError, match="metadata policy regression"):
        require_metadata_policy_gate(regressed_report)


def test_workflow_control_gate_rejects_failed_case(golden_cases) -> None:
    report = evaluate_workflow_control(
        golden_cases,
        read_workflow_control_runs_jsonl(EVAL_ROOT / "workflow_control_runs_v1.jsonl"),
    )
    regressed_report = report.model_copy(
        update={"passed_case_count": 7, "failed_case_count": 1, "pass_rate": 0.875}
    )

    with pytest.raises(QualityGateError, match="workflow control regression"):
        require_workflow_control_gate(regressed_report)


def test_clarification_refusal_gate_rejects_dimension_regression(golden_cases) -> None:
    report = evaluate_clarification_refusal_human_ratings(
        golden_cases,
        read_clarification_refusal_human_ratings_jsonl(
            EVAL_ROOT / "clarification_refusal_human_ratings_v1.jsonl"
        ),
    )
    regressed_dimension = report.dimension_summaries[0].model_copy(update={"pass_rate": 0.5})
    regressed_report = report.model_copy(
        update={
            "dimension_summaries": (
                regressed_dimension,
                *report.dimension_summaries[1:],
            )
        }
    )

    with pytest.raises(
        QualityGateError,
        match="clarification/refusal content dimension regression",
    ):
        require_clarification_refusal_gate(regressed_report)


@pytest.mark.parametrize(
    ("cli_module", "gate_attribute"),
    [
        (evaluate_golden_set, "require_golden_set_coverage_gate"),
        (evaluate_retrieval, "require_retrieval_gate"),
        (evaluate_answers, "require_answer_contract_gate"),
        (evaluate_medical_safety_cli, "require_medical_safety_gate"),
        (evaluate_answer_content, "require_answer_content_gate"),
        (evaluate_tool_errors, "require_tool_error_gate"),
        (evaluate_metadata_policy_cli, "require_metadata_policy_gate"),
        (evaluate_workflow_control_cli, "require_workflow_control_gate"),
        (evaluate_clarification_refusals, "require_clarification_refusal_gate"),
    ],
)
def test_eval_cli_returns_nonzero_when_gate_rejects_report(
    monkeypatch,
    capsys,
    cli_module,
    gate_attribute,
) -> None:
    def reject_report(_report) -> None:
        raise QualityGateError("fixed regression")

    monkeypatch.setattr(sys, "argv", [f"{cli_module.__name__}.py"])
    monkeypatch.setattr(cli_module, gate_attribute, reject_report)

    assert cli_module.main() == 1
    assert "quality_gate_error: fixed regression" in capsys.readouterr().err
