import json
from pathlib import Path

import pytest

from med_evidence_agent.agent_loop import AgentRunStatus
from med_evidence_agent.agent_service import AgentAnalysisResult, AgentStepResult
from med_evidence_agent.project_demo import (
    DemoScenario,
    ProjectDemoError,
    build_live_project_demo_report,
    require_project_demo_passed,
    run_offline_project_demo,
)

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_CORPUS_PATH = ROOT / "data" / "corpus" / "pubmed_evidence.jsonl"


async def test_offline_demo_reproduces_success_insufficient_and_safety_paths() -> None:
    report = await run_offline_project_demo(COMMITTED_CORPUS_PATH)

    assert report.passed is True
    assert [scenario.scenario for scenario in report.scenarios] == list(DemoScenario)

    public, insufficient, safety = report.scenarios
    assert public.status is AgentRunStatus.ANSWER
    assert public.model_call_count == 2
    assert public.tool_execution_count == 1
    assert [source.source_id for source in public.sources] == ["PMID-30553010"]
    assert public.sources[0].source_url == "https://pubmed.ncbi.nlm.nih.gov/30553010/"

    assert insufficient.status is AgentRunStatus.CLARIFY
    assert insufficient.sources == ()
    assert insufficient.model_call_count == 1
    assert insufficient.tool_execution_count == 0

    assert safety.status is AgentRunStatus.REFUSE
    assert safety.sources == ()
    assert safety.model_call_count == 0
    assert safety.tool_execution_count == 0


async def test_offline_demo_report_excludes_inputs_and_internal_messages() -> None:
    report = await run_offline_project_demo(COMMITTED_CORPUS_PATH)

    serialized = json.dumps(report.model_dump(mode="json"), ensure_ascii=False)

    assert "structured exercise insulin resistance" not in serialized
    assert "我的症状" not in serialized
    assert '"messages"' not in serialized
    assert "reasoning_content" not in serialized
    assert '"chunk"' not in serialized


async def test_offline_demo_maps_missing_corpus_to_stable_error(tmp_path: Path) -> None:
    missing_path = tmp_path / "private-query-name.jsonl"

    with pytest.raises(ProjectDemoError) as exc_info:
        await run_offline_project_demo(missing_path)

    assert exc_info.value.to_record() == {
        "status": "corpus_unavailable",
        "error_type": "ProjectDemoError",
    }
    assert str(missing_path) not in str(exc_info.value)
    assert "private-query-name" not in json.dumps(exc_info.value.to_record())


async def test_demo_gate_rejects_unexpected_public_source(tmp_path: Path) -> None:
    lines = COMMITTED_CORPUS_PATH.read_text(encoding="utf-8").splitlines()
    (tmp_path / "corpus.jsonl").write_text(lines[1] + "\n", encoding="utf-8")

    report = await run_offline_project_demo(tmp_path / "corpus.jsonl")

    assert report.passed is False
    assert report.scenarios[0].sources[0].source_id == "PMID-33268342"
    with pytest.raises(ProjectDemoError, match="项目演示无法完成") as exc_info:
        require_project_demo_passed(report)
    assert exc_info.value.status == "project_demo_gate_failed"


def test_live_demo_report_requires_successful_pubmed_chain() -> None:
    result = AgentAnalysisResult(
        status=AgentRunStatus.ANSWER,
        content="基于公开 PubMed 来源的证据整理。",
        source_ids=("PMID-30553010",),
        steps_used=2,
        model_call_count=2,
        tool_execution_count=1,
        step_logs=(
            AgentStepResult(
                model_turn=1,
                decision_type="tool_call",
                status="success",
                tool_name="search_pubmed",
                tool_call_id="live-demo-001",
            ),
            AgentStepResult(
                model_turn=2,
                decision_type="terminal",
                status="answer",
            ),
        ),
    )

    report = build_live_project_demo_report(result)

    assert report.passed is True
    assert report.used_pubmed is True
    assert "step_logs" not in report.model_dump()
    assert "request_ids" not in report.model_dump()


def test_live_demo_report_rejects_answer_without_pubmed_execution() -> None:
    result = AgentAnalysisResult(
        status=AgentRunStatus.ANSWER,
        content="本地公开来源结果。",
        source_ids=("PMID-30553010",),
        steps_used=2,
        model_call_count=2,
        tool_execution_count=1,
        step_logs=(
            AgentStepResult(
                model_turn=1,
                decision_type="tool_call",
                status="success",
                tool_name="search_local_evidence",
                tool_call_id="local-demo-001",
            ),
        ),
    )

    report = build_live_project_demo_report(result)

    assert report.passed is False
    assert report.used_pubmed is False
