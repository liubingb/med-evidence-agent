# 0027：预算账本读取失败时关闭 lifespan 模型门禁

- 状态：已接受
- 日期：2026-08-06

## 背景

共享 DeepSeek 预算门禁在每次模型调用前读取本地 JSONL 账本并统计 UTC 当日已确认 usage。账本文件不可读、
JSONL 损坏、时间戳非法或已确认 `usage.total_tokens` 不符合合同会在外部请求前阻止调用，但此前底层
`OSError` / `ValueError` 会越过应用错误边界，形成不稳定的通用 500；后续等待者还会重复读取同一故障账本。

## 决定

- 新增稳定 `TokenBudgetLedgerError`，只发布 `token_budget_ledger_unavailable` 和错误类型，不包含文件路径、
  行内容、底层异常、Prompt 或模型信息；`POST /analyze` 将其映射为 HTTP 503；
- `AsyncDailyTokenBudgetGate` 在持有共享锁时捕获预算读取产生的 `OSError` / `ValueError`，在调用模型前设置
  当前实例的账本读取失败状态，并以 `raise ... from None` 隐藏底层异常链；
- 后续等待者取得同一门禁后直接返回相同稳定错误，不再次读取账本、不调用模型，也不尝试写入错误记录；新
  lifespan 创建独立门禁并重新读取实际账本；
- `RunRecorder` 明确拒绝空行并要求 JSONL 每行是对象、`usage` 是对象；所有已确认记录的 `total_tokens` 必须是非布尔
  的非负整数，与 `TokenUsage` 合同一致。无论记录日期是否为当天，损坏的已确认 usage 都不能被跳过；
- 读取失败只读不改：不跳过、修复、删除或重写损坏行，不猜测 Token，也不增加自动重试或备用存储；
- 自动测试使用临时 JSONL 与可控 Fake recorder，覆盖文件读取异常、空行、非法 JSON、record/usage 形状、
  时间戳、负数、布尔和非整数 Token、并发等待者、零模型调用、原文件字节不变与 API 脱敏 503。

## 影响

- 同一 lifespan 在预算快照无法可信计算后会一致 fail closed，不再返回通用 500，也不会触达 DeepSeek；
- 该内存状态不跨 lifespan、worker 或副本传播；重启不会修复账本，新实例仍会因同一损坏内容安全失败；
- 本决策不改变已确认 usage 追加失败熔断、每日预算数值、预算下方最后一次调用可能实际超额的合同，也不覆盖
  `/structure` 的独立同步预算路径；
- 最终 AgentRun 摘要等不参与预算统计的记录仍可能在追加失败时越过稳定应用错误边界，需要单独定义合同。
