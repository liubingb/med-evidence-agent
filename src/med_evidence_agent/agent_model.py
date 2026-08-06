"""DeepSeek 非流式异步 Agent 决策适配器。"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from time import perf_counter
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from med_evidence_agent.agent_loop import (
    AgentDecision,
    Message,
    TerminalDecision,
    TerminalStatus,
    ToolCallDecision,
)
from med_evidence_agent.errors import (
    DeepSeekHTTPError,
    DeepSeekNetworkError,
    DeepSeekResponseError,
    DeepSeekTimeoutError,
)
from med_evidence_agent.models import TokenUsage
from med_evidence_agent.settings import Settings
from med_evidence_agent.tool_calling import (
    FINALIZE_ANALYSIS_TOOL_NAME,
    ToolCall,
    agent_tool_definitions,
)


class TerminalPayload(BaseModel):
    """模型不调用工具时必须返回的终态 JSON。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    status: TerminalStatus
    content: str = Field(strict=True, min_length=1, max_length=4000)
    source_ids: tuple[str, ...] = Field(default=(), max_length=20)


@dataclass(frozen=True, slots=True)
class AgentModelCall:
    """单次真实模型决策及其可安全记录的元数据。"""

    decision: AgentDecision
    request_id: str | None
    model: str
    latency_ms: int
    usage: TokenUsage


