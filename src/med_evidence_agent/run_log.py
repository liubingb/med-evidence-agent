"""学习阶段的本地 JSONL 调用账本。"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from med_evidence_agent.errors import DeepSeekClientError
from med_evidence_agent.models import EvidenceQueryResult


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
        record = {
            "started_at": datetime.now(UTC).isoformat(),
            **error.to_record(),
            "schema_name": "EvidenceQuery",
        }
        self._append(record)
        return record

    def _append(self, record: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
