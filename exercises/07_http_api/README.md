# 07 HTTP API

目标：使用 HTTPX 练习异步 POST、请求头、JSON、超时、有限重试、错误转换和依赖注入。

## 运行

```bash
uv run python exercises/07_http_api/practice.py
```

脚本使用 `httpx.MockTransport`，不会访问互联网，也不会消耗 DeepSeek Token。

## 重点

- 外部请求必须设置超时。
- API Key 从环境变量读取，不写死、不打印。
- 400/401/422 通常要先修正请求，不应盲目重试。
- 429/5xx 可以有限重试，但要限制次数。
- 把 `AsyncClient` 注入业务客户端，测试时即可替换传输层。
- HTTP 成功后还要验证 JSON 结构。

## 自己再练一下

1. 增加 401 模拟响应，确认不会重试。
2. 使用 `httpx.ReadTimeout` 模拟超时。
3. 记录每次请求的耗时和 request ID，但不记录请求密钥。

验收：第一次 429 后只重试一次并成功；整个过程不发真实网络请求。
