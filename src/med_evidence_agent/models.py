"""公开医学证据查询使用的 Pydantic 数据模型。"""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class QuestionType(StrEnum):
    """当前 Sprint 允许的三类公开资料检索。"""

    GUIDELINE_SEARCH = "guideline_search"
    PAPER_SEARCH = "paper_search"
    TRIAL_SEARCH = "trial_search"


class EvidenceQuery(BaseModel):
    """DeepSeek 必须返回的结构化证据查询。

    extra="forbid" 表示模型擅自增加字段也会校验失败，防止输出悄悄漂移。
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    research_topic: str = Field(
        min_length=3,
        max_length=200,
        description="需要检索的公开医学证据主题，不包含患者隐私或个体化诊疗建议。",
    )
    question_type: QuestionType = Field(description="要检索的公开资料类型。")
    search_keywords: list[str] = Field(
        min_length=1,
        max_length=8,
        description="用于公开资料检索的关键词，按重要性排列。",
    )

    @field_validator("search_keywords")
    @classmethod
    def normalize_keywords(cls, values: list[str]) -> list[str]:
        """清理空白并去重，同时保留关键词原有顺序。"""
        normalized: list[str] = []
        seen: set[str] = set()
        for value in values:
            keyword = value.strip()
            if not keyword or keyword in seen:
                continue
            seen.add(keyword)
            normalized.append(keyword)

        if not normalized:
            raise ValueError("search_keywords 至少需要一个非空关键词")
        return normalized


class TokenUsage(BaseModel):
    """DeepSeek usage 中本阶段关心的 Token 计数。"""

    model_config = ConfigDict(extra="allow")

    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)


class EvidenceQueryResult(BaseModel):
    """一次成功调用的业务结果与可观测元数据。"""

    query: EvidenceQuery
    request_id: str | None = None
    model: str
    latency_ms: int = Field(ge=0)
    usage: TokenUsage = Field(default_factory=TokenUsage)


def evidence_query_schema() -> dict[str, Any]:
    """返回可写入文件、Prompt 或测试快照的 JSON Schema。"""
    return EvidenceQuery.model_json_schema()
