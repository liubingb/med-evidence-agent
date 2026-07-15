# Sprint 01 - DeepSeek 首次 API 调用

这个练习完成一次真实的 DeepSeek 调用：让模型把一个公开医学资料检索主题解析为固定 JSON，并记录本次调用的模型、请求标识、耗时和 `usage`。

## 运行

在项目根目录执行：

```bash
uv run python labs/sprint_01/first_api_call.py
```

密钥只放在项目根目录的 `.env`，该文件已被 Git 忽略：

```dotenv
DEEPSEEK_API_KEY=你的密钥
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
```

## 你会看到什么

终端会显示模型返回的 JSON，以及：

```json
{
  "request_id": "...",
  "latency_ms": 1234,
  "usage": {
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "total_tokens": 0
  }
}
```

每次运行还会追加一行到 `runs.jsonl`。这是本地调用账本：之后可以统计 Token、耗时与错误次数；它也已被 Git 忽略。

## 验收

- 能成功得到 `research_topic`、`question_type` 和 `search_keywords` 三个字段。
- 输出中有 `usage` 与 `latency_ms`。
- `runs.jsonl` 新增一条 `status: success` 的记录。
- 故意把 `.env` 中的 Key 临时改错一次，确认会记录 `http_error`，且不会泄漏密钥。
- 输入真实患者信息、症状、用药或公司资料时，不运行请求；改用公开、授权或模拟资料。

通过后，再将 HTTP 调用、配置和运行记录的逻辑抽到 `projects/med_evidence_agent`。

## 当前状态

- 已完成首次真实调用，并在本地留下 1 条 `success` 运行记录。
- 已实现 JSON 模式请求、request ID、延迟和 Token `usage` 记录。
- 尚未完成 Pydantic 输出校验、mock 自动化测试、每日 Token 预算保护和错误 Key 人工验收。
- 当前 Sprint 完整状态与下一步见 [`docs/project-status.md`](../../docs/project-status.md)。
