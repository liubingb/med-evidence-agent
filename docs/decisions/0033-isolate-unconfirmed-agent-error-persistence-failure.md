# 0033：隔离无 usage 模型错误记录持久化失败

- 状态：已接受
- 日期：2026-08-07

## 背景

DeepSeek 调用发生 HTTP、网络、timeout 或响应包错误后，`RecordedDecisionModel` 会在共享预算门禁内追加一条
脱敏 `AgentDecision` 错误记录。若错误没有合法 `TokenUsage`，应用不会估算或计入预算；此前该记录写入再抛出
`OSError` 时，底层异常会越过稳定 API 边界形成通用 500。因为没有已确认 usage，不能把它误作 usage 丢失并
关闭预算门禁。

## 决定

- 对没有可确认 usage 的 `DeepSeekClientError`，若 `record_agent_model_error` 抛出 `OSError`，转换为独立
  `AgentDecisionErrorPersistenceError`，稳定状态为 `agent_decision_error_persistence_failed`；
- 该错误不继承 `DeepSeekClientError`，`/analyze` 显式映射为 HTTP 503，避免误标为模型错误；
- 只发布稳定状态和错误类型，不包含原模型错误、输入、响应、Prompt、reasoning、底层 I/O 消息或路径；
- 不声明、估算或补写 usage，不重试模型或错误记录，不调用预算门禁 fail-closed；锁正常释放，后续请求继续
  按实际账本检查预算；
- 保持携带合法 usage 的合同错误记录失败逻辑不变：该路径仍关闭门禁并返回
  `token_usage_persistence_failed`；
- 用可控 Fake recorder 覆盖 HTTP、网络、timeout、无 usage 响应错误、单次写入尝试、API 503 和同一门禁的
  后续健康请求。

## 影响

- 双重故障不再泄漏原始 `OSError`，调用方可区分“模型错误元数据未持久化”与模型本身的稳定错误；
- 未知用量风险仍按既有合同保留，不会被猜测为零或任意数值；门禁以实际账本继续工作；
- 当前不覆盖 `/structure`、最终 AgentRun 摘要、携带合法 usage 的合同错误、自动重试、备用日志后端、外部
  数据库或分布式协调。
