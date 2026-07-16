"""离线 Demo：查看 JSON Schema，并演示正确/错误输出的 Pydantic 校验。"""

import json
from pathlib import Path

from pydantic import ValidationError

from med_evidence_agent.models import EvidenceQuery, evidence_query_schema

SCHEMA_FILE = Path(__file__).with_name("evidence_query.schema.json")


def main() -> None:
    schema = evidence_query_schema()
    SCHEMA_FILE.write_text(
        json.dumps(schema, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    valid_output = {
        "research_topic": "2 型糖尿病运动干预的公开证据",
        "question_type": "paper_search",
        "search_keywords": ["type 2 diabetes", "exercise", "randomized trial"],
    }
    query = EvidenceQuery.model_validate(valid_output)
    print("✅ 正确输出已通过校验：")
    print(query.model_dump_json(indent=2))
    print(f"\n✅ JSON Schema 已写入：{SCHEMA_FILE}")

    invalid_output = {
        "research_topic": " ",
        "question_type": "diagnosis",
        "search_keywords": [],
        "unexpected": "不允许的额外字段",
    }
    print("\n❌ 下面是故意构造的错误输出：")
    try:
        EvidenceQuery.model_validate(invalid_output)
    except ValidationError as error:
        for item in error.errors(include_url=False):
            field = ".".join(str(part) for part in item["loc"])
            print(f"- {field}: {item['msg']} [{item['type']}]")


if __name__ == "__main__":
    main()
