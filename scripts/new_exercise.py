import argparse
from pathlib import Path

README_TEMPLATE = """# {title}

## 学习目标

- TODO

## 输入与输出

- 输入：TODO
- 输出：TODO

## 验收标准

- [ ] 正常路径
- [ ] 异常路径
- [ ] 可独立运行
"""

PRACTICE_TEMPLATE = '''def main() -> None:
    """Implement the exercise here."""
    print("TODO")


if __name__ == "__main__":
    main()
'''


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a Python exercise directory")
    parser.add_argument("name", help="Directory name, for example: 11_decorator")
    parser.add_argument("title", help="Exercise title")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    target = root / "exercises" / args.name
    target.mkdir(parents=True, exist_ok=False)
    (target / "README.md").write_text(README_TEMPLATE.format(title=args.title), encoding="utf-8")
    (target / "practice.py").write_text(PRACTICE_TEMPLATE, encoding="utf-8")
    print(f"created {target}")


if __name__ == "__main__":
    main()
