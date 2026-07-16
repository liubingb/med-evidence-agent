"""05 异常、模块与 JSON：导入 evidence_io 并演示成功和失败路径。"""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from evidence_io import EvidenceDataError, load_evidence_file, save_evidence_file


def demonstrate_success() -> None:
    """使用临时目录演示写文件和读文件，不污染仓库。"""

    records = [
        {"title": "WHO public guideline", "source_type": "guideline", "year": 2020},
        {"title": "Simulated trial", "source_type": "trial", "year": 2025},
    ]

    # with 是上下文管理器；退出代码块时临时目录会自动清理。
    with TemporaryDirectory() as temporary_directory:
        path = Path(temporary_directory) / "evidence.json"
        save_evidence_file(path, records)
        loaded = load_evidence_file(path)
        print("成功读取：")
        print(json.dumps(loaded, ensure_ascii=False, indent=2))


def demonstrate_failure() -> None:
    """只捕获能够理解并处理的业务异常，不使用空 except。"""

    with TemporaryDirectory() as temporary_directory:
        path = Path(temporary_directory) / "broken.json"
        path.write_text('[{"title": "missing year", "source_type": "paper"}]', encoding="utf-8")

        try:
            load_evidence_file(path)
        except EvidenceDataError as error:
            print(f"预期中的数据错误：{error}")


def main() -> None:
    demonstrate_success()
    demonstrate_failure()


if __name__ == "__main__":
    main()
