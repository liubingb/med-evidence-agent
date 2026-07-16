"""08 Pydantic v2：验证模型输出、嵌套来源、错误和序列化。"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, ValidationError, field_validator


class EvidenceSource(BaseModel):
    """嵌套模型：每个公开来源也有自己的数据合同。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1)
    url: HttpUrl
    source_type: Literal["guideline", "paper", "trial"]
    year: int = Field(ge=1900, le=2100)


class ResearchIntent(BaseModel):
    """当前 DeepSeek JSON Output 应满足的业务 schema。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    research_topic: str = Field(min_length=4, max_length=500)
    question_type: Literal["guideline_search", "paper_search", "trial_search"]
    search_keywords: list[str] = Field(min_length=1, max_length=10)
    sources: list[EvidenceSource] = Field(default_factory=list, max_length=20)

    @field_validator("search_keywords")
    @classmethod
    def normalize_keywords(cls, keywords: list[str]) -> list[str]:
        """拒绝空关键词，并在保持顺序的情况下去重。"""

        cleaned = [keyword.strip().lower() for keyword in keywords]
        if any(not keyword for keyword in cleaned):
            raise ValueError("search_keywords 不能包含空字符串")
        return list(dict.fromkeys(cleaned))


def demonstrate_valid_json() -> None:
    raw_json = json.dumps(
        {
            "research_topic": "2 型糖尿病运动干预公开指南",
            "question_type": "guideline_search",
            "search_keywords": ["Diabetes", " exercise ", "diabetes"],
            "sources": [
                {
                    "title": "WHO physical activity guideline",
                    "url": "https://www.who.int/publications/example",
                    "source_type": "guideline",
                    "year": 2020,
                }
            ],
        },
        ensure_ascii=False,
    )

    # 模型输出是 JSON 字符串，直接使用 model_validate_json。
    intent = ResearchIntent.model_validate_json(raw_json, strict=True)
    print("校验成功，对象字段：", intent.research_topic)
    print("去重关键词：", intent.search_keywords)
    print("JSON 可序列化结果：")
    print(json.dumps(intent.model_dump(mode="json"), ensure_ascii=False, indent=2))


def demonstrate_invalid_json() -> None:
    invalid_json = """{
      "research_topic": "主题",
      "question_type": "unknown_search",
      "search_keywords": [],
      "unexpected": "不允许的字段"
    }"""

    try:
        ResearchIntent.model_validate_json(invalid_json, strict=True)
    except ValidationError as error:
        print("\n预期中的校验错误：")
        for item in error.errors(include_url=False):
            print(f"- field={item['loc']} type={item['type']} message={item['msg']}")


def main() -> None:
    demonstrate_valid_json()
    demonstrate_invalid_json()
    print("\n生成 JSON Schema 的顶层键：", sorted(ResearchIntent.model_json_schema()))


if __name__ == "__main__":
    main()
