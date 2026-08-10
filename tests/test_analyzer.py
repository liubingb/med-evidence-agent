import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from med_evidence_agent.analyzer import DailyTokenBudget, EvidenceAnalyzer, ToolCallSelector
from med_evidence_agent.deepseek_client import DeepSeekClient
from med_evidence_agent.errors import DailyTokenBudgetExceeded, TokenBudgetLedgerError
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.settings import Settings
from med_evidence_agent.tool_calling import SEARCH_PUBMED_TOOL_NAME


def write_success(path: Path, total_tokens: int) -> None:
    path.write_text(
        json.dumps(
            {
                "started_at": datetime.now(UTC).isoformat(),
                "status": "success",
                "usage": {"total_tokens": total_tokens},
            }
        )
        + "\n",
        encoding="utf-8",
    )


def test_daily_budget_allows_request_below_limit(tmp_path: Path) -> None:
    path = tmp_path / "runs.jsonl"
    write_success(path, 99)

    assert DailyTokenBudget(RunRecorder(path), token_budget=100).ensure_available() == 99


def test_daily_budget_blocks_before_http_request_and_records_error(tmp_path: Path) -> None:
    path = tmp_path / "runs.jsonl"
    write_success(path, 100)
    request_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1
        return httpx.Response(500, request=request)

    settings = Settings(
        _env_file=None,
        deepseek_api_key="test-key",
        deepseek_base_url="https://example.test",
    )
    recorder = RunRecorder(path)
    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        analyzer = EvidenceAnalyzer(
            client=DeepSeekClient(settings, http_client=http_client),
            recorder=recorder,
            budget=DailyTokenBudget(recorder, token_budget=100),
        )
        with pytest.raises(DailyTokenBudgetExceeded) as caught:
            analyzer.analyze("公开医学证据主题")

    assert request_count == 0
    assert caught.value.tokens_used == 100
    assert json.loads(path.read_text(encoding="utf-8").splitlines()[-1])["status"] == (
        "budget_exceeded"
    )


def test_daily_budget_ignores_previous_utc_day(tmp_path: Path) -> None:
    path = tmp_path / "runs.jsonl"
    path.write_text(
        json.dumps(
            {
                "started_at": "2020-01-01T00:00:00+00:00",
                "status": "success",
                "usage": {"total_tokens": 500},
            }
        )
        + "\n",
        encoding="utf-8",
    )

    assert RunRecorder(path).total_tokens_for_date() == 0


def test_structure_budget_ledger_damage_blocks_model_without_modifying_file(
    tmp_path: Path,
) -> None:
    path = tmp_path / "runs.jsonl"
    original_ledger = b'{"started_at":"private-ledger-line"}\nnot-json\n'
    path.write_bytes(original_ledger)
    request_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1
        return httpx.Response(500, request=request)

    settings = Settings(
        _env_file=None,
        deepseek_api_key="test-key",
        deepseek_base_url="https://example.test",
    )
    recorder = RunRecorder(path)
    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        analyzer = EvidenceAnalyzer(
            client=DeepSeekClient(settings, http_client=http_client),
            recorder=recorder,
            budget=DailyTokenBudget(recorder, token_budget=100),
        )
        with pytest.raises(TokenBudgetLedgerError) as caught:
            analyzer.analyze("private-structure-topic")

    assert caught.value.to_record() == {
        "status": "token_budget_ledger_unavailable",
        "error_type": "TokenBudgetLedgerError",
    }
    assert request_count == 0
    assert path.read_bytes() == original_ledger


def test_tool_call_selector_uses_budget_and_records_safe_success(tmp_path: Path) -> None:
    path = tmp_path / "runs.jsonl"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"x-request-id": "req-selector"},
            json={
                "id": "chat-selector",
                "model": "deepseek-v4-flash",
                "choices": [
                    {
                        "finish_reason": "tool_calls",
                        "message": {
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call-selector",
                                    "type": "function",
                                    "function": {
                                        "name": SEARCH_PUBMED_TOOL_NAME,
                                        "arguments": json.dumps({"query": "diabetes", "limit": 1}),
                                    },
                                }
                            ],
                        },
                    }
                ],
                "usage": {"prompt_tokens": 30, "completion_tokens": 5, "total_tokens": 35},
            },
            request=request,
        )

    settings = Settings(
        _env_file=None,
        deepseek_api_key="test-key",
        deepseek_tool_base_url="https://example.test/beta",
    )
    recorder = RunRecorder(path)
    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        selector = ToolCallSelector(
            client=DeepSeekClient(settings, http_client=http_client),
            recorder=recorder,
            budget=DailyTokenBudget(recorder, token_budget=100),
        )
        result = selector.select_tool(
            "公开糖尿病研究",
            tool_name=SEARCH_PUBMED_TOOL_NAME,
        )

    assert result.tool_call.function.name == SEARCH_PUBMED_TOOL_NAME
    record = json.loads(path.read_text(encoding="utf-8").splitlines()[-1])
    assert record["schema_name"] == "ToolCall"
    assert record["tool_name"] == SEARCH_PUBMED_TOOL_NAME
    assert "arguments" not in record