class DeepSeekAgentModel:
    """使用 ``httpx.AsyncClient`` 返回一次 Agent 决策。"""

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self.http_client = http_client

    async def create_decision(self, messages: Sequence[Message]) -> AgentModelCall:
        """发送完整必要消息历史，并解析一个工具调用或终态。"""
        if not messages:
            raise ValueError("messages 不能为空")
        if self.http_client is not None:
            return await self._send(self.http_client, messages)

        async with httpx.AsyncClient(timeout=self.settings.deepseek_timeout_seconds) as client:
            return await self._send(client, messages)

    async def _send(
        self,
        client: httpx.AsyncClient,
        messages: Sequence[Message],
    ) -> AgentModelCall:
        started = perf_counter()
        try:
            response = await client.post(
                f"{self.settings.deepseek_tool_base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.settings.require_api_key()}",
                    "Content-Type": "application/json",
                },
                json=self._build_payload(messages),
                timeout=self.settings.deepseek_timeout_seconds,
            )
        except httpx.TimeoutException as error:
            raise DeepSeekTimeoutError(
                f"DeepSeek Agent 决策超过 {self.settings.deepseek_timeout_seconds:g} 秒",
                timeout_seconds=self.settings.deepseek_timeout_seconds,
                latency_ms=self._elapsed_ms(started),
            ) from error
        except httpx.RequestError as error:
            raise DeepSeekNetworkError(
                "DeepSeek Agent 决策网络请求失败",
                latency_ms=self._elapsed_ms(started),
            ) from error

        latency_ms = self._elapsed_ms(started)
        request_id = response.headers.get("x-request-id")
        if response.is_error:
            raise self._http_error(
                response,
                request_id=request_id,
                latency_ms=latency_ms,
            )

        try:
            envelope = response.json()
        except json.JSONDecodeError as error:
            raise DeepSeekResponseError(
                "DeepSeek Agent 响应体不是 JSON",
                response_error_code="invalid_envelope_json",
                request_id=request_id,
                latency_ms=latency_ms,
            ) from error

        completion_id = envelope.get("id") if isinstance(envelope, dict) else None
        response_model = envelope.get("model") if isinstance(envelope, dict) else None
        response_usage = envelope.get("usage") if isinstance(envelope, dict) else None
        resolved_request_id = request_id or (
            completion_id if isinstance(completion_id, str) else None
        )
        usage, usage_is_valid, usage_is_confirmed = self._parse_response_usage(response_usage)
        try:
            decision = self._extract_decision(
                envelope,
                request_id=resolved_request_id,
                latency_ms=latency_ms,
                thinking_enabled=self.settings.deepseek_thinking_enabled,
            )
        except DeepSeekResponseError as error:
            if usage_is_confirmed:
                error.usage = usage
            raise

        if not usage_is_valid:
            raise DeepSeekResponseError(
                "DeepSeek Agent usage 未通过合同校验",
                response_error_code="invalid_usage",
                request_id=resolved_request_id,
                latency_ms=latency_ms,
            )
        return AgentModelCall(
            decision=decision,
            request_id=resolved_request_id,
            model=str(response_model or self.settings.deepseek_model),
            latency_ms=latency_ms,
            usage=usage,
        )

    @staticmethod
    def _parse_response_usage(response_usage: Any) -> tuple[TokenUsage, bool, bool]:
        """解析 usage；缺失保持兼容，损坏值不得用于失败预算对账。"""
        if response_usage is None:
            return TokenUsage(), True, False
        try:
            return TokenUsage.model_validate(response_usage), True, True
        except ValidationError:
            return TokenUsage(), False, False

    def _build_payload(self, messages: Sequence[Message]) -> dict[str, Any]:
        system_message = {
            "role": "system",
            "content": (
                "你是公开医学证据整理 Agent。只使用提供的公开资料工具，不提供诊断、"
                "个体化用药、剂量或治疗建议。信息不足时返回 clarify；请求越界时返回 "
                "refuse；可用 search_local_evidence 查询版本化本地公开语料，用 "
                "search_pubmed 查询在线 PubMed；只有工具 observation 中出现过的 "
                "source_id 才能用于 answer。每一轮必须且只能调用一个工具，不得并行调用多个工具；"
                "需要更多证据时下一轮再调用一个资料工具。准备结束时必须调用且只调用 "
                "finalize_analysis，以结构化参数提交 answer、clarify 或 refuse；"
                "不得直接输出最终文本。"
                "answer 必须提供已观察的 source_ids，clarify/refuse 的 source_ids 必须为空。"
            ),
        }
        payload: dict[str, Any] = {
            "model": self.settings.deepseek_model,
            "messages": [system_message, *messages],
            "tools": agent_tool_definitions(),
            # DeepSeek Thinking 当前拒绝 ``required``；非 Thinking 模式则用它
            # 保证模型通过 strict 工具提交检索决策或结构化终态。
            "tool_choice": ("auto" if self.settings.deepseek_thinking_enabled else "required"),
            "thinking": {
                "type": "enabled" if self.settings.deepseek_thinking_enabled else "disabled"
            },
            "max_tokens": self.settings.deepseek_max_tokens,
        }
        if self.settings.deepseek_thinking_enabled:
            payload["reasoning_effort"] = self.settings.deepseek_reasoning_effort
        return payload

    @staticmethod
    def _extract_decision(
        envelope: Any,
        *,
        request_id: str | None,
        latency_ms: int,
        thinking_enabled: bool,
    ) -> AgentDecision:
        try:
            choice = envelope["choices"][0]
            message = choice["message"]
            finish_reason = choice["finish_reason"]
        except (KeyError, IndexError, TypeError) as error:
            raise DeepSeekResponseError(
                "DeepSeek Agent 响应缺少首个 choice",
                response_error_code="invalid_response_shape",
                request_id=request_id,
                latency_ms=latency_ms,
            ) from error

        if finish_reason == "tool_calls":
            tool_calls = message.get("tool_calls") if isinstance(message, dict) else None
            if not isinstance(tool_calls, list) or len(tool_calls) != 1:
                raise DeepSeekResponseError(
                    "每次 Agent 决策必须恰好返回一个 Tool Call",
                    response_error_code="invalid_tool_call_count",
                    request_id=request_id,
                    latency_ms=latency_ms,
                )
            content = message.get("content") if isinstance(message, dict) else None
            reasoning_content = (
                message.get("reasoning_content") if isinstance(message, dict) else None
            )
            if content is not None and not isinstance(content, str):
                raise DeepSeekResponseError(
                    "DeepSeek Agent Tool Call content 类型非法",
                    response_error_code="invalid_tool_call_content",
                    request_id=request_id,
                    latency_ms=latency_ms,
                )
            if reasoning_content is not None and not isinstance(reasoning_content, str):
                raise DeepSeekResponseError(
                    "DeepSeek Agent reasoning_content 类型非法",
                    response_error_code="invalid_reasoning_content",
                    request_id=request_id,
                    latency_ms=latency_ms,
                )
            if thinking_enabled and reasoning_content is None:
                raise DeepSeekResponseError(
                    "DeepSeek Agent thinking Tool Call 缺少 reasoning_content",
                    response_error_code="missing_reasoning_content",
                    request_id=request_id,
                    latency_ms=latency_ms,
                )
            try:
                tool_call = ToolCall.model_validate(tool_calls[0])
            except ValidationError as error:
                raise DeepSeekResponseError(
                    "DeepSeek Agent Tool Call 未通过合同校验",
                    response_error_code="invalid_tool_call_shape",
                    request_id=request_id,
                    latency_ms=latency_ms,
                ) from error
            if tool_call.function.name == FINALIZE_ANALYSIS_TOOL_NAME:
                try:
                    terminal = TerminalPayload.model_validate_json(tool_call.function.arguments)
                    return TerminalDecision(
                        status=terminal.status,
                        content=terminal.content,
                        source_ids=terminal.source_ids,
                    )
                except (ValidationError, ValueError) as error:
                    raise DeepSeekResponseError(
                        "DeepSeek Agent 终态工具参数未通过合同校验",
                        response_error_code="invalid_terminal_tool_payload",
                        request_id=request_id,
                        latency_ms=latency_ms,
                    ) from error
            return ToolCallDecision(
                tool_call,
                content=content,
                reasoning_content=reasoning_content,
            )

        if finish_reason != "stop":
            raise DeepSeekResponseError(
                "DeepSeek Agent 未正常结束本次决策",
                response_error_code=f"finish_reason_{finish_reason or 'missing'}",
                request_id=request_id,
                latency_ms=latency_ms,
            )

        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise DeepSeekResponseError(
                "DeepSeek Agent 返回了空终态",
                response_error_code="empty_terminal_content",
                request_id=request_id,
                latency_ms=latency_ms,
            )
        try:
            terminal = TerminalPayload.model_validate_json(content)
            return TerminalDecision(
                status=terminal.status,
                content=terminal.content,
                source_ids=terminal.source_ids,
            )
        except (ValidationError, ValueError) as error:
            raise DeepSeekResponseError(
                "DeepSeek Agent 终态未通过合同校验",
                response_error_code="invalid_terminal_payload",
                request_id=request_id,
                latency_ms=latency_ms,
            ) from error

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
