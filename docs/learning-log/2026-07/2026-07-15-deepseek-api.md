> 返回 [2026 年 7 月学习记录索引](README.md)。

# 2026-07-15｜DeepSeek 首次 API 调用、JSON Output、usage 与错误码

状态：已完成文档阅读、首次真实 API 调用、每日预算保护和错误 Key 安全验收；第一周完整工程验收仍在进行中。

### 阅读内容

- [Your First API Call](https://api-docs.deepseek.com/)：API 地址、鉴权、模型、`messages` 和非流式调用。
- [JSON Output](https://api-docs.deepseek.com/guides/json_mode)：让模型返回合法 JSON 字符串。
- [Token & Token Usage](https://api-docs.deepseek.com/quick_start/token_usage/)：Token 计量和返回结果中的 `usage`。
- [Error Codes](https://api-docs.deepseek.com/quick_start/error_codes)：常见 HTTP 状态码、原因和处理方式。

### 完成练习

- 在 `.env` 中配置 `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL` 和 `DEEPSEEK_MODEL`；`.env` 已被 Git 忽略。
- 使用 `POST https://api.deepseek.com/chat/completions` 调用 `deepseek-v4-flash`。
- 用固定的公开医学研究主题作为输入，要求模型输出 `research_topic`、`question_type` 和 `search_keywords`。
- 请求中设置 `response_format={"type": "json_object"}`，成功收到并解析 JSON。
- 记录调用时间、状态、模型、request ID、耗时和 Token `usage`。
- 每次运行向 `labs/sprint_01/runs.jsonl` 追加一条记录；该文件不记录 API Key 和回答正文，也不提交 Git。
- 增加 `DEEPSEEK_DAILY_TOKEN_BUDGET`：每次真实请求前统计 UTC 当天成功记录的 `usage.total_tokens`，达到上限时拒绝请求。
- 使用故意伪造的 Key 得到一次真实 HTTP 401；账本不含伪造 Key，也不保存上游错误消息。

### 关键笔记

#### 1. First API Call

- 鉴权头是 `Authorization: Bearer <API_KEY>`，密钥必须来自环境变量，不能写死在代码或提交到 Git。
- 请求体的核心字段是 `model` 和 `messages`；`messages` 至少包含一条消息，每条消息带 `role` 与 `content`。
- 当前练习直接使用 HTTPX，调用路径为 `/chat/completions`，并设置 30 秒超时。
- 成功响应的主要内容位于 `choices[0].message.content`；completion ID 或响应头中的 request ID 可用于排查问题。
- HTTP 成功不代表业务数据一定正确，仍要检查响应结构、内容是否为空以及能否通过业务模型校验。

#### 2. JSON Output

- 开启方式：请求中设置 `response_format={"type": "json_object"}`。
- Prompt 中必须明确出现“JSON”，并清楚描述字段名、类型和允许值；最好提供期望格式示例。
- JSON Output 保证返回内容可以是合法 JSON 字符串，但不等于字段一定符合业务约束，因此下一步还需要 Pydantic 校验。
- 应合理设置 `max_tokens`，否则 JSON 可能在中间被截断。
- 官方文档提示 JSON Output 偶尔可能返回空内容，程序需要对空字符串、非法 JSON 和字段缺失分别处理。

#### 3. usage 与 Token

- Token 是模型处理文本和计费的单位，实际数量应以每次 API 响应中的 `usage` 为准，不依赖字符数估算。
- 常用字段：`prompt_tokens` 表示输入消耗，`completion_tokens` 表示输出消耗，`total_tokens` 表示本次总消耗。
- 当前程序把完整 `usage` 原样记录到 `runs.jsonl`，方便后续统计每日用量、平均耗时和失败次数。
- `usage` 是“本次调用用了多少”，不是账户级限额。控制费用还需要单次 `max_tokens`、本地每日预算检查和平台余额三层保护。

#### 4. 错误码与处理

| 状态码 | 含义 | 当前应对方式 |
| --- | --- | --- |
| 400 | 请求体格式错误 | 检查 JSON、字段名和 Content-Type，记录错误但不记录密钥 |
| 401 | API Key 错误或鉴权失败 | 检查 `.env`；禁止把完整 Key 输出到终端或日志 |
| 402 | 账户余额不足 | 停止重试，检查余额或充值 |
| 422 | 请求参数不合法 | 按响应提示修正模型名、参数类型或取值 |
| 429 | 请求过快或超过并发限制 | 限速，并使用带上限和退避的重试 |
| 500 | DeepSeek 服务端错误 | 短暂等待后有限重试；持续发生时保留 request ID 排查 |
| 503 | 服务过载 | 短暂等待后有限重试，避免立即高频重放 |

- DNS、连接失败和客户端超时不一定有 HTTP 状态码，应单独作为 `network_error` 处理。
- 不是所有错误都适合重试：401、402、400、422 通常需要先修正配置或请求；429、500、503 才考虑有限重试。

### 后续工程验证

- 本地预算是学习阶段的账本保护：预算检查发生在请求前，累计值达到上限后不再调用外部 API。
- 错误 Key 验收不能用 Mock 代替；沙箱内第一次请求只得到网络错误，放行真实网络后得到 HTTP 401，才算完成鉴权错误路径验证。
- 当前实现不是并发计费系统：检查和写账之间没有原子预留，预算下方的最后一次调用也可能使总量越界。

### 遇到的问题

- `uv` 通过安装脚本放在 `~/.local/bin`，旧终端没有加载该路径；补充 PATH 后可以使用。
- `uv` 默认缓存目录在受限环境中不可写；测试时使用 `/tmp/uv-cache` 后恢复正常。
- 真实错误 Key 请求在沙箱网络中先表现为 `network_error`；允许网络访问后才得到预期 HTTP 401。

### 关键结论

- 这一步只是“程序调用一次模型并接收回复”，还不是具备工具循环、检索和状态管理的完整 Agent。
- 结构化输出应分两层：DeepSeek JSON Output 负责生成合法 JSON，Pydantic 负责业务 schema 校验。
- 日志只保存排错和成本需要的元数据；API Key、个人健康信息、公司资料和回答正文不进入调用账本。
- 错误处理必须区分配置错误、参数错误、限流、服务端错误和网络错误，不能遇到所有失败都无限重试。
