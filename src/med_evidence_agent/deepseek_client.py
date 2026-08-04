"""可测试的 DeepSeek 结构化证据查询客户端。"""

from __future__ import annotations

import json
from time import perf_counter
from typing import Any

import httpx
from pydantic import ValidationError

from med_evidence_agent.errors import (
    DeepSeekHTTPError,
    DeepSeekNetworkError,
    DeepSeekResponseError,
    DeepSeekTimeoutError,
)
from med_evidence_agent.models import (
    EvidenceQuery,
    EvidenceQueryResult,
    TokenUsage,
    evidence_query_schema,
)
from med_evidence_agent.settings import Settings
from med_evidence_agent.tool_calling import (
    ToolCallResult,
    build_tool_selection_payload,
    extract_first_tool_call,
)
from med_evidence_agent.tool_errors import InvalidToolCallError


class DeepSeekClient:
    """向 DeepSeek 发起一次 JSON Output 请求并进行 Pydantic 校验。

    测试可以注入带 ``MockTransport`` 的 ``httpx.Client``，因此不会访问网络。
    """

    def __init__(self, settings: Settings, *, http_client: httpx.Client | None = None) -> None:
        self.settings = settings
        self.http_client = http_client

    def analyze(self, topic: str) -> EvidenceQueryResult:
        """把公开医学主题转换成经过 Schema 校验的检索查询。"""
        if not topic.strip():
            raise ValueError("topic 不能为空")

        if self.http_client is not None:
            return self._send(self.http_client, topic)

        with httpx.Client(timeout=self.settings.deepseek_timeout_seconds) as client:
            return self._send(client, topic)

    def select_tool(self, topic: str, *, tool_name: str | None = None) -> ToolCallResult:
        """发送三个 strict 工具并返回模型生成的第一个真实 Tool Call。"""
        if not topic.strip():
            raise ValueError("topic 不能为空")

        if self.http_client is not None:
            return self._send_tool_call(self.http_client, topic, tool_name=tool_name)

        with httpx.Client(timeout=self.settings.deepseek_timeout_seconds) as client:
            return self._send_tool_call(client, topic, tool_name=tool_name)

    def _send(self, client: httpx.Client, topic: str) -> EvidenceQueryResult:
        started = perf_counter()
        try:
            response = client.post(
                f"{self.settings.deepseek_base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.settings.require_api_key()}",
                    "Content-Type": "application/json",
                },
                json=self._build_payload(topic),
                timeout=self.settings.deepseek_timeout_seconds,
            )
        except httpx.TimeoutException as error:
            latency_ms = self._elapsed_ms(started)
            raise DeepSeekTimeoutError(
                f"DeepSeek 请求超过 {self.settings.deepseek_timeout_seconds:g} 秒",
                timeout_seconds=self.settings.deepseek_timeout_seconds,
                latency_ms=latency_ms,
            ) from error
        except httpx.RequestError as error:
            raise DeepSeekNetworkError(
                "DeepSeek 网络请求失败",
                latency_ms=self._elapsed_ms(started),
            ) from error

        latency_ms = self._elapsed_ms(started)
        request_id = response.headers.get("x-request-id")
        if response.is_error:
            raise self._http_error(response, request_id=request_id, latency_ms=latency_ms)

        try:
            envelope = response.json()
        except json.JSONDecodeError as error:
            raise DeepSeekResponseError(
                "DeepSeek 响应体不是 JSON",
                response_error_code="invalid_envelope_json",
                request_id=request_id,
                latency_ms=latency_ms,
            ) from error

        content = self._extract_content(
            envelope,
            request_id=request_id,
            latency_ms=latency_ms,
        )
        try:
            query = EvidenceQuery.model_validate_json(content)
        except ValidationError as error:
            raise DeepSeekResponseError(
                f"DeepSeek 输出未通过 EvidenceQuery 校验：{error.error_count()} 个错误",
                response_error_code="schema_validation_failed",
                request_id=request_id,
                latency_ms=latency_ms,
            ) from error

        completion_id = envelope.get("id")
        return EvidenceQueryResult(
            query=query,
            request_id=request_id or (completion_id if isinstance(completion_id, str) else None),
            model=str(envelope.get("model") or self.settings.deepseek_model),
            latency_ms=latency_ms,
            usage=TokenUsage.model_validate(envelope.get("usage") or {}),
        )

    def _send_tool_call(
        self,
        client: httpx.Client,
        topic: str,
        *,
        tool_name: str | None,
    ) -> ToolCallResult:
        started = perf_counter()
        try:
            response = client.post(
                f"{self.settings.deepseek_tool_base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.settings.require_api_key()}",
                    "Content-Type": "application/json",
                },
                json=build_tool_selection_payload(
                    topic,
                    model=self.settings.deepseek_model,
                    max_tokens=self.settings.deepseek_max_tokens,
                    tool_name=tool_name,
                ),
                timeout=self.settings.deepseek_timeout_seconds,
            )
        except httpx.TimeoutException as error:
            raise DeepSeekTimeoutError(
                f"DeepSeek Tool Call 超过 {self.settings.deepseek_timeout_seconds:g} 秒",
                timeout_seconds=self.settings.deepseek_timeout_seconds,
                latency_ms=self._elapsed_ms(started),
            ) from error
        except httpx.RequestError as error:
            raise DeepSeekNetworkError(
                "DeepSeek Tool Call 网络请求失败",
                latency_ms=self._elapsed_ms(started),
            ) from error

        latency_ms = self._elapsed_ms(started)
        request_id = response.headers.get("x-request-id")
        if response.is_error:
            raise self._http_error(response, request_id=request_id, latency_ms=latency_ms)

        try:
            envelope = response.json()
        except json.JSONDecodeError as error:
            raise DeepSeekResponseError(
                "DeepSeek Tool Call 响应体不是 JSON",
                response_error_code="invalid_envelope_json",
                request_id=request_id,
                latency_ms=latency_ms,
            ) from error

        try:
            tool_call = extract_first_tool_call(envelope)
        except InvalidToolCallError as error:
            raise DeepSeekResponseError(
                "DeepSeek 未返回合法 Tool Call",
                response_error_code=error.response_error_code,
                request_id=request_id,
                latency_ms=latency_ms,
            ) from error

        completion_id = envelope.get("id")
        return ToolCallResult(
            tool_call=tool_call,
            request_id=request_id or (completion_id if isinstance(completion_id, str) else None),
            model=str(envelope.get("model") or self.settings.deepseek_model),
            latency_ms=latency_ms,
            usage=TokenUsage.model_validate(envelope.get("usage") or {}),
        )

    def _build_payload(self, topic: str) -> dict[str, Any]:
        schema_text = json.dumps(evidence_query_schema(), ensure_ascii=False)
        payload: dict[str, Any] = {
            "model": self.settings.deepseek_model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "你是公开医学证据检索助手，只做资料检索意图结构化，不提供诊断、"
                        "用药、剂量或治疗建议。严格按照给定 JSON Schema 返回一个 JSON 对象。"
                    ),
                },
                {
                    "role": "user",
                    "content": f"JSON Schema：{schema_text}\n公开医学检索主题：{topic}",
                },
            ],
            "response_format": {"type": "json_object"},
            "thinking": {
                "type": "enabled" if self.settings.deepseek_thinking_enabled else "disabled"
            },
            "max_tokens": self.settings.deepseek_max_tokens,
        }
        if self.settings.deepseek_thinking_enabled:
            payload["reasoning_effort"] = self.settings.deepseek_reasoning_effort
        return payload

    @staticmethod
    def _extract_content(
        envelope: dict[str, Any],
        *,
        request_id: str | None,
        latency_ms: int,
    ) -> str:
        try:
            content = envelope["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise DeepSeekResponseError(
                "DeepSeek 响应缺少 choices[0].message.content",
                response_error_code="invalid_response_shape",
                request_id=request_id,
                latency_ms=latency_ms,
            ) from error

        if not isinstance(content, str) or not content.strip():
            raise DeepSeekResponseError(
                "DeepSeek 返回了空内容",
                response_error_code="empty_content",
                request_id=request_id,
                latency_ms=latency_ms,
            )
        return content

    @staticmethod
    def _http_error(
        response: httpx.Response,
        *,
        request_id: str | None,
        latency_ms: int,
    ) -> DeepSeekHTTPError:
        provider_error_code: str | None = None
        try:
            body = response.json()
            error_data = body.get("error", {}) if isinstance(body, dict) else {}
            if isinstance(error_data, dict):
                code = error_data.get("code")
                provider_error_code = str(code) if code is not None else None
        except json.JSONDecodeError:
            pass

        return DeepSeekHTTPError(
            f"DeepSeek 返回 HTTP {response.status_code}",
            status_code=response.status_code,
            provider_error_code=provider_error_code,
            request_id=request_id,
            latency_ms=latency_ms,
        )

    @staticmethod
    def _elapsed_ms(started: float) -> int:
        return round((perf_counter() - started) * 1000)
