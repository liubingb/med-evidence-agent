"""第 1 个 Agent 学习实验：公开医学证据主题的首次 API 调用与用量记录。

从项目根目录运行：
    uv run python labs/sprint_01/first_api_call.py
"""

from __future__ import annotations

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"
RUNS_FILE = Path(__file__).with_name("runs.jsonl")


def load_env_file(path: Path) -> None:
    """读取简单的 KEY=VALUE 本地配置；不会覆盖已经存在的环境变量。"""
    if not path.exists():
        raise FileNotFoundError(f"找不到 {path}，请先从 .env.example 创建 .env。")

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", maxsplit=1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def append_run(record: dict[str, Any]) -> None:
    """一行一个 JSON，方便之后按调用统计 Token、耗时和失败情况。"""
    with RUNS_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")


def parse_json_if_possible(content: str) -> Any:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return content


def main() -> None:
    load_env_file(ENV_FILE)
    api_key = os.getenv("DEEPSEEK_API_KEY", "")
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash")

    if not api_key:
        raise ValueError("DEEPSEEK_API_KEY 为空，请在 .env 中配置后重试。")

    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": (
                    "将下面的公开医学资料检索主题解析为 JSON。只返回 JSON 对象，字段是 "
                    "research_topic（字符串）、question_type（guideline_search、paper_search 或 "
                    "trial_search）和 search_keywords（字符串数组）。"
                    "不要提供诊断、用药或治疗建议：\n"
                    "2 型糖尿病运动干预的公开指南与近年随机对照研究。"
                ),
            }
        ],
        "response_format": {"type": "json_object"},
    }

    started_at = datetime.now(UTC).isoformat()
    started = perf_counter()
    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
    except httpx.HTTPStatusError as error:
        record = {
            "started_at": started_at,
            "status": "http_error",
            "status_code": error.response.status_code,
            "request_id": error.response.headers.get("x-request-id"),
            "latency_ms": round((perf_counter() - started) * 1000),
        }
        append_run(record)
        print(json.dumps(record, ensure_ascii=False, indent=2), file=sys.stderr)
        raise SystemExit(1) from error
    except httpx.RequestError as error:
        record = {
            "started_at": started_at,
            "status": "network_error",
            "error_type": type(error).__name__,
            "latency_ms": round((perf_counter() - started) * 1000),
        }
        append_run(record)
        print(json.dumps(record, ensure_ascii=False, indent=2), file=sys.stderr)
        raise SystemExit(1) from error

    data = response.json()
    content = data["choices"][0]["message"]["content"]
    record = {
        "started_at": started_at,
        "status": "success",
        "model": data.get("model", model),
        # 该字段优先取 HTTP 请求标识；没有时保留本次 completion 的 id。
        "request_id": response.headers.get("x-request-id") or data.get("id"),
        "latency_ms": round((perf_counter() - started) * 1000),
        "usage": data.get("usage", {}),
    }
    append_run(record)

    print(
        json.dumps(
            {**record, "content": parse_json_if_possible(content)},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
