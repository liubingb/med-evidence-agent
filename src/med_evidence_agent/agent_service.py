"""Agent 应用服务：逐轮预算、真实异步模型、工具与安全运行记录。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from med_evidence_agent.agent_loop import (
    AgentDecision,
    AgentLoop,
    AgentRunStatus,
    Message,
    ToolCallDecision,
)
from med_evidence_agent.agent_model import AgentModelCall, DeepSeekAgentModel
from med_evidence_agent.analyzer import AsyncDailyTokenBudgetGate
from med_evidence_agent.errors import (
    AgentDecisionErrorPersistenceError,
    AgentRunPersistenceError,
    BudgetRejectionPersistenceError,
    DailyTokenBudgetExceeded,
    DeepSeekClientError,
    DeepSeekResponseError,
)
from med_evidence_agent.models import (
    CompletionTokenDetails,
    EvidenceSourceReference,
    TokenUsage,
)
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.tool_registry import ToolRegistry


class AgentStepResult(BaseModel):
    """可以返回给调用方的脱敏单步结果。"""

    model_config = ConfigDict(extra="forbid")

    model_turn: int = Field(ge=1)
    decision_type: str
    status: str
    tool_name: str | None = None
    tool_call_id: str | None = None


class AgentAnalysisResult(BaseModel):
    """不暴露完整消息和工具正文的 Agent API 结果。"""

    model_config = ConfigDict(extra="forbid")

    status: AgentRunStatus
    content: str
    source_ids: tuple[str, ...] = ()
    sources: tuple[EvidenceSourceReference, ...] = ()
    steps_used: int = Field(ge=0, le=3)
    model_call_count: int = Field(ge=0, le=3)
    tool_execution_count: int = Field(ge=0, le=2)
    request_ids: tuple[str, ...] = ()
    usage: TokenUsage = Field(default_factory=TokenUsage)
    step_logs: tuple[AgentStepResult, ...] = ()

    @model_validator(mode="after")
    def require_sources_to_match_published_ids(self) -> Self:
        detailed_ids = tuple(source.source_id for source in self.sources)
        if len(detailed_ids) != len(set(detailed_ids)):
            raise ValueError("sources 不能包含重复来源")
        detailed_id_set = set(detailed_ids)
        expected_order = tuple(
            source_id for source_id in self.source_ids if source_id in detailed_id_set
        )
        if detailed_ids != expected_order:
            raise ValueError("sources 必须是 source_ids 的有序子集")
        return self


class RecordedDecisionModel:
    """在每次真实模型决策前检查预算，并只写安全元数据。"""

    def __init__(
        self,
        *,
        client: DeepSeekAgentModel,
        recorder: RunRecorder,
        budget_gate: AsyncDailyTokenBudgetGate,
    ) -> None:
        self.client = client
        self.recorder = recorder
        self.budget_gate = budget_gate
        self.calls: list[AgentModelCall] = []

    async def decide(self, messages: Sequence[Message]) -> AgentDecision:
        try:
            async with self.budget_gate.guard_model_call():
                try:
                    call = await self.client.create_decision(messages)
                except DeepSeekClientError as error:
                    try:
                        self.recorder.record_agent_model_error(error)
                    except OSError:
                        if isinstance(error, DeepSeekResponseError) and error.usage is not None:
                            raise self.budget_gate.fail_closed() from None
                        raise AgentDecisionErrorPersistenceError() from None
                    raise
                try:
                    self.recorder.record_agent_model_success(
                        request_id=call.request_id,
                        model=call.model,
                        latency_ms=call.latency_ms,
                        usage=call.usage.model_dump(exclude_none=True),
                        decision_type=(
                            "tool_call"
                            if isinstance(call.decision, ToolCallDecision)
                            else "terminal"
                        ),
                    )
                except OSError:
                    raise self.budget_gate.fail_closed() from None
                self.calls.append(call)
        except DailyTokenBudgetExceeded as error:
            try:
                self.recorder.record_agent_model_error(error)
            except OSError:
                raise BudgetRejectionPersistenceError() from None
            raise
        return call.decision

    def start_run(self) -> None:
        """清空上一次调用元数据，允许服务实例安全地顺序复用。"""
        self.calls.clear()


class AgentAnalyzer:
    """执行 ``analyze -> tool -> observe -> terminal`` 主链路。"""

    def __init__(
        self,
        *,
        model: RecordedDecisionModel,
        registry: ToolRegistry,
        recorder: RunRecorder,
        max_model_turns: int = 3,
    ) -> None:
        if not 1 <= max_model_turns <= 3:
            raise ValueError("max_model_turns 必须在 1 到 3 之间")
        self.model = model
        self.registry = registry
        self.recorder = recorder
        self.max_model_turns = max_model_turns

    async def analyze(self, topic: str) -> AgentAnalysisResult:
        self.model.start_run()
        run = await AgentLoop(
            model=self.model,
            registry=self.registry,
            max_model_turns=self.max_model_turns,
        ).run(topic)
        step_logs = tuple(
            AgentStepResult.model_validate(step.to_record()) for step in run.step_logs
        )
        try:
            self.recorder.record_agent_run(
                status=run.status.value,
                steps_used=run.steps_used,
                tool_execution_count=run.tool_execution_count,
                source_count=len(run.source_ids),
                step_logs=[step.model_dump(exclude_none=True) for step in step_logs],
            )
        except OSError:
            raise AgentRunPersistenceError() from None
        return AgentAnalysisResult(
            status=run.status,
            content=run.content,
            source_ids=run.source_ids,
            sources=run.sources,
            steps_used=run.steps_used,
            model_call_count=len(self.model.calls),
            tool_execution_count=run.tool_execution_count,
            request_ids=tuple(
                call.request_id for call in self.model.calls if call.request_id is not None
            ),
            usage=self._total_usage(self.model.calls),
            step_logs=step_logs,
        )

    @staticmethod
    def _total_usage(calls: Sequence[AgentModelCall]) -> TokenUsage:
        reasoning_tokens = sum(call.usage.reasoning_tokens for call in calls)
        return TokenUsage(
            prompt_tokens=sum(call.usage.prompt_tokens for call in calls),
            completion_tokens=sum(call.usage.completion_tokens for call in calls),
            total_tokens=sum(call.usage.total_tokens for call in calls),
            completion_tokens_details=(
                CompletionTokenDetails(reasoning_tokens=reasoning_tokens)
                if reasoning_tokens
                else None
            ),
        )
