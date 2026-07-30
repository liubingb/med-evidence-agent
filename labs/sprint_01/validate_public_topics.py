"""通过本地 FastAPI /structure 验证 5 个固定的公开医学主题。

先在另一个终端启动：
    uv run uvicorn med_evidence_agent.api:app

再从项目根目录运行：
    uv run python labs/sprint_01/validate_public_topics.py
"""

import json

import httpx

from med_evidence_agent.models import EvidenceQueryResult

ANALYZE_URL = "http://127.0.0.1:8000/structure"
PUBLIC_TOPICS = (
    "2 型糖尿病运动干预的公开临床指南",
    "成人高血压限盐干预的公开系统综述与随机对照研究",
    "老年人流感疫苗有效性的公开随机对照研究",
    "阿尔茨海默病预防干预的公开临床试验登记",
    "哮喘吸入装置依从性的公开研究",
)


def main() -> None:
    summaries: list[dict[str, object]] = []
    with httpx.Client(timeout=90) as client:
        for number, topic in enumerate(PUBLIC_TOPICS, start=1):
            response = client.post(ANALYZE_URL, json={"topic": topic})
            response.raise_for_status()
            result = EvidenceQueryResult.model_validate(response.json())
            summaries.append(
                {
                    "number": number,
                    "topic": topic,
                    "question_type": result.query.question_type,
                    "keyword_count": len(result.query.search_keywords),
                    "request_id": result.request_id,
                    "total_tokens": result.usage.total_tokens,
                }
            )

    print(json.dumps(summaries, ensure_ascii=False, indent=2, default=str))
    print(f"\n验收通过：{len(summaries)}/{len(PUBLIC_TOPICS)} 个公开医学主题解析成功")


if __name__ == "__main__":
    main()
