"""不访问网络的最小 SSE chunk/delta 聚合器。"""

from __future__ import annotations

import json
from collections.abc import Iterable
from copy import deepcopy
from dataclasses import dataclass
from typing import Any


class StreamProtocolError(ValueError):
    """流式事件无法安全聚合时返回稳定错误码。"""

    def __init__(self, error_code: str) -> None:
        super().__init__("流式响应协议错误")
        self.error_code = error_code

    def to_record(self) -> dict[str, str]:
        return {
            "status": "stream_error",
            "error_type": type(self).__name__,
            "error_code": self.error_code,
        }


@dataclass(frozen=True, slots=True)
class StreamResult:
    """完整聚合结果；不保存原始 SSE 行。"""

    content: str
    reasoning_content: str
    finish_reason: str | None
    usage: dict[str, Any] | None
    chunk_count: int


def aggregate_sse_events(events: Iterable[str]) -> StreamResult:
    """聚合固定 SSE 行，忽略空行和 keep-alive，并要求 ``[DONE]``。"""
    content_parts: list[str] = []
    reasoning_parts: list[str] = []
    finish_reason: str | None = None
    usage: dict[str, Any] | None = None
    chunk_count = 0
    saw_done = False

    for raw_event in events:
        event = raw_event.strip()
        if not event or event.startswith(":"):
            continue
        if not event.startswith("data:"):
            raise StreamProtocolError("invalid_sse_event")

        payload_text = event.removeprefix("data:").strip()
        if payload_text == "[DONE]":
            saw_done = True
            break

        try:
            payload = json.loads(payload_text)
        except json.JSONDecodeError as error:
            raise StreamProtocolError("invalid_chunk_json") from error
        if not isinstance(payload, dict):
            raise StreamProtocolError("invalid_chunk_shape")

        chunk_count += 1
        raw_usage = payload.get("usage")
        if raw_usage is not None:
            if not isinstance(raw_usage, dict):
                raise StreamProtocolError("invalid_usage_shape")
            usage = deepcopy(raw_usage)

        choices = payload.get("choices", [])
        if not isinstance(choices, list):
            raise StreamProtocolError("invalid_choices_shape")
        if not choices:
            continue

        choice = choices[0]
        if not isinstance(choice, dict):
            raise StreamProtocolError("invalid_choice_shape")
        delta = choice.get("delta", {})
        if not isinstance(delta, dict):
            raise StreamProtocolError("invalid_delta_shape")

        _append_optional_text(content_parts, delta.get("content"), "invalid_content_delta")
        _append_optional_text(
            reasoning_parts,
            delta.get("reasoning_content"),
            "invalid_reasoning_delta",
        )

        raw_finish_reason = choice.get("finish_reason")
        if raw_finish_reason is not None:
            if not isinstance(raw_finish_reason, str):
                raise StreamProtocolError("invalid_finish_reason")
            finish_reason = raw_finish_reason

    if not saw_done:
        raise StreamProtocolError("missing_done")

    return StreamResult(
        content="".join(content_parts),
        reasoning_content="".join(reasoning_parts),
        finish_reason=finish_reason,
        usage=usage,
        chunk_count=chunk_count,
    )


def _append_optional_text(parts: list[str], value: Any, error_code: str) -> None:
    if value is None:
        return
    if not isinstance(value, str):
        raise StreamProtocolError(error_code)
    parts.append(value)
