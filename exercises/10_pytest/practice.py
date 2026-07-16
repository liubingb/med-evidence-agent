"""10 pytest 被测代码：关键词处理和一个可注入异步 Provider 的分析函数。"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

Provider = Callable[[str], Awaitable[str]]


class AnalysisError(RuntimeError):
    """统一表示上游超时、失败、空输出或 JSON 结构错误。"""


def normalize_keywords(keywords: list[str]) -> list[str]:
    """清理、过滤空值、转小写并保持顺序去重。"""

    cleaned = (keyword.strip().lower() for keyword in keywords)
    return list(dict.fromkeys(keyword for keyword in cleaned if keyword))


def validate_payload(data: Any) -> dict[str, Any]:
    """教学用手工结构验证；正式主项目会使用 Pydantic。"""

    if not isinstance(data, dict):
        raise AnalysisError("JSON 最外层必须是对象")

    required = {"research_topic", "question_type", "search_keywords"}
    missing = required - data.keys()
    if missing:
        raise AnalysisError(f"缺少字段：{', '.join(sorted(missing))}")
    if not isinstance(data["search_keywords"], list):
        raise AnalysisError("search_keywords 必须是数组")
    return data


async def analyze_question(question: str, provider: Provider) -> dict[str, Any]:
    """调用可注入 Provider，并把预期失败转换成统一异常。"""

    question = question.strip()
    if len(question) < 4:
        raise ValueError("question 至少 4 个字符")

    try:
        content = await provider(question)
    except TimeoutError as error:
        raise AnalysisError("上游超时") from error
    except RuntimeError as error:
        raise AnalysisError("上游服务失败") from error

    if not content.strip():
        raise AnalysisError("上游返回空内容")

    try:
        data = json.loads(content)
    except json.JSONDecodeError as error:
        raise AnalysisError("上游返回非法 JSON") from error

    return validate_payload(data)
