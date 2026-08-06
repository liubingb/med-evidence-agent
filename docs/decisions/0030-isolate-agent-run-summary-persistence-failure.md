# 0030：隔离最终 AgentRun 摘要持久化失败

- 状态：已接受
- 日期：2026-08-06

## 背景

Agent 的每轮 DeepSeek 决策会在共享预算门禁内先持久化已确认 usage；Loop 结束后还会追加一条不参与预算统计的
`AgentRun` 脱敏控制流摘要。此前最终摘要写入抛出的 `OSError` 会越过项目错误边界并形成通用 500。此时模型
调用已经完成且 usage 已落盘，因此不能回滚或重复记账，也不能像 usage 写入失败那样关闭仍可信的预算门禁。

## 决定

- 在 `AgentAnalyzer` 的最终 `record_agent_run` 边界只捕获本地 `OSError`，转换为独立的
  `AgentRunPersistenceError`，稳定状态为 `agent_run_persistence_failed`；
- 该错误不继承 `DeepSeekClientError`，避免把摘要故障误归类为模型失败；`/analyze` 显式映射为脱敏 HTTP 503；
- 错误只发布状态与错误类型，不记录或返回输入、答案、工具 observation、Prompt、reasoning、底层 I/O 消息
  或路径；
- 不调用预算门禁的 fail-closed，不重试摘要，不回滚、重复或补写已经成功持久化的 usage；后续请求继续由同一
  门禁依据实际账本检查预算；
- 用可控 Fake recorder 覆盖直接终态、工具后终态、摘要失败、API 映射和失败后的后续请求。

## 影响

- 最终脱敏摘要不可用时，调用方得到可识别且不泄密的 503，不再得到原始本地 I/O 500；
- 当前请求不返回可能缺少最终审计摘要的成功结果，但已经发生的模型用量保持可对账；
- 预算门禁只在预算账本读取失败或已确认 usage 无法落盘时关闭；非预算摘要失败不会阻止后续模型请求；
- 当前不增加自动重试、备用日志后端、外部数据库、分布式协调或 `/structure` 行为。
