import json
from collections.abc import Callable

import httpx
import pytest

from med_evidence_agent.deepseek_client import DeepSeekClient
from med_evidence_agent.errors import (
    DeepSeekHTTPError,
    DeepSeekResponseError,
    DeepSeekTimeoutError,
)
from med_evidence_agent.models import QuestionType
from med_evidence_agent.settings import Settings
from med_evidence_agent.tool_calling import SEARCH_PUBMED_TOOL_NAME

Handler = Callable[[httpx.Request], httpx.Response]


def make_settings() -> Settings:
    return Settings(
        _env_file=None,
        deepseek_api_key="test-key",
        deepseek_base_url="https://example.test",
        deepseek_tool_base_url="https://example.test/beta",
        deepseek_model="deepseek-v4-flash",
        deepseek_timeout_seconds=2,
        deepseek_max_tokens=256,
    )


def run_with_handler(handler: Handler):
    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        client = DeepSeekClient(make_settings(), http_client=http_client)
        return client.analyze("公开医学证据主题")


def success_response(request: httpx.Request, content: str) -> httpx.Response:
    return httpx.Response(
        200,
        headers={"x-request-id": "req-test-success"},
        json={
            "id": "chat-test",
            "model": "deepseek-v4-flash",
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 12, "total_tokens": 32},
        },
        request=request,
    )


def tool_call_response(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        headers={"x-request-id": "req-tool-success"},
        json={
            "id": "chat-tool-test",
            "model": "deepseek-v4-flash",
            "choices": [
                {
                    "finish_reason": "tool_calls",
                    "message": {
                        "content": None,
                        "tool_calls": [
                            {
                                "index": 0,
                                "id": "call-real-shape-001",
                                "type": "function",
                                "function": {
                                    "name": SEARCH_PUBMED_TOOL_NAME,
                                    "arguments": json.dumps(
                                        {"query": "diabetes exercise", "limit": 2}
                                    ),
                                },
                            }
                        ],
                    },
                }
            ],
            "usage": {"prompt_tokens": 40, "completion_tokens": 10, "total_tokens": 50},
        },
        request=request,
    )


def test_success_returns_validated_query_and_metadata() -> None:
    content = json.dumps(
        {
            "research_topic": "公开糖尿病运动证据",
            "question_type": "guideline_search",
            "search_keywords": ["diabetes", "exercise guideline"],
        },
        ensure_ascii=False,
    )

    result = run_with_handler(lambda request: success_response(request, content))

    assert result.query.question_type is QuestionType.GUIDELINE_SEARCH
    assert result.request_id == "req-test-success"
    assert result.usage.total_tokens == 32


def test_request_contains_schema_timeout_and_max_tokens() -> None:
    content = json.dumps(
        {
            "research_topic": "公开医学证据",
            "question_type": "paper_search",
            "search_keywords": ["evidence"],
        }
    )

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert payload["max_tokens"] == 256
        assert payload["thinking"] == {"type": "enabled"}
        assert payload["reasoning_effort"] == "high"
        assert "research_topic" in payload["messages"][1]["content"]
        assert request.headers["authorization"] == "Bearer test-key"
        return success_response(request, content)

    run_with_handler(handler)


def test_http_error_keeps_status_provider_code_and_request_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401,
            headers={"x-request-id": "req-test-401"},
            json={
                "error": {
                    "code": "invalid_api_key",
                    "message": "Authentication failed for test-key",
                }
            },
            request=request,
        )

    with pytest.raises(DeepSeekHTTPError) as caught:
        run_with_handler(handler)

    assert caught.value.status_code == 401
    assert caught.value.provider_error_code == "invalid_api_key"
    assert caught.value.request_id == "req-test-401"
    assert "test-key" not in str(caught.value.to_record())


def test_timeout_is_normalized() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("simulated timeout", request=request)

    with pytest.raises(DeepSeekTimeoutError) as caught:
        run_with_handler(handler)

    assert caught.value.timeout_seconds == 2
    assert caught.value.to_record()["status"] == "timeout"


@pytest.mark.parametrize(
    ("content", "expected_code"),
    [
        ("", "empty_content"),
        ("not-json", "schema_validation_failed"),
        (
            json.dumps(
                {
                    "research_topic": "公开医学证据",
                    "question_type": "diagnosis",
                    "search_keywords": [],
                }
            ),
            "schema_validation_failed",
        ),
    ],
)
def test_empty_invalid_json_and_invalid_schema_are_rejected(
    content: str,
    expected_code: str,
) -> None:
    with pytest.raises(DeepSeekResponseError) as caught:
        run_with_handler(lambda request: success_response(request, content))

    assert caught.value.response_error_code == expected_code


def test_invalid_response_envelope_is_rejected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content="not-json", request=request)

    with pytest.raises(DeepSeekResponseError) as caught:
        run_with_handler(handler)

    assert caught.value.response_error_code == "invalid_envelope_json"


def test_real_tool_call_request_uses_beta_url_three_tools_and_forced_choice() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert str(request.url) == "https://example.test/beta/chat/completions"
        assert len(payload["tools"]) == 3
        assert payload["tool_choice"] == {
            "type": "function",
            "function": {"name": SEARCH_PUBMED_TOOL_NAME},
        }
        assert payload["thinking"] == {"type": "disabled"}
        assert request.headers["authorization"] == "Bearer test-key"
        return tool_call_response(request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        result = DeepSeekClient(make_settings(), http_client=http_client).select_tool(
            "公开糖尿病运动研究",
            tool_name=SEARCH_PUBMED_TOOL_NAME,
        )

    assert result.tool_call.id == "call-real-shape-001"
    assert result.tool_call.index == 0
    assert result.tool_call.function.name == SEARCH_PUBMED_TOOL_NAME
    assert result.request_id == "req-tool-success"
    assert result.usage.total_tokens == 50


def test_real_tool_call_request_supports_auto_choice() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content)["tool_choice"] == "auto"
        return tool_call_response(request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        result = DeepSeekClient(make_settings(), http_client=http_client).select_tool(
            "公开医学检索主题"
        )

    assert result.tool_call.function.name == SEARCH_PUBMED_TOOL_NAME


def test_real_tool_call_rejects_response_without_tool_calls() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "id": "chat-no-tool",
                "choices": [{"finish_reason": "stop", "message": {"content": "no tool"}}],
                "usage": {},
            },
            request=request,
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        client = DeepSeekClient(make_settings(), http_client=http_client)
        with pytest.raises(DeepSeekResponseError) as caught:
            client.select_tool("公开医学检索主题")

    assert caught.value.response_error_code == "invalid_tool_call_shape"
