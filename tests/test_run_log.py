import json
from pathlib import Path

from med_evidence_agent.errors import DeepSeekHTTPError
from med_evidence_agent.models import EvidenceQuery, EvidenceQueryResult, TokenUsage
from med_evidence_agent.run_log import RunRecorder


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
