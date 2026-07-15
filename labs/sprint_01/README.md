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

通过后，对实验产物执行第 1 周主项目提炼评审；可复用能力重构到 `src/med_evidence_agent/`，实验脚本改为调用主项目模块。

## 第 1 周主项目提炼评审

当前结论：**进行中，尚未完成周验收，不能进入第 2 周。**

| 实验产物 | 评审结论 | 当前状态 |
| --- | --- | --- |
| 环境配置读取 | 迁入主项目 | `settings.py` 已有雏形，但实验脚本仍重复解析 `.env`，待统一 |
| DeepSeek HTTP 调用 | 迁入主项目 | 待提炼为可测试的 Client |
| 结构化输出模型 | 迁入主项目 | 待增加 Pydantic 模型和非法输出测试 |
| `runs.jsonl` 调用账本 | 迁入主项目接口、保留实验期本地文件 | 待提炼记录器；本地日志继续忽略提交 |
| 固定公开医学问题 | 保留为学习样例 | 仅用于演示，不写入主项目业务逻辑 |

第 1 周关闭清单：

- [ ] 实验验收项全部通过。
- [ ] 可复用代码进入 `src/med_evidence_agent/`。
- [ ] `first_api_call.py` 改为调用主项目模块，不保留重复核心逻辑。
- [ ] `tests/` 覆盖结构化输出、HTTP 错误、网络超时、空输出和非法 JSON。
- [ ] `docs/project-status.md` 标记第 1 周验收完成并写明第 2 周唯一下一步。
- [ ] 形成第 1 周收口 Git 提交。

以后每周都沿用这套规则：实验通过后必须做提炼评审；没有代码迁入时也要记录原因。

## 当前状态

- 已完成首次真实调用，并在本地留下 1 条 `success` 运行记录。
- 已实现 JSON 模式请求、request ID、延迟和 Token `usage` 记录。
- 尚未完成 Pydantic 输出校验、mock 自动化测试、每日 Token 预算保护和错误 Key 人工验收。
- 当前 Sprint 完整状态与下一步见 [`docs/project-status.md`](../../docs/project-status.md)。
