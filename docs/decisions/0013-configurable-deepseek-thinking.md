# ADR 0013：以可配置 Thinking 扩展有界 Agent Loop

## 状态

已接受，2026-08-04。

## 背景

正式 DeepSeek Agent 为了保持早期 strict Tool Call 验收稳定，显式关闭了 Thinking。当前模型已经支持
Thinking 与 Tool Calls，但工具调用轮次的 `assistant.reasoning_content` 必须在后续请求中完整回传；只切换
请求参数而不扩展内部消息合同，会导致下一轮请求缺少供应商要求的上下文。Thinking 还会增加生成 Token，并在
多轮回传时成为后续输入；现有账本只能看到总用量，不能区分推理 Token。

## 决策

- 用 `DEEPSEEK_THINKING_ENABLED` 控制正式 Agent 与兼容 `/structure` 入口，默认开启；用
  `DEEPSEEK_REASONING_EFFORT=high|max` 控制强度，默认 `high`，`max` 必须显式选择。
- Thinking Tool Call 同时保留供应商返回的 `assistant.content`、`reasoning_content` 和单个 strict
  `tool_call`，只在本次 Agent 运行的内部消息中使用，并随工具 observation 一起进入下一次模型请求。
- Thinking 开启时，Tool Call 响应必须显式携带字符串类型的 `reasoning_content`；缺失或类型非法视为稳定
  上游响应合同错误，不继续执行工具。
- API、step trace 和 JSONL 账本不返回或持久化 reasoning 正文。`TokenUsage` 只增加供应商
  `completion_tokens_details.reasoning_tokens` 数值，并在多轮结果中确定性求和。
- `DEEPSEEK_MAX_TOKENS` 继续作为单次完整生成上限，推理与最终终态共享该额度；每日预算仍按供应商
  `usage.total_tokens` 统计。历史单轮指定工具学习 CLI 保持 Thinking 关闭，不改动冻结实验合同。
- 自动测试使用 `MockTransport` 覆盖 Thinking 请求参数、两轮 reasoning 原样回传、缺失 reasoning、关闭
  Thinking 的兼容路径、推理用量聚合和日志正文脱敏；默认测试不访问 DeepSeek。

## 后果

- 正式 Agent 能在 Thinking 模式下安全执行一到三轮决策，不会因为丢失 reasoning 上下文导致后续 400。
- 推理正文只存在于短生命周期内存消息，既满足供应商协议，又不扩大公开 API 和持久化日志的数据边界。
- Thinking 会增加延迟、输出 Token 与后续轮次的输入 Token；`high` 是默认成本边界，真实使用仍受每日预算
  和最多三轮模型决策限制。
- 供应商返回 HTTP 200 但在本地解析 usage 前失败时，账本仍可能低估真实费用；本决策不解决调用预留、并发
  预算或生产级计费对账。
