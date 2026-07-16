"""01 基础语法：把杂乱的公开医学检索主题整理成统一格式。

运行：
    uv run python exercises/01_syntax/practice.py

本文件刻意把多个最常用的 Python 语法放在一个小场景中：变量、字符串、
条件、循环、函数、列表推导式和 f-string。所有输入都是公开或模拟主题。
"""

from __future__ import annotations

MIN_TOPIC_LENGTH = 4
PRIVATE_DATA_WORDS = ("患者姓名", "身份证", "手机号", "公司内部")


def normalize_research_topic(text: str) -> str:
    """去掉首尾空白，并把中间任意数量的空白合并为一个空格。

    ``split()`` 不传参数时会按任意空白切分，``join()`` 再用单个空格连接。
    这种写法同时处理普通空格、Tab 和换行。
    """

    return " ".join(text.strip().split())


def is_safe_public_topic(topic: str) -> bool:
    """判断主题是否适合进入公开医学证据练习。

    这里只做教学用的最小规则，不是正式隐私检测系统。
    ``all()`` 表示所有敏感词都没有出现时才返回 True。
    """

    return all(word not in topic for word in PRIVATE_DATA_WORDS)


def classify_topic(topic: str) -> str:
    """根据关键词做最简单的主题分类，演示 if/elif/else。"""

    lowered = topic.lower()
    if "指南" in topic or "guideline" in lowered:
        return "guideline_search"
    if "试验" in topic or "trial" in lowered:
        return "trial_search"
    return "paper_search"


def build_search_query(topic: str, *, language: str = "zh") -> str:
    """用 f-string 生成便于日志查看的检索表达式。

    ``*`` 后面的参数必须写出名字，例如 ``language="en"``，可以减少调用时
    因位置参数顺序产生的误解。
    """

    normalized = normalize_research_topic(topic)
    return f"language:{language} topic:({normalized})"


def prepare_topics(raw_topics: list[str]) -> list[dict[str, str]]:
    """批量清理主题，过滤空值与不安全输入，并返回结构化结果。"""

    prepared: list[dict[str, str]] = []

    for raw_topic in raw_topics:
        topic = normalize_research_topic(raw_topic)

        # continue 会跳过当前循环，继续处理下一条数据。
        if len(topic) < MIN_TOPIC_LENGTH:
            continue
        if not is_safe_public_topic(topic):
            continue

        prepared.append(
            {
                "topic": topic,
                "question_type": classify_topic(topic),
                "query": build_search_query(topic),
            }
        )

    return prepared


def main() -> None:
    """准备固定样例并输出结果；这里只在直接运行脚本时执行。"""

    raw_topics = [
        "  2 型糖尿病   运动干预 公开指南  ",
        "高血压 饮食干预 随机试验",
        "  ",
        "患者姓名 张三 的用药记录",  # 会被安全规则过滤。
        "哮喘吸入装置依从性研究",
    ]

    results = prepare_topics(raw_topics)
    print(f"原始主题数：{len(raw_topics)}")
    print(f"可用于练习的公开主题数：{len(results)}")

    for index, item in enumerate(results, start=1):
        print(f"\n[{index}] {item['topic']}")
        print(f"    类型：{item['question_type']}")
        print(f"    查询：{item['query']}")


if __name__ == "__main__":
    main()
