"""学习阶段的本地 JSONL 调用账本。"""

import json
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from med_evidence_agent.errors import DeepSeekClientError
from med_evidence_agent.models import EvidenceQueryResult
from med_evidence_agent.tool_calling import ToolCallResult


@dataclass(frozen=True, slots=True)
class RunRecorder:
    """每次调用追加一行，不记录 API Key 或完整 Prompt。"""

    path: Path

    def record_success(self, result: EvidenceQueryResult) -> dict[str, Any]:
        record = {
            "started_at": datetime.now(UTC).isoformat(),
            "status": "success",
            "model": result.model,
            "request_id": result.request_id,
            "latency_ms": result.latency_ms,
            "usage": result.usage.model_dump(exclude_none=True),
            "schema_name": "EvidenceQuery",
        }
        self._append(record)
        return record

    def record_error(self, error: DeepSeekClientError) -> dict[str, Any]:
        error_fields = error.to_record()
        error_fields.pop("error_message", None)
        record = {
            "started_at": datetime.now(UTC).isoformat(),
            **error_fields,
            "schema_name": "EvidenceQuery",
        }
        self._append(record)
        return record

    def record_tool_call_success(self, result: ToolCallResult) -> dict[str, Any]:
        """记录真实 Tool Call 元数据和工具名，不记录 arguments。"""
        record = {
            "started_at": datetime.now(UTC).isoformat(),
            "status": "success",
            "model": result.model,
            "request_id": result.request_id,
            "latency_ms": result.latency_ms,
            "usage": result.usage.model_dump(exclude_none=True),
            "schema_name": "ToolCall",
            "tool_name": result.tool_call.function.name,
        }
        self._append(record)
        return record

    def record_tool_call_error(self, error: DeepSeekClientError) -> dict[str, Any]:
        """记录真实 Tool Call 错误元数据，不记录 Prompt 或 arguments。"""
        error_fields = error.to_record()
        error_fields.pop("error_message", None)
        record = {
            "started_at": datetime.now(UTC).isoformat(),
            **error_fields,
            "schema_name": "ToolCall",
        }
        self._append(record)
        return record

    def record_agent_model_success(
        self,
        *,
        request_id: str | None,
        model: str,
        latency_ms: int,
        usage: dict[str, Any],
        decision_type: str,
    ) -> dict[str, Any]:
        """记录一次 Agent 模型决策，不保存消息历史或模型输出正文。"""
        record = {
            "started_at": datetime.now(UTC).isoformat(),
            "status": "success",
            "model": model,
            "request_id": request_id,
            "latency_ms": latency_ms,
            "usage": usage,
            "schema_name": "AgentDecision",
            "decision_type": decision_type,
        }
        self._append(record)
        return record

    def record_agent_model_error(self, error: DeepSeekClientError) -> dict[str, Any]:
        """记录 Agent 模型错误，不保存 Prompt、消息历史或上游错误正文。"""
        error_fields = error.to_record()
        error_fields.pop("error_message", None)
        record = {
            "started_at": datetime.now(UTC).isoformat(),
            **error_fields,
            "schema_name": "AgentDecision",
        }
        self._append(record)
        return record

    def record_agent_run(
        self,
        *,
        status: str,
        steps_used: int,
        tool_execution_count: int,
        source_count: int,
        step_logs: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """记录可诊断控制流；不保存输入、参数、工具结果或最终正文。"""
        record = {
            "started_at": datetime.now(UTC).isoformat(),
            "status": status,
            "schema_name": "AgentRun",
            "steps_used": steps_used,
            "tool_execution_count": tool_execution_count,
            "source_count": source_count,
            "step_logs": step_logs,
        }
        self._append(record)
        return record

    def total_tokens_for_date(self, target_date: date | None = None) -> int:
        """统计 UTC 日期内已确认的总 Token；日志损坏时安全地阻止调用。"""
        if not self.path.exists():
            return 0

        expected_date = target_date or datetime.now(UTC).date()
        total = 0
        for line_number, line in enumerate(
            self.path.read_text(encoding="utf-8").splitlines(),
            start=1,
        ):
            if not line.strip():
                raise ValueError(f"运行日志第 {line_number} 行无法用于预算统计")
            try:
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise TypeError("运行日志记录必须是对象")
                started_at = datetime.fromisoformat(record["started_at"])
                usage = record.get("usage", {})
                if not isinstance(usage, dict):
                    raise TypeError("运行日志 usage 必须是对象")
                total_tokens = usage.get("total_tokens", 0)
            except (
                json.JSONDecodeError,
                KeyError,
                OverflowError,
                TypeError,
                ValueError,
            ) as error:
                raise ValueError(f"运行日志第 {line_number} 行无法用于预算统计") from error

            if started_at.tzinfo is None:
                started_at = started_at.replace(tzinfo=UTC)
            if self._has_confirmed_usage(record):
                if (
                    not isinstance(total_tokens, int)
                    or isinstance(total_tokens, bool)
                    or total_tokens < 0
                ):
                    raise ValueError(f"运行日志第 {line_number} 行的 total_tokens 非法")
                if started_at.astimezone(UTC).date() == expected_date:
                    total += total_tokens
        return total

    @staticmethod
    def _has_confirmed_usage(record: dict[str, Any]) -> bool:
        """成功调用或带合法 usage 的 Agent 响应错误均应进入预算。"""
        return record.get("status") == "success" or (
            record.get("status") == "response_error"
            and record.get("schema_name") == "AgentDecision"
            and "usage" in record
        )

    def _append(self, record: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
