# 0042：将 Agent 已确认 usage 持久化失败映射为 503

- 状态：已接受
- 日期：2026-08-12

## 背景

共享异步预算门禁在模型成功或合同错误的已确认 usage 无法落盘时，会关闭当前 lifespan 的门禁并抛出
`TokenUsagePersistenceError`。该错误继承 `DeepSeekClientError`，此前 `POST /analyze` 的通用异常分支将其
映射为 HTTP 502，`POST /analyze/online` 又复用同一处理，因此把本地账本不可用误报成了上游模型故障。

## 决定

- 在两个 Agent 入口共用的 API 错误处理里，先于通用 `DeepSeekClientError` 捕获
  `TokenUsagePersistenceError`，返回 HTTP 503；
- 响应只包含稳定的 `token_usage_persistence_failed` 和错误类型，不发布输入、Prompt、模型正文、usage、
  底层 I/O 消息或路径；
- 不修改门禁 fail-closed、usage 记录、重试或预算检查行为；
- DeepSeek HTTP、网络和响应合同错误继续映射为 502，timeout 继续映射为 504；
- 用 dependency override 对 `/analyze` 与 `/analyze/online` 验证同一 503 合同，并单独回归其他模型错误映射。

## 影响

- 调用方能把已确认 usage 未持久化识别为本地服务不可用，而不是上游模型失败；
- 两个 Agent 入口与预算账本读取失败的 503 语义保持一致；
- 本决策不改变 `/structure`、历史 Tool Call CLI、多 worker/多副本边界或底层持久化机制。
