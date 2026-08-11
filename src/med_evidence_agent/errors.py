"""把外部调用与本地运行边界错误转换为稳定的项目错误。"""

from typing import Any, ClassVar

from med_evidence_agent.models import TokenUsage


class DeepSeekClientError(RuntimeError):
    """所有 DeepSeek 客户端错误的父类，可安全转换成运行日志。"""

    status: ClassVar[str] = "client_error"

    def __init__(
        self,
        message: str,
        *,
        request_id: str | None = None,
        latency_ms: int | None = None,
    ) -> None:
        super().__init__(message)
        self.request_id = request_id
        self.latency_ms = latency_ms

    def to_record(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "error_type": type(self).__name__,
            "error_message": str(self),
            "request_id": self.request_id,
            "latency_ms": self.latency_ms,
        }


class DeepSeekHTTPError(DeepSeekClientError):
    """DeepSeek 已返回 HTTP 错误，例如 401、429 或 500。"""

    status = "http_error"

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        provider_error_code: str | None = None,
        request_id: str | None = None,
        latency_ms: int | None = None,
    ) -> None:
        super().__init__(message, request_id=request_id, latency_ms=latency_ms)
        self.status_code = status_code
        self.provider_error_code = provider_error_code

    def to_record(self) -> dict[str, Any]:
        return {
            **super().to_record(),
            "status_code": self.status_code,
            "provider_error_code": self.provider_error_code,
        }


class DeepSeekTimeoutError(DeepSeekClientError):
    """连接、读取、写入或连接池等待超过配置时间。"""

    status = "timeout"

    def __init__(
        self,
        message: str,
        *,
        timeout_seconds: float,
        latency_ms: int | None = None,
    ) -> None:
        super().__init__(message, latency_ms=latency_ms)
        self.timeout_seconds = timeout_seconds

    def to_record(self) -> dict[str, Any]:
        return {**super().to_record(), "timeout_seconds": self.timeout_seconds}


class DeepSeekNetworkError(DeepSeekClientError):
    """DNS、断网、连接失败等非 HTTP 错误。"""

    status = "network_error"


class DeepSeekResponseError(DeepSeekClientError):
    """HTTP 成功，但响应包、JSON 或 Pydantic Schema 不符合预期。"""

    status = "response_error"

    def __init__(
        self,
        message: str,
        *,
        response_error_code: str,
        request_id: str | None = None,
        latency_ms: int | None = None,
        usage: TokenUsage | None = None,
    ) -> None:
        super().__init__(message, request_id=request_id, latency_ms=latency_ms)
        self.response_error_code = response_error_code
        self.usage = usage

    def to_record(self) -> dict[str, Any]:
        record = {
            **super().to_record(),
            "response_error_code": self.response_error_code,
        }
        if self.usage is not None:
            record["usage"] = self.usage.model_dump(exclude_none=True)
        return record


class DailyTokenBudgetExceeded(DeepSeekClientError):
    """当天成功调用的累计 Token 已达到本地预算。"""

    status = "budget_exceeded"

    def __init__(self, *, token_budget: int, tokens_used: int) -> None:
        super().__init__("今日 DeepSeek Token 预算已用完")
        self.token_budget = token_budget
        self.tokens_used = tokens_used

    def to_record(self) -> dict[str, Any]:
        return {
            **super().to_record(),
            "token_budget": self.token_budget,
            "tokens_used": self.tokens_used,
        }


class TokenBudgetLedgerError(DeepSeekClientError):
    """预算账本无法安全读取，当前调用不得继续。"""

    status = "token_budget_ledger_unavailable"

    def __init__(self) -> None:
        super().__init__("DeepSeek Token 预算账本无法安全读取")

    def to_record(self) -> dict[str, Any]:
        return {"status": self.status, "error_type": type(self).__name__}


class TokenUsagePersistenceError(DeepSeekClientError):
    """已确认的模型用量无法持久化，当前 lifespan 必须停止后续调用。"""

    status = "token_usage_persistence_failed"

    def __init__(self) -> None:
        super().__init__("DeepSeek Token 用量无法安全持久化")

    def to_record(self) -> dict[str, Any]:
        return {"status": self.status, "error_type": type(self).__name__}


class AgentRunPersistenceError(RuntimeError):
    """Agent 已结束，但最终脱敏运行摘要无法持久化。"""

    status: ClassVar[str] = "agent_run_persistence_failed"

    def __init__(self) -> None:
        super().__init__("Agent 运行摘要无法安全持久化")

    def to_record(self) -> dict[str, Any]:
        return {"status": self.status, "error_type": type(self).__name__}


class AgentDecisionErrorPersistenceError(RuntimeError):
    """无已确认 usage 的模型错误元数据无法持久化。"""

    status: ClassVar[str] = "agent_decision_error_persistence_failed"

    def __init__(self) -> None:
        super().__init__("Agent 决策错误元数据无法安全持久化")

    def to_record(self) -> dict[str, Any]:
        return {"status": self.status, "error_type": type(self).__name__}


class BudgetRejectionPersistenceError(RuntimeError):
    """预算拒绝已生效，但对应脱敏记录无法持久化。"""

    status: ClassVar[str] = "budget_rejection_persistence_failed"

    def __init__(self) -> None:
        super().__init__("预算拒绝元数据无法安全持久化")

    def to_record(self) -> dict[str, Any]:
        return {"status": self.status, "error_type": type(self).__name__}


class StructureModelErrorPersistenceError(RuntimeError):
    """兼容结构化模型错误元数据无法持久化。"""

    status: ClassVar[str] = "structure_model_error_persistence_failed"

    def __init__(self) -> None:
        super().__init__("结构化模型错误元数据无法安全持久化")

    def to_record(self) -> dict[str, Any]:
        return {"status": self.status, "error_type": type(self).__name__}


class StructureTokenUsagePersistenceError(RuntimeError):
    """兼容结构化模型成功，但已确认 usage 无法持久化。"""

    status: ClassVar[str] = "structure_token_usage_persistence_failed"

    def __init__(self) -> None:
        super().__init__("结构化模型 Token 用量无法安全持久化")

    def to_record(self) -> dict[str, Any]:
        return {"status": self.status, "error_type": type(self).__name__}
