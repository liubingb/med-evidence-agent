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
            "usage": result.usage.model_dump(),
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
            "usage": result.usage.model_dump(),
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

    def total_tokens_for_date(self, target_date: date | None = None) -> int:
        """统计 UTC 日期内成功调用的总 Token；日志损坏时安全地阻止调用。"""
        if not self.path.exists():
            return 0

        expected_date = target_date or datetime.now(UTC).date()
        total = 0
        for line_number, line in enumerate(
            self.path.read_text(encoding="utf-8").splitlines(),
            start=1,
        ):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                started_at = datetime.fromisoformat(record["started_at"])
                usage = record.get("usage", {})
                total_tokens = usage.get("total_tokens", 0)
            except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
                raise ValueError(f"运行日志第 {line_number} 行无法用于预算统计") from error

            if started_at.tzinfo is None:
                started_at = started_at.replace(tzinfo=UTC)
            if (
                record.get("status") == "success"
                and started_at.astimezone(UTC).date() == expected_date
            ):
                if not isinstance(total_tokens, int) or isinstance(total_tokens, bool):
                    raise ValueError(f"运行日志第 {line_number} 行的 total_tokens 非法")
                total += total_tokens
        return total

    def _append(self, record: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
