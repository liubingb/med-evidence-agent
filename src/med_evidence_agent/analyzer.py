"""一次结构化分析的应用服务：预算、调用和运行记录共用同一入口。"""

from dataclasses import dataclass

from med_evidence_agent.deepseek_client import DeepSeekClient
from med_evidence_agent.errors import DailyTokenBudgetExceeded, DeepSeekClientError
from med_evidence_agent.models import EvidenceQueryResult
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.tool_calling import ToolCallResult


@dataclass(frozen=True, slots=True)
class DailyTokenBudget:
    """按 UTC 自然日限制本地账本中的累计 Token。"""

    recorder: RunRecorder
    token_budget: int

    def ensure_available(self) -> int:
        tokens_used = self.recorder.total_tokens_for_date()
        if tokens_used >= self.token_budget:
            raise DailyTokenBudgetExceeded(
                token_budget=self.token_budget,
                tokens_used=tokens_used,
            )
        return tokens_used


@dataclass(frozen=True, slots=True)
class EvidenceAnalyzer:
    """在真实请求前检查预算，并统一记录成功或安全错误。"""

    client: DeepSeekClient
    recorder: RunRecorder
    budget: DailyTokenBudget

    def analyze(self, topic: str) -> EvidenceQueryResult:
        try:
            self.budget.ensure_available()
            result = self.client.analyze(topic)
        except DeepSeekClientError as error:
            self.recorder.record_error(error)
            raise

        self.recorder.record_success(result)
        return result


@dataclass(frozen=True, slots=True)
class ToolCallSelector:
    """在真实 Tool Call 前检查预算，并记录不含 arguments 的安全元数据。"""

    client: DeepSeekClient
    recorder: RunRecorder
    budget: DailyTokenBudget

    def select_tool(self, topic: str, *, tool_name: str | None = None) -> ToolCallResult:
        try:
            self.budget.ensure_available()
            result = self.client.select_tool(topic, tool_name=tool_name)
        except DeepSeekClientError as error:
            self.recorder.record_tool_call_error(error)
            raise

        self.recorder.record_tool_call_success(result)
        return result
