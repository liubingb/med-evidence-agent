from collections import Counter


def count_by_source_type(sources: list[dict[str, str]]) -> dict[str, int]:
    return dict(Counter(source["source_type"] for source in sources))


if __name__ == "__main__":
    sample = [
        {"title": "exercise guideline", "source_type": "guideline"},
        {"title": "diabetes trial", "source_type": "paper"},
        {"title": "hypertension trial", "source_type": "paper"},
    ]
    print(count_by_source_type(sample))
