"""真实 DeepSeek 调用：输出 Pydantic EvidenceQuery 并记录调用元数据。

从项目根目录运行：
    uv run python labs/sprint_01/first_api_call.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from med_evidence_agent.deepseek_client import DeepSeekClient
from med_evidence_agent.errors import DeepSeekClientError
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.settings import Settings

RUNS_FILE = Path(__file__).with_name("runs.jsonl")
DEMO_TOPIC = "2 型糖尿病运动干预的公开指南与近年随机对照研究。"


def main() -> None:
    settings = Settings()
    recorder = RunRecorder(RUNS_FILE)

    try:
        result = DeepSeekClient(settings).analyze(DEMO_TOPIC)
    except DeepSeekClientError as error:
        record = recorder.record_error(error)
        print(json.dumps(record, ensure_ascii=False, indent=2), file=sys.stderr)
        raise SystemExit(1) from error

    record = recorder.record_success(result)
    print(
        json.dumps(
            {**record, "evidence_query": result.query.model_dump(mode="json")},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
