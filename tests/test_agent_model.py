import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from med_evidence_agent.agent_loop import AgentRunStatus
from med_evidence_agent.agent_model import DeepSeekAgentModel
from med_evidence_agent.agent_service import AgentAnalyzer, RecordedDecisionModel
from med_evidence_agent.analyzer import AsyncDailyTokenBudgetGate
from med_evidence_agent.errors import DeepSeekResponseError
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.settings import Settings
from med_evidence_agent.tool_calling import SEARCH_PUBMED_TOOL_NAME, SearchPubMedArgs
from med_evidence_agent.tool_registry import ToolDefinition, ToolRegistry


def make_settings(**overrides: Any) -> Settings:
    values = {
        "deepseek_api_key": "test-key",
        "deepseek_tool_base_url": "https://example.test/beta",
        "deepseek_model": "deepseek-v4-flash",
        "deepseek_timeout_seconds": 2,
        "deepseek_max_tokens": 4096,
        "deepseek_thinking_enabled": True,
        "deepseek_reasoning_effort": "high",
        **overrides,
    }
    return Settings(_env_file=None, **values)


def tool_call_response(
    request: httpx.Request,
    *,
    include_reasoning: bool = True,
    message_overrides: dict[str, Any] | None = None,
) -> httpx.Response:
    message: dict[str, Any] = {
        "content": "我会先检索公开资料。",
        "tool_calls": [
            {
                "id": "call-thinking-001",
                "type": "function",
                "function": {
                    "name": SEARCH_PUBMED_TOOL_NAME,
                    "arguments": json.dumps({"query": "diabetes exercise", "limit": 1}),
                },
            }
        ],
    }
    if include_reasoning:
        message["reasoning_content"] = "reasoning-private-marker-first-turn"
    if message_overrides:
        message.update(message_overrides)
    return httpx.Response(
        200,
        headers={"x-request-id": "req-thinking-tool"},
        json={
            "id": "chat-thinking-tool",
            "model": "deepseek-v4-flash",
            "choices": [{"finish_reason": "tool_calls", "message": message}],
            "usage": {
                "prompt_tokens": 30,
                "completion_tokens": 12,
                "total_tokens": 42,
                "completion_tokens_details": {"reasoning_tokens": 8},
            },
        },
        request=request,
    )


def terminal_response(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        headers={"x-request-id": "req-thinking-terminal"},
        json={
            "id": "chat-thinking-terminal",
            "model": "deepseek-v4-flash",
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {
                        "reasoning_content": "reasoning-private-marker-terminal",
                        "content": json.dumps(
                            {
                                "status": "answer",
                                "content": "基于公开来源的固定测试总结。",
                                "source_ids": ["PMID-12345678"],
                            },
                            ensure_ascii=False,
                        ),
                    },
                }
            ],
            "usage": {
                "prompt_tokens": 50,
                "completion_tokens": 15,
                "total_tokens": 65,
                "completion_tokens_details": {"reasoning_tokens": 9},
            },
        },
        request=request,
    )


def make_registry() -> ToolRegistry:
    async def search_pubmed(arguments: SearchPubMedArgs) -> dict[str, Any]:
        return {
            "query": arguments.query,
            "records": [{"source_id": "PMID-12345678"}],
        }

    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name=SEARCH_PUBMED_TOOL_NAME,
            arguments_model=SearchPubMedArgs,
            handler=search_pubmed,
        )
    )
    return registry


async def test_thinking_tool_call_preserves_reasoning_and_records_only_token_count(
    tmp_path: Path,
) -> None:
    payloads: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payloads.append(json.loads(request.content))
        if len(payloads) == 1:
            return tool_call_response(request)
        return terminal_response(request)

    log_path = tmp_path / "thinking-runs.jsonl"
    recorder = RunRecorder(log_path)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        model = RecordedDecisionModel(
            client=DeepSeekAgentModel(make_settings(), http_client=http_client),
            recorder=recorder,
            budget_gate=AsyncDailyTokenBudgetGate(recorder, 10_000),
        )
        result = await AgentAnalyzer(
            model=model,
            registry=make_registry(),
            recorder=recorder,
        ).analyze("整理糖尿病运动干预的公开证据")

    assert result.status is AgentRunStatus.ANSWER
    assert result.model_call_count == 2
    assert result.usage.total_tokens == 107
    assert result.usage.reasoning_tokens == 17
    assert payloads[0]["thinking"] == {"type": "enabled"}
    assert payloads[0]["reasoning_effort"] == "high"
    assistant_message = payloads[1]["messages"][2]
    assert assistant_message["content"] == "我会先检索公开资料。"
    assert assistant_message["reasoning_content"] == "reasoning-private-marker-first-turn"
    serialized_log = log_path.read_text(encoding="utf-8")
    assert '"reasoning_tokens": 8' in serialized_log
    assert '"reasoning_tokens": 9' in serialized_log
    assert "reasoning-private-marker" not in serialized_log


async def test_thinking_tool_call_requires_reasoning_content() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return tool_call_response(request, include_reasoning=False)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = DeepSeekAgentModel(make_settings(), http_client=http_client)
        with pytest.raises(DeepSeekResponseError) as caught:
            await client.create_decision([{"role": "user", "content": "公开医学证据"}])

    assert caught.value.response_error_code == "missing_reasoning_content"


@pytest.mark.parametrize(
    ("message_overrides", "expected_code"),
    [
        ({"reasoning_content": 42}, "invalid_reasoning_content"),
        ({"content": {"unexpected": "object"}}, "invalid_tool_call_content"),
    ],
)
async def test_thinking_tool_call_rejects_invalid_internal_message_fields(
    message_overrides: dict[str, Any],
    expected_code: str,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return tool_call_response(request, message_overrides=message_overrides)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = DeepSeekAgentModel(make_settings(), http_client=http_client)
        with pytest.raises(DeepSeekResponseError) as caught:
            await client.create_decision([{"role": "user", "content": "公开医学证据"}])

    assert caught.value.response_error_code == expected_code


async def test_disabled_thinking_omits_effort_and_accepts_tool_call_without_reasoning() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert payload["thinking"] == {"type": "disabled"}
        assert "reasoning_effort" not in payload
        return tool_call_response(request, include_reasoning=False)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        call = await DeepSeekAgentModel(
            make_settings(deepseek_thinking_enabled=False),
            http_client=http_client,
        ).create_decision([{"role": "user", "content": "公开医学证据"}])

    assert call.decision.to_assistant_message().get("reasoning_content") is None
