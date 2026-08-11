# 0040：统一兼容结构化入口的已确认 usage 持久化失败

- 状态：已接受
- 日期：2026-08-11

## 背景

兼容 `POST /structure` 的模型响应合同错误可以携带已经通过 `TokenUsage` 校验的 usage。此前该错误的唯一一次
`record_error` 追加抛出 `OSError` 时，同步 analyzer 会重新抛出原 `DeepSeekResponseError`，API 因而返回
模型合同错误 502，掩盖了已确认用量没有进入预算账本的事实，也无法准确表达账本已经低估。

## 决定

- `DeepSeekResponseError` 携带合法 usage、但唯一一次 `record_error` 追加抛出 `OSError` 时，复用
  `StructureTokenUsagePersistenceError`，返回 `structure_token_usage_persistence_failed` HTTP 503；
- API 只发布稳定状态和错误类型，不发布 usage 数值、响应正文、request ID、底层 I/O 消息、路径或输入；
- 不重试模型或记录，不估算、伪造或补写 usage，也不把该错误改写成模型成功；
- 保留同步请求级边界，不引入跨请求 fail-closed 状态。失败后账本保持低估，后续请求仍按实际账本重新检查；
- 无 usage 模型错误继续使用 `structure_model_error_persistence_failed`，模型成功记录失败继续使用同一个已确认
  usage 持久化错误。

## 影响

- `/structure` 的成功结果和合同错误只要已经确认 usage，记录追加失败都会使用一致的 503 语义；
- 调用方能够区分模型合同错误与已确认 usage 未持久化，响应不泄露模型或本地存储细节；
- 该兼容入口仍不能作为生产级硬预算；跨请求同步门禁、自动重试、外部数据库和分布式协调不在本决策范围。
