"""一次结构化分析的应用服务：预算、调用和运行记录共用同一入口。"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from med_evidence_agent.deepseek_client import DeepSeekClient
from med_evidence_agent.errors import (
    BudgetRejectionPersistenceError,
    DailyTokenBudgetExceeded,
    DeepSeekClientError,
    DeepSeekResponseError,
    StructureModelErrorPersistenceError,
    StructureTokenUsagePersistenceError,
    TokenBudgetLedgerError,
    TokenUsagePersistenceError,
)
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
class AsyncDailyTokenBudgetGate:
    """串行化同一 lifespan 的预算检查、模型调用与已确认用量记账。"""

    recorder: RunRecorder
    token_budget: int
    _lock: asyncio.Lock = field(
        default_factory=asyncio.Lock,
        init=False,
        repr=False,
        compare=False,
    )
    _usage_persistence_failed: asyncio.Event = field(
        default_factory=asyncio.Event,
        init=False,
        repr=False,
        compare=False,
    )
    _budget_ledger_failed: asyncio.Event = field(
        default_factory=asyncio.Event,
        init=False,
        repr=False,
        compare=False,
    )

    def fail_closed(self) -> TokenUsagePersistenceError:
        """标记当前 lifespan 的账本不再可信，并返回稳定脱敏错误。"""
        self._usage_persistence_failed.set()
        return TokenUsagePersistenceError()

    @asynccontextmanager
    async def guard_model_call(self) -> AsyncIterator[int]:
        """取得可取消门禁；调用方必须在退出前写入响应中已确认的 usage。"""
        async with self._lock:
            if self._usage_persistence_failed.is_set():
                raise TokenUsagePersistenceError()
            if self._budget_ledger_failed.is_set():
                raise TokenBudgetLedgerError()
            try:
                tokens_used = DailyTokenBudget(
                    recorder=self.recorder,
                    token_budget=self.token_budget,
                ).ensure_available()
            except (OSError, ValueError):
                self._budget_ledger_failed.set()
                raise TokenBudgetLedgerError() from None
            yield tokens_used


@dataclass(frozen=True, slots=True)
class EvidenceAnalyzer:
    """在真实请求前检查预算，并统一记录成功或安全错误。"""

    client: DeepSeekClient
    recorder: RunRecorder
    budget: DailyTokenBudget

    def analyze(self, topic: str) -> EvidenceQueryResult:
        try:
            self.budget.ensure_available()
        except DailyTokenBudgetExceeded as error:
            try:
                self.recorder.record_error(error)
            except OSError:
                raise BudgetRejectionPersistenceError() from None
            raise
        except (OSError, ValueError):
            raise TokenBudgetLedgerError() from None

        try:
            result = self.client.analyze(topic)
        except DeepSeekClientError as error:
            try:
                self.recorder.record_error(error)
            except OSError:
                if isinstance(error, DeepSeekResponseError) and error.usage is not None:
                    raise StructureTokenUsagePersistenceError() from None
                raise StructureModelErrorPersistenceError() from None
            raise

        try:
            self.recorder.record_success(result)
        except OSError:
            raise StructureTokenUsagePersistenceError() from None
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
