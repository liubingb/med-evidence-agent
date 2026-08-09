# 0034：隔离预算拒绝记录持久化失败

- 状态：已接受
- 日期：2026-08-09

## 背景

共享预算门禁会在模型调用前读取实际账本；当天已确认 Token 达到预算时，它抛出
`DailyTokenBudgetExceeded`，随后 `RecordedDecisionModel` 追加一条脱敏 `budget_exceeded` 记录。此前该次追加
再抛出 `OSError` 时，底层异常会越过稳定 API 边界形成通用 500。模型在这条路径上没有被调用，预算账本仍然
可信，因此不能把记录故障误作已确认 usage 丢失或改变预算已耗尽事实。

## 决定

- `budget_exceeded` 记录追加抛出 `OSError` 时，转换为独立 `BudgetRejectionPersistenceError`，稳定状态为
  `budget_rejection_persistence_failed`；
- `/analyze` 将该状态映射为 HTTP 503，只发布稳定状态与错误类型，不包含输入、Prompt、底层 I/O 消息或路径；
- 不调用或重试模型，不重试失败记录，不修改、删除、修复或重写预算账本；
- 不调用共享门禁的 fail-closed，不把记录失败标记为 usage 丢失；锁已正常释放，门禁仍以实际账本为准；
- 记录器恢复后的下一请求重新读取同一账本，并返回正常 `budget_exceeded` HTTP 429；
- 用可控 Fake recorder 验证零模型调用、单次失败记录尝试、API 脱敏映射，以及同一门禁恢复后的原预算拒绝。

## 影响

- 预算拒绝与记录追加的双重故障不再形成原始 500，也不会掩盖预算已经耗尽的事实；
- 503 表示本次拒绝元数据没有持久化，调用方可与正常的预算 429 区分；
- 当前不覆盖兼容 `/structure`、模型已发起的错误、最终 AgentRun 摘要、自动重试、外部数据库或分布式协调。
