import pytest

from labs.sprint_02.stream_reader import (
    StreamProtocolError,
    aggregate_sse_events,
)


def test_stream_reader_aggregates_deltas_finish_reason_and_usage() -> None:
    result = aggregate_sse_events(
        [
            ": keep-alive",
            "",
            'data: {"choices":[{"delta":{"reasoning_content":"检查来源。"},"finish_reason":null}]}',
            'data: {"choices":[{"delta":{"content":"公开"},"finish_reason":null}]}',
            'data: {"choices":[{"delta":{"content":"证据不足"},"finish_reason":"stop"}]}',
            'data: {"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":4,'
            '"total_tokens":14}}',
            "data: [DONE]",
        ]
    )

    assert result.content == "公开证据不足"
    assert result.reasoning_content == "检查来源。"
    assert result.finish_reason == "stop"
    assert result.usage == {
        "prompt_tokens": 10,
        "completion_tokens": 4,
        "total_tokens": 14,
    }
    assert result.chunk_count == 4


@pytest.mark.parametrize(
    ("events", "error_code"),
    [
        (["data: {}"], "missing_done"),
        (["data: not-json", "data: [DONE]"], "invalid_chunk_json"),
        (
            ['data: {"choices":[{"delta":[]}]}', "data: [DONE]"],
            "invalid_delta_shape",
        ),
    ],
)
def test_stream_reader_rejects_incomplete_or_invalid_events(
    events: list[str],
    error_code: str,
) -> None:
    with pytest.raises(StreamProtocolError) as caught:
        aggregate_sse_events(events)

    assert caught.value.to_record() == {
        "status": "stream_error",
        "error_type": "StreamProtocolError",
        "error_code": error_code,
    }
