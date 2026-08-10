import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from med_evidence_agent.agent_loop import AgentRunStatus
from med_evidence_agent.agent_model import AgentModelWorkflow, DeepSeekAgentModel
from med_evidence_agent.agent_service import AgentAnalyzer, RecordedDecisionModel
from med_evidence_agent.analyzer import AsyncDailyTokenBudgetGate
from med_evidence_agent.errors import DeepSeekResponseError
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.scope_policy import OUT_OF_SCOPE_REFUSAL_CONTENT
from med_evidence_agent.settings import Settings
from med_evidence_agent.tool_calling import (
    FINALIZE_ANALYSIS_TOOL_NAME,
    SEARCH_PUBMED_RAG_TOOL_NAME,
    SEARCH_PUBMED_TOOL_NAME,
    SearchPubMedArgs,
    SearchPubMedRagArgs,
)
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
    tool_name: str = SEARCH_PUBMED_TOOL_NAME,
    arguments: dict[str, Any] | None = None,
) -> httpx.Response:
    message: dict[str, Any] = {
        "content": "我会先检索公开资料。",
        "tool_calls": [
            {
                "id": "call-thinking-001",
                "type": "function",
                "function": {
                    "name": tool_name,
                    "arguments": json.dumps(
                        arguments or {"query": "diabetes exercise", "limit": 1}
                    ),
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
                    "finish_reason": "tool_calls",
                    "message": {
                        "reasoning_content": "reasoning-private-marker-terminal",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call-thinking-final-001",
                                "type": "function",
                                "function": {
                                    "name": FINALIZE_ANALYSIS_TOOL_NAME,
                                    "arguments": json.dumps(
                                        {
                                            "status": "answer",
                                            "content": "基于公开来源的固定测试总结。",
                                            "source_ids": ["PMID-12345678"],
                                        },
                                        ensure_ascii=False,
                                    ),
                                },
                            },
                        ],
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


def invalid_decision_response(
    request: httpx.Request,
    *,
    decision_kind: str,
    usage: Any,
) -> httpx.Response:
    if decision_kind == "terminal":
        choice = {
            "finish_reason": "stop",
            "message": {
                "content": "private-invalid-terminal-marker",
                "reasoning_content": "private-invalid-reasoning-marker",
            },
        }
    else:
        choice = {
            "finish_reason": "tool_calls",
            "message": {
                "content": "private-invalid-tool-marker",
                "reasoning_content": "private-invalid-reasoning-marker",
                "tool_calls": [
                    {
                        "id": "call-invalid",
                        "type": "function",
                        "function": {"name": SEARCH_PUBMED_TOOL_NAME},
                    }
                ],
            },
        }
    return httpx.Response(
        200,
        headers={"x-request-id": f"req-invalid-{decision_kind}"},
        json={
            "id": f"chat-invalid-{decision_kind}",
            "model": "deepseek-v4-flash",
            "choices": [choice],
            "usage": usage,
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


def make_online_rag_registry() -> ToolRegistry:
    async def search_pubmed_rag(arguments: SearchPubMedRagArgs) -> dict[str, Any]:
        return {
            "query": arguments.query,
            "hits": [
                {
                    "chunk": {
                        "source_id": "PMID-12345678",
                        "source_url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
                        "source": "pubmed",
                        "title": "Public diabetes exercise evidence",
                        "published_date": "2026",
                    }
                }
            ],
        }

    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name=SEARCH_PUBMED_RAG_TOOL_NAME,
            arguments_model=SearchPubMedRagArgs,
            handler=search_pubmed_rag,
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
    assert payloads[0]["tool_choice"] == "auto"
    assert "每一轮必须且只能调用一个工具" in payloads[0]["messages"][0]["content"]
    assert "不是通用聊天机器人" in payloads[0]["messages"][0]["content"]
    assert "默认决策顺序" in payloads[0]["messages"][0]["content"]
    assert OUT_OF_SCOPE_REFUSAL_CONTENT in payloads[0]["messages"][0]["content"]
    assert "finalize_analysis" in payloads[0]["messages"][0]["content"]
    assert {tool["function"]["name"] for tool in payloads[0]["tools"]} == {
        "search_pubmed",
        "search_trials",
        "get_source_metadata",
        "search_local_evidence",
        FINALIZE_ANALYSIS_TOOL_NAME,
    }
    assistant_message = payloads[1]["messages"][2]
    assert assistant_message["content"] == "我会先检索公开资料。"
    assert assistant_message["reasoning_content"] == "reasoning-private-marker-first-turn"
    serialized_log = log_path.read_text(encoding="utf-8")
    assert '"reasoning_tokens": 8' in serialized_log
    assert '"reasoning_tokens": 9' in serialized_log
    assert "reasoning-private-marker" not in serialized_log


async def test_online_pubmed_workflow_forces_search_then_terminal_without_thinking(
    tmp_path: Path,
) -> None:
    payloads: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payloads.append(json.loads(request.content))
        return (
            tool_call_response(
                request,
                tool_name=SEARCH_PUBMED_RAG_TOOL_NAME,
                arguments={"query": "diabetes exercise"},
            )
            if len(payloads) == 1
            else terminal_response(request)
        )

    log_path = tmp_path / "online-pubmed-runs.jsonl"
    recorder = RunRecorder(log_path)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        model = RecordedDecisionModel(
            client=DeepSeekAgentModel(
                make_settings(),
                http_client=http_client,
                workflow=AgentModelWorkflow.ONLINE_PUBMED,
            ),
            recorder=recorder,
            budget_gate=AsyncDailyTokenBudgetGate(recorder, 10_000),
        )
        result = await AgentAnalyzer(
            model=model,
            registry=make_online_rag_registry(),
            recorder=recorder,
            max_model_turns=2,
        ).analyze("整理糖尿病运动干预的在线 PubMed 证据")

    assert result.status is AgentRunStatus.ANSWER
    assert result.model_call_count == 2
    assert result.tool_execution_count == 1
    assert len(result.sources) == 1
    assert result.sources[0].source_id == "PMID-12345678"
    assert result.sources[0].title == "Public diabetes exercise evidence"
    assert str(result.sources[0].source_url) == ("https://pubmed.ncbi.nlm.nih.gov/12345678/")
    assert [payload["thinking"] for payload in payloads] == [
        {"type": "disabled"},
        {"type": "disabled"},
    ]
    assert all("reasoning_effort" not in payload for payload in payloads)
    assert [payload["tools"][0]["function"]["name"] for payload in payloads] == [
        SEARCH_PUBMED_RAG_TOOL_NAME,
        FINALIZE_ANALYSIS_TOOL_NAME,
    ]
    assert [payload["tool_choice"]["function"]["name"] for payload in payloads] == [
        SEARCH_PUBMED_RAG_TOOL_NAME,
        FINALIZE_ANALYSIS_TOOL_NAME,
    ]
    assert all(len(payload["tools"]) == 1 for payload in payloads)
    assert "不是通用聊天机器人" in payloads[0]["messages"][0]["content"]
    assert "应用层范围预检" in payloads[0]["messages"][0]["content"]
    assert OUT_OF_SCOPE_REFUSAL_CONTENT in payloads[0]["messages"][0]["content"]


async def test_terminal_tool_rejects_invalid_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        response = terminal_response(request)
        payload = response.json()
        payload["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] = json.dumps(
            {
                "status": "answer",
                "content": "缺少来源。",
                "source_ids": [],
            },
            ensure_ascii=False,
        )
        return httpx.Response(200, json=payload, request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = DeepSeekAgentModel(make_settings(), http_client=http_client)
        with pytest.raises(DeepSeekResponseError) as caught:
            await client.create_decision([{"role": "user", "content": "公开医学证据"}])

    assert caught.value.response_error_code == "invalid_terminal_tool_payload"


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
        assert payload["tool_choice"] == "required"
        assert "reasoning_effort" not in payload
        return tool_call_response(request, include_reasoning=False)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        call = await DeepSeekAgentModel(
            make_settings(deepseek_thinking_enabled=False),
            http_client=http_client,
        ).create_decision([{"role": "user", "content": "公开医学证据"}])

    assert call.decision.to_assistant_message().get("reasoning_content") is None


@pytest.mark.parametrize(
    ("decision_kind", "expected_code"),
    [
        ("terminal", "invalid_terminal_payload"),
        ("tool_call", "invalid_tool_call_shape"),
    ],
)
async def test_invalid_decision_records_confirmed_usage_without_response_body(
    tmp_path: Path,
    decision_kind: str,
    expected_code: str,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return invalid_decision_response(
            request,
            decision_kind=decision_kind,
            usage={
                "prompt_tokens": 20,
                "completion_tokens": 7,
                "total_tokens": 27,
                "completion_tokens_details": {"reasoning_tokens": 4},
            },
        )

    log_path = tmp_path / f"invalid-{decision_kind}.jsonl"
    recorder = RunRecorder(log_path)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        model = RecordedDecisionModel(
            client=DeepSeekAgentModel(make_settings(), http_client=http_client),
            recorder=recorder,
            budget_gate=AsyncDailyTokenBudgetGate(recorder, 10_000),
        )
        with pytest.raises(DeepSeekResponseError) as caught:
            await model.decide([{"role": "user", "content": "private-invalid-prompt-marker"}])

    assert caught.value.response_error_code == expected_code
    assert caught.value.usage is not None
    assert caught.value.usage.total_tokens == 27
    assert recorder.total_tokens_for_date() == 27
    record = json.loads(log_path.read_text(encoding="utf-8"))
    assert record["status"] == "response_error"
    assert record["schema_name"] == "AgentDecision"
    assert record["usage"]["total_tokens"] == 27
    assert record["usage"]["completion_tokens_details"] == {"reasoning_tokens": 4}
    serialized = log_path.read_text(encoding="utf-8")
    assert "private-invalid" not in serialized
    assert "reasoning_content" not in serialized


async def test_invalid_decision_does_not_account_for_damaged_usage(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return invalid_decision_response(
            request,
            decision_kind="terminal",
            usage={"prompt_tokens": 20, "completion_tokens": 7, "total_tokens": -1},
        )

    log_path = tmp_path / "damaged-usage.jsonl"
    recorder = RunRecorder(log_path)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        model = RecordedDecisionModel(
            client=DeepSeekAgentModel(make_settings(), http_client=http_client),
            recorder=recorder,
            budget_gate=AsyncDailyTokenBudgetGate(recorder, 10_000),
        )
        with pytest.raises(DeepSeekResponseError) as caught:
            await model.decide([{"role": "user", "content": "private-damaged-prompt"}])

    assert caught.value.response_error_code == "invalid_terminal_payload"
    assert caught.value.usage is None
    assert recorder.total_tokens_for_date() == 0
    record = json.loads(log_path.read_text(encoding="utf-8"))
    assert "usage" not in record
    assert "private-" not in json.dumps(record)


async def test_valid_decision_rejects_damaged_usage_without_accounting(
    tmp_path: Path,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "id": "chat-valid-decision-invalid-usage",
                "model": "deepseek-v4-flash",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "content": json.dumps(
                                {
                                    "status": "clarify",
                                    "content": "请补充公开医学主题。",
                                    "source_ids": [],
                                },
                                ensure_ascii=False,
                            )
                        },
                    }
                ],
                "usage": {"total_tokens": {"private": "damaged"}},
            },
            request=request,
        )

    log_path = tmp_path / "valid-decision-damaged-usage.jsonl"
    recorder = RunRecorder(log_path)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        model = RecordedDecisionModel(
            client=DeepSeekAgentModel(
                make_settings(deepseek_thinking_enabled=False),
                http_client=http_client,
            ),
            recorder=recorder,
            budget_gate=AsyncDailyTokenBudgetGate(recorder, 10_000),
        )
        with pytest.raises(DeepSeekResponseError) as caught:
            await model.decide([{"role": "user", "content": "private-prompt"}])

    assert caught.value.response_error_code == "invalid_usage"
    assert caught.value.usage is None
    assert recorder.total_tokens_for_date() == 0
    record = json.loads(log_path.read_text(encoding="utf-8"))
    assert "usage" not in record
    assert "private" not in json.dumps(record)
