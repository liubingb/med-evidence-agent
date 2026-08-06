import json
from pathlib import Path

import pytest

from med_evidence_agent.errors import DeepSeekHTTPError
from med_evidence_agent.models import EvidenceQuery, EvidenceQueryResult, TokenUsage
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.tool_calling import ToolCall, ToolCallResult


def read_last_record(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8").splitlines()[-1])


def test_run_recorder_records_schema_and_usage(tmp_path: Path) -> None:
    path = tmp_path / "runs.jsonl"
    result = EvidenceQueryResult(
        query=EvidenceQuery(
            research_topic="公开医学证据",
            question_type="paper_search",
            search_keywords=["evidence"],
        ),
        request_id="req-success",
        model="deepseek-v4-flash",
        latency_ms=25,
        usage=TokenUsage(prompt_tokens=10, completion_tokens=5, total_tokens=15),
    )

    RunRecorder(path).record_success(result)
    record = read_last_record(path)

    assert record["schema_name"] == "EvidenceQuery"
    assert record["usage"] == {
        "prompt_tokens": 10,
        "completion_tokens": 5,
        "total_tokens": 15,
    }


def test_run_recorder_records_http_error_without_secret(tmp_path: Path) -> None:
    path = tmp_path / "runs.jsonl"
    error = DeepSeekHTTPError(
        "Authentication failed",
        status_code=401,
        provider_error_code="invalid_api_key",
        request_id="req-error",
        latency_ms=8,
    )

    RunRecorder(path).record_error(error)
    record = read_last_record(path)

    assert record["status_code"] == 401
    assert record["provider_error_code"] == "invalid_api_key"
    assert "error_message" not in record
    assert "api_key" not in json.dumps(record).lower().replace("invalid_api_key", "")


def test_run_recorder_records_tool_call_without_arguments(tmp_path: Path) -> None:
    path = tmp_path / "runs.jsonl"
    result = ToolCallResult(
        tool_call=ToolCall.model_validate(
            {
                "id": "call-log-001",
                "type": "function",
                "function": {
                    "name": "search_pubmed",
                    "arguments": '{"query":"private body must not be logged","limit":1}',
                },
            }
        ),
        request_id="req-tool-log",
        model="deepseek-v4-flash",
        latency_ms=30,
        usage=TokenUsage(prompt_tokens=20, completion_tokens=5, total_tokens=25),
    )

    RunRecorder(path).record_tool_call_success(result)
    record = read_last_record(path)

    assert record["schema_name"] == "ToolCall"
    assert record["tool_name"] == "search_pubmed"
    assert record["usage"]["total_tokens"] == 25
    assert "private body" not in json.dumps(record)


@pytest.mark.parametrize(
    "serialized",
    [
        "",
        "{private-invalid-json",
        json.dumps(["private-invalid-record-shape"]),
        json.dumps(
            {
                "started_at": "private-invalid-timestamp",
                "status": "success",
                "usage": {"total_tokens": 5},
            }
        ),
        json.dumps(
            {
                "started_at": "2026-08-06T00:00:00+00:00",
                "status": "success",
                "usage": ["private-invalid-usage-shape"],
            }
        ),
        json.dumps(
            {
                "started_at": "2026-08-06T00:00:00+00:00",
                "status": "success",
                "usage": {"total_tokens": -1},
            }
        ),
        json.dumps(
            {
                "started_at": "2026-08-06T00:00:00+00:00",
                "status": "success",
                "usage": {"total_tokens": True},
            }
        ),
        json.dumps(
            {
                "started_at": "2026-08-06T00:00:00+00:00",
                "status": "success",
                "usage": {"total_tokens": "private-invalid-total"},
            }
        ),
    ],
    ids=(
        "blank-line",
        "invalid-json",
        "invalid-record-shape",
        "invalid-timestamp",
        "invalid-usage-shape",
        "negative-total",
        "boolean-total",
        "non-integer-total",
    ),
)
def test_budget_reader_rejects_damaged_ledger_without_rewriting(
    tmp_path: Path,
    serialized: str,
) -> None:
    path = tmp_path / "private-budget-ledger.jsonl"
    original = serialized + "\n"
    path.write_text(original, encoding="utf-8")

    with pytest.raises(ValueError) as caught:
        RunRecorder(path).total_tokens_for_date()

    assert str(caught.value) in {
        "运行日志第 1 行无法用于预算统计",
        "运行日志第 1 行的 total_tokens 非法",
    }
    assert "private" not in str(caught.value)
    assert path.read_text(encoding="utf-8") == original
