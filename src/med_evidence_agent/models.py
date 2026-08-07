"""公开医学证据查询与来源记录使用的 Pydantic 数据模型。"""

from enum import StrEnum
from typing import Any, Self

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

EVIDENCE_SOURCE_ID_PATTERN = r"^(PMID-\d+|NCT\d{8})$"


class QuestionType(StrEnum):
    """当前 Sprint 允许的三类公开资料检索。"""

    GUIDELINE_SEARCH = "guideline_search"
    PAPER_SEARCH = "paper_search"
    TRIAL_SEARCH = "trial_search"


class EvidenceSource(StrEnum):
    """统一证据记录允许的数据来源。"""

    PUBMED = "pubmed"
    CLINICAL_TRIALS = "clinical_trials"


class EvidenceRecord(BaseModel):
    """可追溯到公开数据源的一条统一证据记录。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source_id: str = Field(
        pattern=EVIDENCE_SOURCE_ID_PATTERN,
        description="带数据源前缀的稳定公开来源标识。",
    )
    source_url: AnyHttpUrl = Field(description="可供人工核验的公开来源页面。")
    source: EvidenceSource
    title: str = Field(min_length=1, max_length=2000)
    abstract: str | None = Field(default=None, max_length=100_000)
    published_date: str | None = Field(
        default=None,
        min_length=4,
        max_length=64,
        description="数据源提供的完整或部分发布日期。",
    )


class EvidenceSourceReference(BaseModel):
    """API 可发布且能直接人工核验的最小公开来源详情。"""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    source_id: str = Field(pattern=EVIDENCE_SOURCE_ID_PATTERN)
    source_url: AnyHttpUrl
    source: EvidenceSource
    title: str = Field(min_length=1, max_length=2000)
    published_date: str | None = Field(default=None, min_length=4, max_length=64)

    @model_validator(mode="after")
    def require_matching_source_id(self) -> Self:
        if self.source is EvidenceSource.PUBMED and not self.source_id.startswith("PMID-"):
            raise ValueError("PubMed 来源必须使用 PMID source_id")
        if self.source is EvidenceSource.CLINICAL_TRIALS and not self.source_id.startswith("NCT"):
            raise ValueError("ClinicalTrials.gov 来源必须使用 NCT source_id")
        return self


class EvidenceSearchResult(BaseModel):
    """公开数据源搜索返回的统一、带来源记录集合。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(min_length=3, max_length=300)
    total_available: int = Field(ge=0)
    records: list[EvidenceRecord] = Field(max_length=10)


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


class CompletionTokenDetails(BaseModel):
    """DeepSeek completion usage 的可选细分。"""

    model_config = ConfigDict(extra="allow")

    reasoning_tokens: int = Field(default=0, ge=0)


class TokenUsage(BaseModel):
    """DeepSeek usage 中本阶段关心的 Token 计数。"""

    model_config = ConfigDict(extra="allow")

    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    completion_tokens_details: CompletionTokenDetails | None = None

    @property
    def reasoning_tokens(self) -> int:
        """返回 thinking 推理 Token；旧响应未提供细分时为 0。"""
        if self.completion_tokens_details is None:
            return 0
        return self.completion_tokens_details.reasoning_tokens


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
