"""可复用、非流式且有界的异步 Agent Loop。"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from copy import deepcopy
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from pydantic import ValidationError

from med_evidence_agent.models import EvidenceSourceReference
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
    """Agent Loop 的有限终态。"""

    ANSWER = "answer"
    CLARIFY = "clarify"
    REFUSE = "refuse"
    REPEATED_TOOL_CALL = "repeated_tool_call"
    MAX_STEPS_EXCEEDED = "max_steps_exceeded"


@dataclass(frozen=True, slots=True)
class ToolCallDecision:
    """模型提出的一次工具调用决策。"""

    tool_call: ToolCall
    content: str | None = None
    reasoning_content: str | None = None

    def to_assistant_message(self) -> Message:
        message: Message = {
            "role": "assistant",
            "content": self.content,
            "tool_calls": [self.tool_call.model_dump(exclude_none=True)],
        }
        if self.reasoning_content is not None:
            message["reasoning_content"] = self.reasoning_content
        return message


@dataclass(frozen=True, slots=True)
class TerminalDecision:
    """模型返回的 answer、clarify 或 refuse。"""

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
            raise ValueError("answer 必须包含至少一个来源 ID")
        object.__setattr__(self, "content", normalized_content)
        object.__setattr__(self, "source_ids", normalized_source_ids)

    def to_assistant_message(self) -> Message:
        return {"role": "assistant", "content": self.content}


AgentDecision = ToolCallDecision | TerminalDecision


class DecisionModel(Protocol):
    """Agent Loop 依赖的最小异步模型接口。"""

    async def decide(self, messages: Sequence[Message]) -> AgentDecision:
        """根据当前消息历史返回下一次决策。"""
        ...


@dataclass(frozen=True, slots=True)
class AgentStepLog:
    """不记录 Prompt、arguments 或工具结果正文的单步安全元数据。"""

    model_turn: int
    decision_type: str
    status: str
    tool_name: str | None = None
    tool_call_id: str | None = None

    def to_record(self) -> dict[str, Any]:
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


@dataclass(frozen=True, slots=True)
class AgentRunResult:
    """一次 Loop 的内部终态和控制流元数据。"""

    status: AgentRunStatus
    content: str
    source_ids: tuple[str, ...]
    sources: tuple[EvidenceSourceReference, ...]
    steps_used: int
    tool_execution_count: int
    messages: tuple[Message, ...]
    step_logs: tuple[AgentStepLog, ...]


class AgentLoop:
    """最多执行固定次数模型决策的异步 Agent Loop。"""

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
        observed_source_ids: set[str] = set()
        observed_sources: dict[str, EvidenceSourceReference] = {}
        tool_execution_count = 0
        step_logs: list[AgentStepLog] = []

        for model_turn in range(1, self.max_model_turns + 1):
            decision = await self.model.decide(messages)

            if isinstance(decision, TerminalDecision):
                messages.append(decision.to_assistant_message())
                if decision.status is TerminalStatus.ANSWER and not set(
                    decision.source_ids
                ).issubset(observed_source_ids):
                    step_logs.append(
                        AgentStepLog(
                            model_turn=model_turn,
                            decision_type="terminal",
                            status="unverified_sources",
                        )
                    )
                    return self._result(
                        status=AgentRunStatus.REFUSE,
                        content="模型答案包含未经工具结果验证的来源，应用已拒绝发布。",
                        steps_used=model_turn,
                        tool_execution_count=tool_execution_count,
                        messages=messages,
                        step_logs=step_logs,
                    )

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
                    sources=tuple(
                        observed_sources[source_id]
                        for source_id in decision.source_ids
                        if source_id in observed_sources
                    ),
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
                observed_source_ids.update(self._extract_source_ids(observation))
                for source in self._extract_sources(observation):
                    observed_sources.setdefault(source.source_id, source)
            except ToolRegistryError as error:
                observation = error.to_record()
                observation_status = error.status

            messages.append(self._tool_message(decision.tool_call.id, observation))
            step_logs.append(
                self._tool_step_log(model_turn, decision.tool_call, observation_status)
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
        return hashlib.sha256(fingerprint_source.encode()).hexdigest()

    @classmethod
    def _extract_source_ids(cls, value: Any) -> set[str]:
        """只从可信工具结果的显式 source_id/source_ids 字段收集引用。"""
        source_ids: set[str] = set()
        if isinstance(value, dict):
            for key, item in value.items():
                if key == "source_id" and isinstance(item, str) and item.strip():
                    source_ids.add(item.strip())
                elif key == "source_ids" and isinstance(item, list):
                    source_ids.update(
                        source_id.strip()
                        for source_id in item
                        if isinstance(source_id, str) and source_id.strip()
                    )
                else:
                    source_ids.update(cls._extract_source_ids(item))
        elif isinstance(value, list):
            for item in value:
                source_ids.update(cls._extract_source_ids(item))
        return source_ids

    @classmethod
    def _extract_sources(cls, value: Any) -> tuple[EvidenceSourceReference, ...]:
        """从可信工具结果递归收集完整来源详情，忽略不完整或损坏条目。"""
        sources: dict[str, EvidenceSourceReference] = {}
        if isinstance(value, dict):
            required_fields = {"source_id", "source_url", "source", "title"}
            if required_fields.issubset(value):
                try:
                    source = EvidenceSourceReference.model_validate(
                        {
                            "source_id": value["source_id"],
                            "source_url": value["source_url"],
                            "source": value["source"],
                            "title": value["title"],
                            "published_date": value.get("published_date"),
                        }
                    )
                except ValidationError:
                    pass
                else:
                    sources[source.source_id] = source
            for item in value.values():
                for source in cls._extract_sources(item):
                    sources.setdefault(source.source_id, source)
        elif isinstance(value, list):
            for item in value:
                for source in cls._extract_sources(item):
                    sources.setdefault(source.source_id, source)
        return tuple(sources.values())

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
        sources: tuple[EvidenceSourceReference, ...] = (),
    ) -> AgentRunResult:
        return AgentRunResult(
            status=status,
            content=content,
            source_ids=source_ids,
            sources=sources,
            steps_used=steps_used,
            tool_execution_count=tool_execution_count,
            messages=tuple(deepcopy(list(messages))),
            step_logs=tuple(step_logs),
        )
