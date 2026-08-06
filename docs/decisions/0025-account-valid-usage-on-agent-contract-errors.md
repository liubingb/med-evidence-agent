# 0025：对账 DeepSeek 决策合同错误中的合法 usage

- 状态：已接受
- 日期：2026-08-06

## 背景

DeepSeek 可能已经返回 HTTP 200、request ID 和合法 usage，但 Tool Call 或结构化终态不符合本地 Agent 决策
合同。此前适配器先解析决策，失败时丢失响应中的 usage；预算门禁又在释放锁后才写错误记录，导致已确认的
Token 用量既未进入账本，也无法在下一并发调用预算检查前可见。

## 决定

- Agent 模型适配器在 JSON envelope 成功解析后独立校验 usage 与决策合同；保留既有“usage 缺失按零兼容”
  的成功响应合同，但缺失 usage 不视为可确认的失败用量；
- Tool Call 或终态合同抛出 `DeepSeekResponseError` 时，只附加已通过现有 `TokenUsage` 合同校验的 usage；
  损坏 usage 不附加、不估算，也不回显原始值；
- 合法决策携带损坏 usage 时转换为稳定 `invalid_usage` 响应错误，避免 Pydantic 内部异常越过应用错误边界；
- `RunRecorder` 继续使用既有 `AgentDecision` 错误记录，只新增结构化 usage；UTC 每日预算统计同时累计成功记录
  和携带合法 usage 的 Agent `response_error`，其他错误不计入；
- `RecordedDecisionModel` 在共享预算锁内写模型成功或错误记录，确保下一等待者检查预算前能看到已确认 usage；
- 自动测试只使用 `MockTransport`、临时账本和固定模拟响应，覆盖非法终态、非法 Tool Call、合法/损坏 usage、
  脱敏和下一并发调用可见性。

## 影响

- HTTP 200 且 usage 合法的本地决策合同失败不再低估同一 lifespan 的已确认 Token 用量；错误仍保持
  `response_error`，不会被误报为业务成功；
- 账本不会保存响应正文、reasoning、Prompt 或工具参数，损坏 usage 的原始内容也不会落盘；
- usage 缺失/损坏、非法 JSON、请求发出后取消、账本追加失败或进程中断仍无法可靠确认或持久化消耗；本决策
  不猜测这些用量，不修改预算值、单次超额合同，也不增加重试、外部数据库或分布式锁。
