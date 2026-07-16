"""按顺序运行 Python 练习 01-09；第 10 组 pytest 使用单独命令执行。"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

EXERCISE_SCRIPTS = [
    "01_syntax/practice.py",
    "02_collections/practice.py",
    "03_functions/practice.py",
    "04_oop/practice.py",
    "05_exceptions_modules/practice.py",
    "06_asyncio/practice.py",
    "07_http_api/practice.py",
    "08_pydantic/practice.py",
    "09_fastapi/practice.py",
]


def main() -> None:
    for relative_path in EXERCISE_SCRIPTS:
        script = PROJECT_ROOT / "exercises" / relative_path
        print(f"\n{'=' * 72}\n运行 {relative_path}\n{'=' * 72}", flush=True)

        # 使用当前 uv 环境中的 Python 启动子进程；check=True 会在任一练习失败时停止。
        subprocess.run(
            [sys.executable, str(script)],
            cwd=PROJECT_ROOT,
            check=True,
        )

    print("\n01-09 所有可执行示例均运行成功。")
    print("继续运行：uv run pytest exercises/10_pytest -v")


if __name__ == "__main__":
    main()
