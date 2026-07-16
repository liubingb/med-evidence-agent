"""真实 DeepSeek 调用：输出 Pydantic EvidenceQuery 并记录调用元数据。

从项目根目录运行：
    uv run python labs/sprint_01/first_api_call.py
"""

from __future__ import annotations

import json
import sys

from med_evidence_agent.analyzer import DailyTokenBudget, EvidenceAnalyzer
from med_evidence_agent.deepseek_client import DeepSeekClient
from med_evidence_agent.errors import DeepSeekClientError
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.settings import Settings

DEMO_TOPIC = "2 型糖尿病运动干预的公开指南与近年随机对照研究。"


def main() -> None:
    settings = Settings()
    recorder = RunRecorder(settings.deepseek_run_log_path)
    analyzer = EvidenceAnalyzer(
        client=DeepSeekClient(settings),
        recorder=recorder,
        budget=DailyTokenBudget(recorder, settings.deepseek_daily_token_budget),
    )

    try:
        result = analyzer.analyze(DEMO_TOPIC)
    except DeepSeekClientError as error:
        print(json.dumps(error.to_record(), ensure_ascii=False, indent=2), file=sys.stderr)
        raise SystemExit(1) from error

    print(
        json.dumps(
            {
                "status": "success",
                "request_id": result.request_id,
                "model": result.model,
                "latency_ms": result.latency_ms,
                "usage": result.usage.model_dump(),
                "evidence_query": result.query.model_dump(mode="json"),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
