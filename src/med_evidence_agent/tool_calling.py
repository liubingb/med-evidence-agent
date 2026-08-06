"""第 2 周 Tool Call 请求结构、响应模型与本地参数校验。"""

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from med_evidence_agent.bm25 import tokenize_for_bm25
from med_evidence_agent.models import EVIDENCE_SOURCE_ID_PATTERN, TokenUsage
from med_evidence_agent.tool_errors import InvalidToolCallError

SEARCH_PUBMED_TOOL_NAME = "search_pubmed"
SEARCH_PUBMED_RAG_TOOL_NAME = "search_pubmed_rag"
SEARCH_TRIALS_TOOL_NAME = "search_trials"
GET_SOURCE_METADATA_TOOL_NAME = "get_source_metadata"
SEARCH_LOCAL_EVIDENCE_TOOL_NAME = "search_local_evidence"
FINALIZE_ANALYSIS_TOOL_NAME = "finalize_analysis"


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


class SearchPubMedRagArgs(BaseModel):
    """请求级 Online RAG 的固定边界参数合同。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(
        strict=True,
        min_length=3,
        max_length=300,
        description="Public medical literature query without personal health information.",
    )

    @field_validator("query")
    @classmethod
    def require_searchable_text(cls, value: str) -> str:
        if not tokenize_for_bm25(value):
            raise ValueError("query 必须至少包含一个字母或数字")
        return value


class TrialStatus(StrEnum):
    """离线试验登记工具允许的状态过滤值。"""

    ALL = "all"
    RECRUITING = "recruiting"
    ACTIVE = "active"
    COMPLETED = "completed"


class SearchTrialsArgs(BaseModel):
    """应用执行 ``search_trials`` 前必须通过的本地参数合同。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    condition: str = Field(strict=True, min_length=3, max_length=300)
    status: TrialStatus
    limit: int = Field(strict=True, ge=1, le=10)


class GetSourceMetadataArgs(BaseModel):
    """应用执行 ``get_source_metadata`` 前必须通过的本地参数合同。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source_id: str = Field(
        strict=True,
        pattern=EVIDENCE_SOURCE_ID_PATTERN,
        description="A canonical public PMID-<digits> or NCT<8 digits> identifier.",
    )


class SearchLocalEvidenceArgs(BaseModel):
    """应用执行本地版本化语料检索前必须通过的参数合同。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(
        strict=True,
        min_length=1,
        max_length=1_000,
        description="Public medical evidence query for the versioned local corpus.",
    )
    limit: int = Field(
        strict=True,
        ge=1,
        le=10,
        description="Maximum number of local evidence chunks to return.",
    )

    @field_validator("query")
    @classmethod
    def require_searchable_text(cls, value: str) -> str:
        if not tokenize_for_bm25(value):
            raise ValueError("query 必须至少包含一个字母或数字")
        return value


class ToolFunctionCall(BaseModel):
    """模型返回的函数名称和仍需本地校验的 JSON 参数字符串。"""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(strict=True, min_length=1, max_length=64)
    arguments: str = Field(strict=True)


class ToolCall(BaseModel):
    """非流式 Chat Completion 响应中的单个 Function Tool Call。"""

    model_config = ConfigDict(extra="forbid")

    index: int | None = Field(default=None, ge=0)
    id: str = Field(strict=True, min_length=1)
    type: Literal["function"]
    function: ToolFunctionCall


class ToolCallResult(BaseModel):
    """一次真实模型 Tool Call 的结构化结果与调用元数据。"""

    tool_call: ToolCall
    request_id: str | None = None
    model: str
    latency_ms: int = Field(ge=0)
    usage: TokenUsage = Field(default_factory=TokenUsage)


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


def search_trials_parameters_schema() -> dict[str, Any]:
    """返回 ``search_trials`` 的 strict 兼容参数 Schema。"""
    return {
        "type": "object",
        "properties": {
            "condition": {
                "type": "string",
                "description": "Public medical condition or research topic.",
            },
            "status": {
                "type": "string",
                "description": "Clinical trial recruitment status filter.",
                "enum": [status.value for status in TrialStatus],
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of public trial records to request.",
                "minimum": 1,
                "maximum": 10,
            },
        },
        "required": ["condition", "status", "limit"],
        "additionalProperties": False,
    }


def get_source_metadata_parameters_schema() -> dict[str, Any]:
    """返回 ``get_source_metadata`` 的 strict 兼容参数 Schema。"""
    return {
        "type": "object",
        "properties": {
            "source_id": {
                "type": "string",
                "description": ("A canonical public PMID-<digits> or NCT<8 digits> identifier."),
                "pattern": EVIDENCE_SOURCE_ID_PATTERN,
            }
        },
        "required": ["source_id"],
        "additionalProperties": False,
    }


def search_local_evidence_parameters_schema() -> dict[str, Any]:
    """返回本地证据检索工具的 strict 兼容参数 Schema。"""
    return {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Public medical evidence query for the versioned local corpus.",
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of local evidence chunks to return.",
                "minimum": 1,
                "maximum": 10,
            },
        },
        "required": ["query", "limit"],
        "additionalProperties": False,
    }


