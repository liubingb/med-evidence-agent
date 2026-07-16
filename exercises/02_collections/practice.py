"""02 数据容器：使用 list、tuple、set、dict 完成公开来源统计。"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import TypedDict


class Source(TypedDict):
    """TypedDict 描述字典应有哪些键，运行时仍然是普通 dict。"""

    title: str
    source_type: str
    year: int
    tags: list[str]


# tuple 适合表示不会在运行时修改的固定选项。
ALLOWED_SOURCE_TYPES = ("guideline", "paper", "trial")


def count_by_source_type(sources: list[Source]) -> dict[str, int]:
    """Counter 专门用于计数，最后转成普通字典方便输出 JSON。"""

    return dict(Counter(source["source_type"] for source in sources))


def collect_unique_tags(sources: list[Source]) -> set[str]:
    """set 自动去重；双层推导式遍历每条来源中的每个标签。"""

    return {tag.lower() for source in sources for tag in source["tags"]}


def group_titles_by_type(sources: list[Source]) -> dict[str, list[str]]:
    """defaultdict 在键不存在时自动创建空列表。"""

    grouped: defaultdict[str, list[str]] = defaultdict(list)
    for source in sources:
        grouped[source["source_type"]].append(source["title"])
    return dict(grouped)


def select_recent_sources(sources: list[Source], *, min_year: int) -> list[Source]:
    """先过滤允许的来源类型和年份，再按年份倒序、标题正序排列。"""

    selected = [
        source
        for source in sources
        if source["source_type"] in ALLOWED_SOURCE_TYPES and source["year"] >= min_year
    ]
    return sorted(selected, key=lambda source: (-source["year"], source["title"]))


def build_source_lookup(sources: list[Source]) -> dict[str, Source]:
    """字典推导式把标题变成键，之后可以接近 O(1) 地按标题查找。"""

    return {source["title"]: source for source in sources}


def main() -> None:
    sample: list[Source] = [
        {
            "title": "WHO physical activity guideline",
            "source_type": "guideline",
            "year": 2020,
            "tags": ["Exercise", "Public Health"],
        },
        {
            "title": "Diabetes exercise randomized trial",
            "source_type": "trial",
            "year": 2024,
            "tags": ["Diabetes", "Exercise"],
        },
        {
            "title": "Hypertension diet review",
            "source_type": "paper",
            "year": 2023,
            "tags": ["Hypertension", "Diet"],
        },
        {
            "title": "Old asthma paper",
            "source_type": "paper",
            "year": 2018,
            "tags": ["Asthma"],
        },
    ]

    print("来源类型计数：", count_by_source_type(sample))
    print("去重标签：", sorted(collect_unique_tags(sample)))
    print("按类型分组：", group_titles_by_type(sample))
    print("2020 年后的来源：")
    for source in select_recent_sources(sample, min_year=2020):
        print(f"- {source['year']} | {source['source_type']} | {source['title']}")

    lookup = build_source_lookup(sample)
    print("按标题查询年份：", lookup["Hypertension diet review"]["year"])


if __name__ == "__main__":
    main()
