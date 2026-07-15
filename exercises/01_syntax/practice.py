def normalize_research_topic(text: str) -> str:
    """清理公开医学检索主题的首尾空白，并把连续空白合并为一个空格。"""
    return " ".join(text.strip().split())


if __name__ == "__main__":
    raw = "  2 型糖尿病   运动干预 公开指南  "
    print(normalize_research_topic(raw))
