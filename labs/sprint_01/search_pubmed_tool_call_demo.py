"""离线演示一个 search_pubmed Tool Call 请求结构和参数校验。"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence

from pydantic import ValidationError

from med_evidence_agent.tool_calling import (
    build_search_pubmed_tool_payload,
    validate_search_pubmed_arguments,
)

DEFAULT_TOPIC = "2 型糖尿病运动干预的公开论文"
DEFAULT_QUERY = "type 2 diabetes exercise"
DEFAULT_MODEL = "deepseek-v4-flash"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="只构造并校验 search_pubmed Tool Call，不发送网络请求。"
    )
    parser.add_argument("--topic", default=DEFAULT_TOPIC)
    parser.add_argument("--query", default=DEFAULT_QUERY)
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    arguments_json = json.dumps(
        {"query": args.query, "limit": args.limit},
        ensure_ascii=False,
    )

    try:
        payload = build_search_pubmed_tool_payload(args.topic, model=args.model)
        validated_arguments = validate_search_pubmed_arguments(arguments_json)
    except (ValidationError, ValueError) as error:
        parser.error(str(error))

    print(
        json.dumps(
            {
                "request_payload": payload,
                "validated_arguments": validated_arguments.model_dump(),
                "network_request_sent": False,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
