# 0039：隔离兼容结构化入口的成功 usage 记录失败

- 状态：已接受
- 日期：2026-08-11

## 背景

兼容 `POST /structure` 在模型成功返回后，会把响应中已确认的 usage 追加到同步 JSONL 预算账本。此前
`record_success` 抛出 `OSError` 时，底层异常会形成通用 500；模型费用已经产生，但响应既没有稳定错误，
账本也没有该次用量。该路径不能返回看似成功的结构化结果，也不能通过重试模型、估算或伪造 usage 掩盖故障。

## 决定

- 新增独立 `StructureTokenUsagePersistenceError`；仅在 `/structure` 模型成功结果的唯一一次
  `record_success` 追加抛出 `OSError` 时转换为 `structure_token_usage_persistence_failed`；
- API 将该错误映射为 HTTP 503，只发布稳定状态和错误类型，不发布输入、模型正文、request ID、底层 I/O
  消息或路径；
- 不返回模型成功结果，不重试模型或记录，不改写其他账本内容，也不伪造、估算或补写 usage；
- 同步 `EvidenceAnalyzer` 按请求构造，本任务不引入跨请求 fail-closed 状态。失败后账本保持低估，后续请求
  仍按实际账本重新检查；这是兼容入口的显式风险，不把它描述为生产级硬预算；
- 用可控 Fake client/recorder 覆盖单次预算读取、单次模型调用、单次成功记录尝试、零错误记录、API 脱敏和
  零补写。

## 影响

- `/structure` 的成功 usage 记录失败不再泄露底层异常、形成通用 500 或发布未对账的成功结果；
- 独立错误名避免暗示该同步路径复用了 `/analyze` 的 lifespan fail-closed 门禁；
- 当时不覆盖的合法 usage 模型合同错误记录失败已由
  [0040](0040-unify-structure-confirmed-usage-persistence-failure.md) 收口；跨请求同步门禁、历史 Tool Call CLI、
  自动重试、外部数据库或分布式协调仍不在范围内。