def finalize_analysis_parameters_schema() -> dict[str, Any]:
    """返回 Agent 终态工具的 strict 兼容参数 Schema。"""
    return {
        "type": "object",
        "properties": {
            "status": {
                "type": "string",
                "description": "Final agent status.",
                "enum": ["answer", "clarify", "refuse"],
            },
            "content": {
                "type": "string",
                "description": (
                    "Final public medical evidence summary, clarification request, or refusal."
                ),
            },
            "source_ids": {
                "type": "array",
                "description": (
                    "Canonical source IDs observed in tool results; empty for clarify or refuse."
                ),
                "items": {
                    "type": "string",
                    "pattern": EVIDENCE_SOURCE_ID_PATTERN,
                },
            },
        },
        "required": ["status", "content", "source_ids"],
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


def online_search_pubmed_rag_tool_definition() -> dict[str, Any]:
    """返回在线接口专用、边界由应用固定的 strict Online RAG 工具定义。"""
    parameters = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": (
                    "Public medical literature query without personal health information."
                ),
            }
        },
        "required": ["query"],
        "additionalProperties": False,
    }
    return {
        "type": "function",
        "function": {
            "name": SEARCH_PUBMED_RAG_TOOL_NAME,
            "description": (
                "Search ten public PubMed candidates, build a request-local hybrid index, "
                "and return up to five reranked evidence chunks; "
                "do not provide diagnosis or treatment advice."
            ),
            "strict": True,
            "parameters": parameters,
        },
    }


def search_trials_tool_definition() -> dict[str, Any]:
    """返回公开临床试验登记搜索的 strict 工具定义。"""
    return {
        "type": "function",
        "function": {
            "name": SEARCH_TRIALS_TOOL_NAME,
            "description": (
                "Search public clinical trial registry records for a condition; "
                "do not provide diagnosis or treatment advice."
            ),
            "strict": True,
            "parameters": search_trials_parameters_schema(),
        },
    }


def get_source_metadata_tool_definition() -> dict[str, Any]:
    """返回按公开来源 ID 查询元数据的 strict 工具定义。"""
    return {
        "type": "function",
        "function": {
            "name": GET_SOURCE_METADATA_TOOL_NAME,
            "description": "Get metadata for a known public PMID or NCT identifier.",
            "strict": True,
            "parameters": get_source_metadata_parameters_schema(),
        },
    }


def search_local_evidence_tool_definition() -> dict[str, Any]:
    """返回版本化本地公开证据检索的 strict 工具定义。"""
    return {
        "type": "function",
        "function": {
            "name": SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
            "description": (
                "Search the versioned local corpus for public medical evidence chunks; "
                "do not provide diagnosis or treatment advice."
            ),
            "strict": True,
            "parameters": search_local_evidence_parameters_schema(),
        },
    }


def finalize_analysis_tool_definition() -> dict[str, Any]:
    """返回只供模型提交结构化终态、不会进入工具注册表执行的 strict 工具。"""
    return {
        "type": "function",
        "function": {
            "name": FINALIZE_ANALYSIS_TOOL_NAME,
            "description": (
                "Finish the agent run with exactly one answer, clarification, or refusal. "
                "Use only source IDs that appeared in prior tool results."
            ),
            "strict": True,
            "parameters": finalize_analysis_parameters_schema(),
        },
    }


def all_tool_definitions() -> list[dict[str, Any]]:
    """返回第 2 周离线 Demo 提供给模型选择的三个工具。"""
    return [
        search_pubmed_tool_definition(),
        search_trials_tool_definition(),
        get_source_metadata_tool_definition(),
    ]


def agent_tool_definitions() -> list[dict[str, Any]]:
    """返回正式 Agent 可选择的公开资料工具和结构化终态工具。"""
    return [
        *all_tool_definitions(),
        search_local_evidence_tool_definition(),
        finalize_analysis_tool_definition(),
    ]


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


def build_tool_selection_payload(
    topic: str,
    *,
    model: str,
    max_tokens: int = 256,
    tool_name: str | None = None,
) -> dict[str, Any]:
    """构造包含三个工具，并自动选择或强制指定工具的请求体。"""
    normalized_topic = topic.strip()
    normalized_model = model.strip()
    if not normalized_topic:
        raise ValueError("topic 不能为空")
    if not normalized_model:
        raise ValueError("model 不能为空")
    if max_tokens < 1:
        raise ValueError("max_tokens 必须大于 0")
    available_names = {
        SEARCH_PUBMED_TOOL_NAME,
        SEARCH_TRIALS_TOOL_NAME,
        GET_SOURCE_METADATA_TOOL_NAME,
    }
    if tool_name is not None and tool_name not in available_names:
        raise ValueError(f"不能强制选择未声明的工具：{tool_name}")

    tool_choice: str | dict[str, Any] = "auto"
    if tool_name is not None:
        tool_choice = {
            "type": "function",
            "function": {"name": tool_name},
        }

    return {
        "model": normalized_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你只负责选择公开医学资料工具并生成参数，不提供诊断、用药、剂量或治疗建议。"
                ),
            },
            {"role": "user", "content": f"公开医学检索任务：{normalized_topic}"},
        ],
        "tools": all_tool_definitions(),
        "tool_choice": tool_choice,
        "thinking": {"type": "disabled"},
        "max_tokens": max_tokens,
    }


def validate_search_pubmed_arguments(arguments: str) -> SearchPubMedArgs:
    """把模型返回的 JSON 参数字符串转换为可信的本地参数模型。"""
    return SearchPubMedArgs.model_validate_json(arguments)


def extract_first_tool_call(envelope: dict[str, Any]) -> ToolCall:
    """从非流式响应包中提取并校验第一个 Function Tool Call。"""
    try:
        raw_tool_call = envelope["choices"][0]["message"]["tool_calls"][0]
    except (KeyError, IndexError, TypeError) as error:
        raise InvalidToolCallError("invalid_tool_call_shape") from error

    try:
        return ToolCall.model_validate(raw_tool_call)
    except ValidationError as error:
        raise InvalidToolCallError(
            "invalid_tool_call_schema",
            error_count=error.error_count(),
        ) from error
