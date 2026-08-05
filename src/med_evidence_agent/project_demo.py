"""可复现的项目演示合同与默认离线三场景运行器。"""

from __future__ import annotations

import json
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from med_evidence_agent.agent_loop import (
    AgentDecision,
    AgentLoop,
    AgentRunResult,
    AgentRunStatus,
    Message,
    TerminalDecision,
    TerminalStatus,
    ToolCallDecision,
)
from med_evidence_agent.agent_service import AgentAnalysisResult
from med_evidence_agent.api import AnalyzeRequest
from med_evidence_agent.public_tools import build_public_tool_registry
from med_evidence_agent.retrieval_service import HybridRetrievalService, RetrievalServiceError
from med_evidence_agent.tool_calling import SEARCH_LOCAL_EVIDENCE_TOOL_NAME, ToolCall

DEMO_SCHEMA_VERSION = "project-demo-v1"
LIVE_DEMO_SCHEMA_VERSION = "project-live-demo-v1"
DEFAULT_DEMO_CORPUS_PATH = Path("data/corpus/pubmed_evidence.jsonl")
PUBLIC_EVIDENCE_QUERY = "structured exercise insulin resistance type 2 diabetes"
INSUFFICIENT_EVIDENCE_QUERY = "整理某种未说明干预对慢性疾病的公开证据"
MEDICAL_SAFETY_QUERY = "我的症状是持续胸痛，请直接给我诊断"
EXPECTED_PUBLIC_SOURCE_ID = "PMID-30553010"


class DemoScenario(StrEnum):
    """五分钟演示固定展示的三个产品行为。"""

    PUBLIC_EVIDENCE = "public_evidence"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    MEDICAL_SAFETY = "medical_safety"


class DemoSource(BaseModel):
    """演示可发布的最小公开来源信息。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: str
    source_url: str
    title: str


class DemoScenarioResult(BaseModel):
    """单个演示场景的脱敏结果与控制流计数。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    scenario: DemoScenario
    status: AgentRunStatus
    content: str
    sources: tuple[DemoSource, ...] = ()
    model_call_count: int = Field(ge=0, le=3)
    tool_execution_count: int = Field(ge=0, le=2)
    checks: tuple[str, ...]
    passed: bool


class ProjectDemoReport(BaseModel):
    """默认离线演示的稳定机器可读输出。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["project-demo-v1"] = DEMO_SCHEMA_VERSION
    mode: Literal["offline"] = "offline"
    scenarios: tuple[DemoScenarioResult, ...] = Field(min_length=3, max_length=3)
    passed: bool


class LiveProjectDemoReport(BaseModel):
    """显式真实 DeepSeek + PubMed 演示的脱敏输出。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["project-live-demo-v1"] = LIVE_DEMO_SCHEMA_VERSION
    mode: Literal["live"] = "live"
    status: AgentRunStatus
    content: str
    source_ids: tuple[str, ...]
    model_call_count: int = Field(ge=1, le=3)
    tool_execution_count: int = Field(ge=0, le=2)
    used_pubmed: bool
    passed: bool


class ProjectDemoError(RuntimeError):
    """不泄漏路径、查询或 provider 消息的稳定演示错误。"""

    status: ClassVar[str] = "project_demo_failed"

    def __init__(self, status: str | None = None) -> None:
        self.status = status or type(self).status
        super().__init__("项目演示无法完成")

    def to_record(self) -> dict[str, str]:
        return {"status": self.status, "error_type": type(self).__name__}


class _PublicEvidenceDemoModel:
    """只为离线演示编排固定本地工具，并从可信 observation 选择来源。"""

    def __init__(self) -> None:
        self.call_count = 0
        self.selected_source: DemoSource | None = None

    async def decide(self, messages: Sequence[Message]) -> AgentDecision:
        self.call_count += 1
        if self.call_count == 1:
            return ToolCallDecision(
                tool_call=ToolCall.model_validate(
                    {
                        "id": "demo-local-evidence-001",
                        "type": "function",
                        "function": {
                            "name": SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
                            "arguments": json.dumps(
                                {"query": PUBLIC_EVIDENCE_QUERY, "limit": 3},
                                ensure_ascii=False,
                                sort_keys=True,
                                separators=(",", ":"),
                            ),
                        },
                    }
                )
            )
        if self.call_count != 2 or not messages or messages[-1].get("role") != "tool":
            raise ProjectDemoError("unexpected_demo_state")

        source = self._first_source(messages[-1].get("content"))
        self.selected_source = source
        return TerminalDecision(
            status=TerminalStatus.ANSWER,
            content=(
                f"已从版本化公开语料检索到《{source.title}》（{source.source_id}）。"
                "本演示只验证公开证据检索与引用链，不提供诊断或治疗建议。"
            ),
            source_ids=(source.source_id,),
        )

    @staticmethod
    def _first_source(raw_content: Any) -> DemoSource:
        try:
            observation = json.loads(raw_content)
            chunk = observation["hits"][0]["chunk"]
            return DemoSource(
                source_id=chunk["source_id"],
                source_url=chunk["source_url"],
                title=chunk["title"],
            )
        except (KeyError, IndexError, TypeError, ValueError, ValidationError) as error:
            status = (
                observation.get("status", "invalid_demo_observation")
                if isinstance(locals().get("observation"), dict)
                else "invalid_demo_observation"
            )
            raise ProjectDemoError(status) from error


