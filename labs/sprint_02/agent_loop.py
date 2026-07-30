"""Sprint 02 的脚本化模型夹具；Loop 正式实现来自主项目包。"""

from collections.abc import Sequence
from copy import deepcopy

from med_evidence_agent.agent_loop import (
    AgentDecision,
    AgentLoop,
    AgentRunResult,
    AgentRunStatus,
    AgentStepLog,
    DecisionModel,
    Message,
    TerminalDecision,
    TerminalStatus,
    ToolCallDecision,
)
from med_evidence_agent.tool_calling import ToolCall


def scripted_tool_call(
    *,
    call_id: str,
    tool_name: str,
    arguments: str,
) -> ToolCallDecision:
    """构造一个通过正式 ToolCall 合同校验的脚本化工具决策。"""
    return ToolCallDecision(
        ToolCall.model_validate(
            {
                "id": call_id,
                "type": "function",
                "function": {"name": tool_name, "arguments": arguments},
            }
        )
    )


class ScriptedModel:
    """按固定顺序返回决策的 Fake Model，不访问 DeepSeek。"""

    def __init__(self, decisions: Sequence[AgentDecision]) -> None:
        if not decisions:
            raise ValueError("脚本化模型至少需要一个决策")
        self._decisions = tuple(decisions)
        self.call_count = 0
        self.received_messages: list[tuple[Message, ...]] = []

    async def decide(self, messages: Sequence[Message]) -> AgentDecision:
        self.received_messages.append(tuple(deepcopy(list(messages))))
        if self.call_count >= len(self._decisions):
            raise RuntimeError("脚本化模型没有剩余决策")
        decision = self._decisions[self.call_count]
        self.call_count += 1
        return decision


__all__ = [
    "AgentDecision",
    "AgentLoop",
    "AgentRunResult",
    "AgentRunStatus",
    "AgentStepLog",
    "DecisionModel",
    "Message",
    "ScriptedModel",
    "TerminalDecision",
    "TerminalStatus",
    "ToolCallDecision",
    "scripted_tool_call",
]
