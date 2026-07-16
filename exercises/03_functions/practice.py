"""03 函数：参数、返回值、类型标注、闭包和高阶函数。"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TypedDict


class Source(TypedDict):
    title: str
    source_type: str
    year: int
    public: bool


# 函数也是对象，可以保存在变量中、作为参数传入或作为返回值返回。
SourceValidator = Callable[[Source], bool]
SortKey = Callable[[Source], object]


def is_public(source: Source) -> bool:
    """普通函数：只允许明确标记为公开的来源。"""

    return source["public"]


def has_allowed_type(source: Source) -> bool:
    """成员判断适合表达少量固定允许值。"""

    return source["source_type"] in {"guideline", "paper", "trial"}


def make_min_year_validator(min_year: int) -> SourceValidator:
    """返回一个函数；内部函数会记住外部的 min_year，这叫闭包。"""

    def validate(source: Source) -> bool:
        return source["year"] >= min_year

    return validate


def filter_sources(
    sources: Iterable[Source],
    *validators: SourceValidator,
    sort_key: SortKey | None = None,
) -> list[Source]:
    """依次应用任意数量的校验函数。

    ``*validators`` 收集额外位置参数；``sort_key`` 是只能按名字传入的参数。
    ``all()`` 保证一条来源通过所有规则后才保留。
    """

    selected = [source for source in sources if all(check(source) for check in validators)]
    return sorted(selected, key=sort_key) if sort_key else selected


def format_source(source: Source, *, separator: str = " | ") -> str:
    """关键字参数让调用处更清晰，默认值让常见调用更简短。"""

    return separator.join((str(source["year"]), source["source_type"], source["title"]))


def build_keywords(*keywords: str, lowercase: bool = True) -> list[str]:
    """演示可变参数、去空白、条件表达式和保持顺序去重。"""

    normalized = [word.strip().lower() if lowercase else word.strip() for word in keywords]
    # dict 保持插入顺序，用它的键可以在去重时保留原始顺序。
    return list(dict.fromkeys(word for word in normalized if word))


def main() -> None:
    sources: list[Source] = [
        {"title": "WHO guideline", "source_type": "guideline", "year": 2020, "public": True},
        {"title": "Recent trial", "source_type": "trial", "year": 2025, "public": True},
        {"title": "Internal memo", "source_type": "memo", "year": 2026, "public": False},
        {"title": "Old public paper", "source_type": "paper", "year": 2016, "public": True},
    ]

    recent_public_sources = filter_sources(
        sources,
        is_public,
        has_allowed_type,
        make_min_year_validator(2020),
        # lambda 适合只有一行、含义简单且只使用一次的函数。
        sort_key=lambda source: (-source["year"], source["title"]),
    )

    print("筛选结果：")
    for source in recent_public_sources:
        print("-", format_source(source))

    print("关键词：", build_keywords(" Diabetes ", "exercise", "DIABETES", ""))


if __name__ == "__main__":
    main()
