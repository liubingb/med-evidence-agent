# 0035：兼容结构化入口复用预算拒绝记录失败边界

- 状态：已接受
- 日期：2026-08-10

## 背景

兼容 `POST /structure` 使用同步 `DailyTokenBudget` 在调用模型前读取本地账本。预算耗尽时，`EvidenceAnalyzer`
捕获 `DailyTokenBudgetExceeded` 并追加一条脱敏 `budget_exceeded` 记录；此前该记录若再抛出 `OSError`，底层
异常会形成通用 500。模型尚未被调用，实际账本仍可信，因此该故障与 `/analyze` 已收口的预算拒绝记录失败
具有相同语义。

## 决定

- `EvidenceAnalyzer` 只在原异常为 `DailyTokenBudgetExceeded` 且 `record_error` 抛出 `OSError` 时，转换为
  现有 `BudgetRejectionPersistenceError`；其他模型错误和成功记录路径保持不变；
- `/structure` 将 `budget_rejection_persistence_failed` 映射为 HTTP 503，只发布稳定状态和错误类型；
- 不调用或重试模型，不重试失败记录，不修改、删除、修复或重写预算账本；
- 同步入口没有共享门禁状态，不把记录故障标记为模型错误或 usage 丢失；记录器恢复后的下一请求重新读取原
  账本并返回正常 `budget_exceeded` HTTP 429；
- 用可控 Fake client/recorder 验证零模型调用、单次失败记录尝试、API 脱敏映射和恢复后的原预算拒绝。

## 影响

- `/analyze` 与 `/structure` 对“模型调用前预算拒绝记录未持久化”使用同一稳定错误合同；
- 该复用不会把同步入口接入 lifespan 异步门禁，也不会改变预算统计或成功记录合同；
- 当前不覆盖模型已发起后的错误记录失败、成功 usage 记录失败、历史 Tool Call CLI、自动重试或分布式协调。
