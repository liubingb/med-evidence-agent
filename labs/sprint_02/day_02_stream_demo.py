"""用固定 SSE 事件演示 chunk/delta 聚合，不访问 DeepSeek。"""

from __future__ import annotations

import json

from labs.sprint_02.stream_reader import aggregate_sse_events

DEMO_EVENTS = [
    ": keep-alive",
    "",
    'data: {"choices":[{"delta":{"role":"assistant"},"finish_reason":null}]}',
    'data: {"choices":[{"delta":{"reasoning_content":"需要检查来源。"},"finish_reason":null}]}',
    'data: {"choices":[{"delta":{"content":"公开"},"finish_reason":null}]}',
    'data: {"choices":[{"delta":{"content":"证据不足"},"finish_reason":"stop"}]}',
    'data: {"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":4,"total_tokens":14}}',
    "data: [DONE]",
]


def main() -> int:
    result = aggregate_sse_events(DEMO_EVENTS)
    output = {
        "content": result.content,
        "reasoning_content": result.reasoning_content,
        "finish_reason": result.finish_reason,
        "usage": result.usage,
        "chunk_count": result.chunk_count,
        "network_request_sent": False,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
