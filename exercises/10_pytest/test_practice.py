"""pytest 示例：fixture、参数化、AsyncMock、异常断言和异步测试。"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock

import pytest
from practice import AnalysisError, analyze_question, normalize_keywords


@pytest.fixture
def valid_content() -> str:
    """fixture 为多个测试准备可复用输入。"""

    return json.dumps(
        {
            "research_topic": "2 型糖尿病运动干预",
            "question_type": "paper_search",
            "search_keywords": ["diabetes", "exercise"],
        },
        ensure_ascii=False,
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ([" Diabetes ", "exercise", "DIABETES"], ["diabetes", "exercise"]),
        (["", "  "], []),
        ([], []),
    ],
)
def test_normalize_keywords(raw: list[str], expected: list[str]) -> None:
    """参数化让同一种行为用多组输入验证。"""

    assert normalize_keywords(raw) == expected


@pytest.mark.asyncio
async def test_analyze_success(valid_content: str) -> None:
    provider = AsyncMock(return_value=valid_content)

    result = await analyze_question("公开医学证据问题", provider)

    assert result["question_type"] == "paper_search"
    assert result["search_keywords"] == ["diabetes", "exercise"]
    provider.assert_awaited_once_with("公开医学证据问题")


@pytest.mark.asyncio
async def test_invalid_input_does_not_call_provider() -> None:
    provider = AsyncMock()

    with pytest.raises(ValueError, match="至少 4 个字符"):
        await analyze_question("  ", provider)

    provider.assert_not_awaited()


@pytest.mark.asyncio
async def test_timeout_is_converted() -> None:
    provider = AsyncMock(side_effect=TimeoutError)

    with pytest.raises(AnalysisError, match="上游超时"):
        await analyze_question("公开医学证据问题", provider)


@pytest.mark.asyncio
async def test_upstream_error_is_converted() -> None:
    provider = AsyncMock(side_effect=RuntimeError("service unavailable"))

    with pytest.raises(AnalysisError, match="上游服务失败"):
        await analyze_question("公开医学证据问题", provider)


@pytest.mark.asyncio
async def test_empty_output_is_rejected() -> None:
    provider = AsyncMock(return_value="  ")

    with pytest.raises(AnalysisError, match="空内容"):
        await analyze_question("公开医学证据问题", provider)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("not-json", "非法 JSON"),
        (json.dumps({"research_topic": "only one field"}), "缺少字段"),
        (
            json.dumps(
                {
                    "research_topic": "topic",
                    "question_type": "paper_search",
                    "search_keywords": "not-a-list",
                }
            ),
            "必须是数组",
        ),
    ],
)
async def test_invalid_json_structure(content: str, message: str) -> None:
    provider = AsyncMock(return_value=content)

    with pytest.raises(AnalysisError, match=message):
        await analyze_question("公开医学证据问题", provider)
