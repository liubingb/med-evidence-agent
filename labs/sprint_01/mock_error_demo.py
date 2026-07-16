"""离线 Demo：不用真实 Key/Token，观察 HTTP 错误码、超时和非法输出。"""

import json
from collections.abc import Callable

import httpx

from med_evidence_agent.deepseek_client import DeepSeekClient
from med_evidence_agent.errors import DeepSeekClientError
from med_evidence_agent.settings import Settings

Handler = Callable[[httpx.Request], httpx.Response]


def rate_limit_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        429,
        headers={"x-request-id": "req-demo-429"},
        json={"error": {"code": "rate_limit_exceeded", "message": "请求过于频繁"}},
        request=request,
    )


def timeout_handler(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("模拟读取超时", request=request)


def invalid_output_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        headers={"x-request-id": "req-demo-invalid"},
        json={
            "id": "chat-demo",
            "model": "deepseek-v4-flash",
            "choices": [{"message": {"content": "这不是 JSON"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 3, "total_tokens": 13},
        },
        request=request,
    )


def run_scenario(name: str, handler: Handler) -> None:
    settings = Settings(
        _env_file=None,
        deepseek_api_key="demo-key-not-real",
        deepseek_timeout_seconds=1,
    )
    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as http_client:
        try:
            DeepSeekClient(settings, http_client=http_client).analyze("公开医学资料示例")
        except DeepSeekClientError as error:
            print(f"\n{name}")
            print(json.dumps(error.to_record(), ensure_ascii=False, indent=2))


def main() -> None:
    run_scenario("场景 1：HTTP 429 + DeepSeek 错误码", rate_limit_handler)
    run_scenario("场景 2：读取超时", timeout_handler)
    run_scenario("场景 3：模型输出不是 JSON", invalid_output_handler)


if __name__ == "__main__":
    main()
