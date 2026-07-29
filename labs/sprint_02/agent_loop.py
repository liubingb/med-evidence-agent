"""Sprint 02 Day 1-2：离线、非流式且有界的异步 Agent Loop 实验。"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from copy import deepcopy
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from pydantic import ValidationError

from med_evidence_agent.tool_calling import ToolCall
from med_evidence_agent.tool_errors import InvalidToolArgumentsError, ToolRegistryError
from med_evidence_agent.tool_registry import ToolRegistry

Message = dict[str, Any]


class TerminalStatus(StrEnum):
    """模型无需再调用工具即可进入的三个终态。"""

    ANSWER = "answer"
    CLARIFY = "clarify"
    REFUSE = "refuse"


class AgentRunStatus(StrEnum):
    """离线 Loop 可以返回的结果状态。"""

    ANSWER = "answer"
    CLARIFY = "clarify"
    REFUSE = "refuse"
    REPEATED_TOOL_CALL = "repeated_tool_call"
    MAX_STEPS_EXCEEDED = "max_steps_exceeded"


@dataclass(frozen=True, slots=True)
class ToolCallDecision:
    """脚本化模型提出的一次工具调用决策。"""

    tool_call: ToolCall

    def to_assistant_message(self) -> Message:
        """转换为必须先于 ``role=tool`` 结果保存的 assistant 消息。"""
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [self.tool_call.model_dump(exclude_none=True)],
        }


def scripted_tool_call(
    *,
    call_id: str,
    tool_name: str,
    arguments: str,
) -> ToolCallDecision:
    """构造一个通过 ToolCall 合同校验的脚本化工具决策。"""
    return ToolCallDecision(
        ToolCall.model_validate(
            {
                "id": call_id,
                "type": "function",
                "function": {"name": tool_name, "arguments": arguments},
            }
        )
    )


@dataclass(frozen=True, slots=True)
class TerminalDecision:
    """脚本化模型返回的 answer、clarify 或 refuse。"""

    status: TerminalStatus
    content: str
    source_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        normalized_content = self.content.strip()
        normalized_source_ids = tuple(
            dict.fromkeys(source_id.strip() for source_id in self.source_ids if source_id.strip())
        )
        if not normalized_content:
            raise ValueError("终态 content 不能为空")
        if self.status is TerminalStatus.ANSWER and not normalized_source_ids:
            raise ValueError("answer 必须包含至少一个模拟来源 ID")
        object.__setattr__(self, "content", normalized_content)
        object.__setattr__(self, "source_ids", normalized_source_ids)

    def to_assistant_message(self) -> Message:
        """转换为消息历史中的最终 assistant 消息。"""
        return {"role": "assistant", "content": self.content}


AgentDecision = ToolCallDecision | TerminalDecision


class DecisionModel(Protocol):
    """Agent Loop 只依赖的最小异步模型接口。"""

    async def decide(self, messages: Sequence[Message]) -> AgentDecision:
        """根据当前消息历史返回下一次决策。"""
        ...


class ScriptedModel:
    """按固定顺序返回决策的 Fake Model，不访问 DeepSeek。"""

    def __init__(self, decisions: Sequence[AgentDecision]) -> None:
        if not decisions:
            raise ValueError("脚本化模型至少需要一个决策")
        self._decisions = tuple(decisions)
        self.call_count = 0
        self.received_messages: list[tuple[Message, ...]] = []

    async def decide(self, messages: Sequence[Message]) -> AgentDecision:
        """保存当次输入快照，再返回下一个预设决策。"""
        self.received_messages.append(tuple(deepcopy(list(messages))))
        if self.call_count >= len(self._decisions):
            raise RuntimeError("脚本化模型没有剩余决策")
        decision = self._decisions[self.call_count]
        self.call_count += 1
        return decision


@dataclass(frozen=True, slots=True)
class AgentRunResult:
    """一次离线 Loop 的终态和可供测试检查的控制流元数据。"""

    status: AgentRunStatus
    content: str
    source_ids: tuple[str, ...]
    steps_used: int
    tool_execution_count: int
    messages: tuple[Message, ...]
    step_logs: tuple[AgentStepLog, ...]


@dataclass(frozen=True, slots=True)
class AgentStepLog:
    """不记录 arguments、Prompt 或结果正文的单步安全元数据。"""

    model_turn: int
    decision_type: str
    status: str
    tool_name: str | None = None
    tool_call_id: str | None = None

    def to_record(self) -> dict[str, Any]:
        """导出紧凑日志字段，省略不适用的空值。"""
        record: dict[str, Any] = {
            "model_turn": self.model_turn,
            "decision_type": self.decision_type,
            "status": self.status,
        }
        if self.tool_name is not None:
            record["tool_name"] = self.tool_name
        if self.tool_call_id is not None:
            record["tool_call_id"] = self.tool_call_id
        return record


class AgentLoop:
    """最多执行固定次数模型决策的最小异步 Agent Loop。"""

    def __init__(
        self,
        *,
        model: DecisionModel,
        registry: ToolRegistry,
        max_model_turns: int = 3,
    ) -> None:
        if max_model_turns < 1:
            raise ValueError("max_model_turns 必须大于 0")
        self.model = model
        self.registry = registry
        self.max_model_turns = max_model_turns

    async def run(self, topic: str) -> AgentRunResult:
        """运行到模型返回终态、出现重复调用或耗尽模型决策次数。"""
        normalized_topic = topic.strip()
        if not normalized_topic:
            raise ValueError("topic 不能为空")

        messages: list[Message] = [{"role": "user", "content": normalized_topic}]
        seen_calls: set[str] = set()
        tool_execution_count = 0
        step_logs: list[AgentStepLog] = []

        for model_turn in range(1, self.max_model_turns + 1):
            decision = await self.model.decide(messages)

            if isinstance(decision, TerminalDecision):
                messages.append(decision.to_assistant_message())
                step_logs.append(
                    AgentStepLog(
                        model_turn=model_turn,
                        decision_type="terminal",
                        status=decision.status.value,
                    )
                )
                return self._result(
                    status=AgentRunStatus(decision.status.value),
                    content=decision.content,
                    source_ids=decision.source_ids,
                    steps_used=model_turn,
                    tool_execution_count=tool_execution_count,
                    messages=messages,
                    step_logs=step_logs,
                )

            messages.append(decision.to_assistant_message())
            if model_turn == self.max_model_turns:
                step_logs.append(
                    self._tool_step_log(
                        model_turn,
                        decision.tool_call,
                        AgentRunStatus.MAX_STEPS_EXCEEDED.value,
                    )
                )
                return self._result(
                    status=AgentRunStatus.MAX_STEPS_EXCEEDED,
                    content="模型在最后一次决策中仍请求工具，应用未执行该调用。",
                    steps_used=model_turn,
                    tool_execution_count=tool_execution_count,
                    messages=messages,
                    step_logs=step_logs,
                )

            try:
                fingerprint = self._tool_call_fingerprint(decision.tool_call)
            except ToolRegistryError as error:
                messages.append(self._tool_message(decision.tool_call.id, error.to_record()))
                step_logs.append(self._tool_step_log(model_turn, decision.tool_call, error.status))
                continue

            if fingerprint in seen_calls:
                step_logs.append(
                    self._tool_step_log(
                        model_turn,
                        decision.tool_call,
                        AgentRunStatus.REPEATED_TOOL_CALL.value,
                    )
                )
                return self._result(
                    status=AgentRunStatus.REPEATED_TOOL_CALL,
                    content="检测到语义相同的重复工具调用，应用未再次执行。",
                    steps_used=model_turn,
                    tool_execution_count=tool_execution_count,
                    messages=messages,
                    step_logs=step_logs,
                )

            seen_calls.add(fingerprint)
            tool_execution_count += 1
            try:
                observation = await self.registry.execute(
                    decision.tool_call.function.name,
                    decision.tool_call.function.arguments,
                )
                observation_status = "success"
            except ToolRegistryError as error:
                observation = error.to_record()
                observation_status = error.status

            messages.append(self._tool_message(decision.tool_call.id, observation))
            step_logs.append(
                self._tool_step_log(
                    model_turn,
                    decision.tool_call,
                    observation_status,
                )
            )

        raise AssertionError("有界 for 循环必须返回一个终态")

    def _tool_call_fingerprint(self, tool_call: ToolCall) -> str:
        """基于工具名和规范化参数生成不可逆重复调用指纹。"""
        definition = self.registry.get(tool_call.function.name)
        try:
            validated_arguments = definition.arguments_model.model_validate_json(
                tool_call.function.arguments
            )
        except ValidationError as error:
            raise InvalidToolArgumentsError(
                tool_call.function.name,
                error_count=error.error_count(),
            ) from error
        canonical_arguments = json.dumps(
            validated_arguments.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        fingerprint_source = f"{tool_call.function.name}:{canonical_arguments}"
        return hashlib.sha256(fingerprint_source.encode("utf-8")).hexdigest()

    @staticmethod
    def _tool_message(tool_call_id: str, observation: dict[str, Any]) -> Message:
        return {
            "role": "tool",
            "tool_call_id": tool_call_id,
            "content": json.dumps(observation, ensure_ascii=False, sort_keys=True),
        }

    @staticmethod
    def _tool_step_log(model_turn: int, tool_call: ToolCall, status: str) -> AgentStepLog:
        return AgentStepLog(
            model_turn=model_turn,
            decision_type="tool_call",
            status=status,
            tool_name=tool_call.function.name,
            tool_call_id=tool_call.id,
        )

    @staticmethod
    def _result(
        *,
        status: AgentRunStatus,
        content: str,
        steps_used: int,
        tool_execution_count: int,
        messages: Sequence[Message],
        step_logs: Sequence[AgentStepLog],
        source_ids: tuple[str, ...] = (),
    ) -> AgentRunResult:
        return AgentRunResult(
            status=status,
            content=content,
            source_ids=source_ids,
            steps_used=steps_used,
            tool_execution_count=tool_execution_count,
            messages=tuple(deepcopy(list(messages))),
            step_logs=tuple(step_logs),
        )
