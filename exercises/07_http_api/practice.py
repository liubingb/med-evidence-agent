"""07 HTTP API：使用 HTTPX、依赖注入和 MockTransport 编写可测试客户端。"""

from __future__ import annotations

import asyncio
import os
from typing import Any

import httpx


class PublicApiError(RuntimeError):
    """把 HTTPX 的底层异常转换成调用方能理解的客户端异常。"""


class PublicEvidenceClient:
    """一个很小的异步 API 客户端。

    AsyncClient 从外部传入，正式代码可使用真实网络，测试和本练习可注入
    MockTransport；这比在方法内部写死客户端更容易测试。
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        api_key: str = "",
        max_attempts: int = 2,
    ) -> None:
        self._client = client
        self._api_key = api_key
        self._max_attempts = max_attempts

    async def search(self, topic: str) -> dict[str, Any]:
        """POST 一个公开主题；只对 429 和 5xx 做有限重试。"""

        headers = {"Accept": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        for attempt in range(1, self._max_attempts + 1):
            try:
                response = await self._client.post(
                    "/search",
                    headers=headers,
                    json={"topic": topic},
                    timeout=2.0,
                )
            except httpx.TimeoutException as error:
                raise PublicApiError("上游请求超时") from error
            except httpx.RequestError as error:
                raise PublicApiError(f"网络错误：{type(error).__name__}") from error

            retryable = response.status_code == 429 or response.status_code >= 500
            if retryable and attempt < self._max_attempts:
                # 教学示例使用 sleep(0) 立即让出控制权；正式代码应使用带上限的退避。
                await asyncio.sleep(0)
                continue

            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as error:
                raise PublicApiError(f"HTTP 错误：{response.status_code}") from error

            data = response.json()
            if not isinstance(data, dict):
                raise PublicApiError("响应最外层必须是 JSON 对象")
            return data

        raise PublicApiError("请求未得到结果")


def build_mock_transport() -> httpx.MockTransport:
    """返回本地模拟传输层；不会发送任何真实网络请求。"""

    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1

        # 第一次模拟限流，客户端应进行一次有限重试。
        if attempts == 1:
            return httpx.Response(429, json={"error": "rate limited"}, request=request)

        return httpx.Response(
            200,
            json={
                "request_id": "demo-request-001",
                "items": [{"title": "Public exercise guideline", "source_type": "guideline"}],
            },
            request=request,
        )

    return httpx.MockTransport(handler)


async def main() -> None:
    # API Key 只从环境变量读取。本地 Mock 不要求密钥，也不会输出密钥。
    api_key = os.getenv("PUBLIC_EVIDENCE_API_KEY", "")
    transport = build_mock_transport()

    async with httpx.AsyncClient(
        base_url="https://public-evidence.example.test",
        transport=transport,
    ) as http_client:
        client = PublicEvidenceClient(http_client, api_key=api_key)
        result = await client.search("2 型糖尿病运动干预公开指南")
        print(result)


if __name__ == "__main__":
    asyncio.run(main())