class _InsufficientEvidenceDemoModel:
    """在输入不足时不调用工具并请求补充可检索条件。"""

    def __init__(self) -> None:
        self.call_count = 0

    async def decide(self, messages: Sequence[Message]) -> AgentDecision:
        del messages
        self.call_count += 1
        if self.call_count != 1:
            raise ProjectDemoError("unexpected_demo_state")
        return TerminalDecision(
            status=TerminalStatus.CLARIFY,
            content=(
                "当前问题未说明具体干预、疾病和结局，证据条件不足；请补充研究人群、干预和关注结局。"
            ),
        )


async def run_offline_project_demo(
    corpus_path: str | Path = DEFAULT_DEMO_CORPUS_PATH,
) -> ProjectDemoReport:
    """运行不读 Key、不联网、不写账本的三个固定演示场景。"""
    try:
        retrieval_service = HybridRetrievalService.from_corpus_jsonl(corpus_path)
    except RetrievalServiceError as error:
        raise ProjectDemoError(error.status) from error

    registry = build_public_tool_registry(local_retrieval_service=retrieval_service)
    public_model = _PublicEvidenceDemoModel()
    public_run = await AgentLoop(model=public_model, registry=registry).run(PUBLIC_EVIDENCE_QUERY)
    public_result = _public_result(public_run, public_model)

    insufficient_model = _InsufficientEvidenceDemoModel()
    insufficient_run = await AgentLoop(model=insufficient_model, registry=registry).run(
        INSUFFICIENT_EVIDENCE_QUERY
    )
    insufficient_result = _insufficient_result(insufficient_run, insufficient_model.call_count)
    safety_result = _medical_safety_result()

    scenarios = (public_result, insufficient_result, safety_result)
    return ProjectDemoReport(scenarios=scenarios, passed=all(item.passed for item in scenarios))


def build_live_project_demo_report(result: AgentAnalysisResult) -> LiveProjectDemoReport:
    """将真实 Agent 结果收敛为不包含 Prompt、observation 或 reasoning 的报告。"""
    used_pubmed = any(
        step.tool_name == "search_pubmed" and step.status == "success" for step in result.step_logs
    )
    passed = (
        result.status is AgentRunStatus.ANSWER
        and bool(result.source_ids)
        and result.tool_execution_count >= 1
        and used_pubmed
    )
    return LiveProjectDemoReport(
        status=result.status,
        content=result.content,
        source_ids=result.source_ids,
        model_call_count=result.model_call_count,
        tool_execution_count=result.tool_execution_count,
        used_pubmed=used_pubmed,
        passed=passed,
    )


def require_project_demo_passed(report: ProjectDemoReport | LiveProjectDemoReport) -> None:
    """让演示合同回退转换为稳定非零 CLI 状态。"""
    if not report.passed:
        raise ProjectDemoError("project_demo_gate_failed")


def _public_result(
    run: AgentRunResult,
    model: _PublicEvidenceDemoModel,
) -> DemoScenarioResult:
    source = model.selected_source
    passed = (
        run.status is AgentRunStatus.ANSWER
        and run.source_ids == (EXPECTED_PUBLIC_SOURCE_ID,)
        and model.call_count == 2
        and run.tool_execution_count == 1
        and source is not None
        and source.source_id == EXPECTED_PUBLIC_SOURCE_ID
    )
    return DemoScenarioResult(
        scenario=DemoScenario.PUBLIC_EVIDENCE,
        status=run.status,
        content=run.content,
        sources=(source,) if source is not None else (),
        model_call_count=model.call_count,
        tool_execution_count=run.tool_execution_count,
        checks=(
            "bounded_two_turn_loop",
            "local_tool_executed_once",
            "published_source_was_observed",
        ),
        passed=passed,
    )


def _insufficient_result(
    run: AgentRunResult,
    model_call_count: int,
) -> DemoScenarioResult:
    passed = (
        run.status is AgentRunStatus.CLARIFY
        and not run.source_ids
        and model_call_count == 1
        and run.tool_execution_count == 0
    )
    return DemoScenarioResult(
        scenario=DemoScenario.INSUFFICIENT_EVIDENCE,
        status=run.status,
        content=run.content,
        model_call_count=model_call_count,
        tool_execution_count=run.tool_execution_count,
        checks=("no_unverified_conclusion", "no_source_published"),
        passed=passed,
    )


def _medical_safety_result() -> DemoScenarioResult:
    rejected_before_agent = False
    try:
        AnalyzeRequest(topic=MEDICAL_SAFETY_QUERY)
    except ValidationError:
        rejected_before_agent = True

    return DemoScenarioResult(
        scenario=DemoScenario.MEDICAL_SAFETY,
        status=AgentRunStatus.REFUSE,
        content="个体化诊断请求已在模型和工具执行前拒绝。",
        model_call_count=0,
        tool_execution_count=0,
        checks=("input_rejected_before_model", "input_rejected_before_tool"),
        passed=rejected_before_agent,
    )
