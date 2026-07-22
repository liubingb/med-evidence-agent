"""第 2 周单工具 Tool Call 请求结构与本地参数校验。"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

SEARCH_PUBMED_TOOL_NAME = "search_pubmed"


class SearchPubMedArgs(BaseModel):
    """应用执行 ``search_pubmed`` 前必须通过的本地参数合同。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(
        strict=True,
        min_length=3,
        max_length=300,
        description="Public medical literature query without personal health information.",
    )
    limit: int = Field(
        strict=True,
        ge=1,
        le=10,
        description="Maximum number of public PubMed records to request.",
    )


def search_pubmed_parameters_schema() -> dict[str, Any]:
    """返回 DeepSeek strict mode 当前支持的工具参数 Schema。

    本地 ``SearchPubMedArgs`` 保留字符串长度约束；传输 Schema 不包含 strict mode
    当前不支持的 ``minLength`` 和 ``maxLength``。
    """
    return {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": (
                    "Public medical literature query without personal health information."
                ),
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of public PubMed records to request.",
                "minimum": 1,
                "maximum": 10,
            },
        },
        "required": ["query", "limit"],
        "additionalProperties": False,
    }


def search_pubmed_tool_definition() -> dict[str, Any]:
    """返回一个不执行工具、只供请求声明使用的 strict 工具定义。"""
    return {
        "type": "function",
        "function": {
            "name": SEARCH_PUBMED_TOOL_NAME,
            "description": (
                "Search public PubMed records for a research topic; "
                "do not provide diagnosis or treatment advice."
            ),
            "strict": True,
            "parameters": search_pubmed_parameters_schema(),
        },
    }


def build_search_pubmed_tool_payload(
    topic: str,
    *,
    model: str,
    max_tokens: int = 256,
) -> dict[str, Any]:
    """构造强制选择 ``search_pubmed`` 的离线 Chat Completion 请求体。"""
    normalized_topic = topic.strip()
    normalized_model = model.strip()
    if not normalized_topic:
        raise ValueError("topic 不能为空")
    if not normalized_model:
        raise ValueError("model 不能为空")
    if max_tokens < 1:
        raise ValueError("max_tokens 必须大于 0")

    return {
        "model": normalized_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你只负责为公开医学资料检索生成工具参数，不提供诊断、用药、剂量或治疗建议。"
                ),
            },
            {
                "role": "user",
                "content": f"公开医学检索主题：{normalized_topic}",
            },
        ],
        "tools": [search_pubmed_tool_definition()],
        "tool_choice": {
            "type": "function",
            "function": {"name": SEARCH_PUBMED_TOOL_NAME},
        },
        "max_tokens": max_tokens,
    }


def validate_search_pubmed_arguments(arguments: str) -> SearchPubMedArgs:
    """把模型返回的 JSON 参数字符串转换为可信的本地参数模型。"""
    return SearchPubMedArgs.model_validate_json(arguments)
