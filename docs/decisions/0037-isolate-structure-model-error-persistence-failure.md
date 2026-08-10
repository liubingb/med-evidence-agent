# 0037：隔离兼容结构化入口的无 usage 模型错误记录失败

- 状态：已接受
- 日期：2026-08-10

## 背景

兼容 `POST /structure` 在模型请求已发起后，可能遇到 HTTP、网络、timeout 或响应错误。若错误中没有可确认
usage，`EvidenceAnalyzer` 会追加一条脱敏错误记录；此前该记录再抛出 `OSError` 时，底层异常会越过稳定 API
边界形成通用 500。未知用量不能凭估算写入账本，记录故障也不能伪装成原模型错误或预算拒绝。

## 决定

- 新增独立 `StructureModelErrorPersistenceError`；仅在无可确认 usage 的结构化模型错误记录追加抛出
  `OSError` 时转换为 `structure_model_error_persistence_failed`；
- `/structure` 将该错误映射为 HTTP 503，只发布稳定状态和错误类型，不发布输入、响应、Prompt、上游模型或
  底层 I/O 消息与路径；
- 不重试模型或失败记录，不估算、声明或补写 usage，不修改、删除、修复或重写预算账本；
- 该同步兼容入口不新增共享 fail-closed 状态；记录器恢复后的下一请求重新检查实际账本，固定模型错误恢复为
  原有 502/504；
- 用可控 Fake client/recorder 覆盖 HTTP、网络、timeout 和响应错误、单次模型调用与记录尝试、API 脱敏映射
  及恢复行为。

## 影响

- `/structure` 的无 usage 模型错误记录失败不再泄露底层异常或形成通用 500；
- 该边界与 `/analyze` 的 `agent_decision_error_persistence_failed` 语义一致，但保持独立错误名，避免暗示两者
  共用 lifespan 预算门禁；
- 当前不覆盖模型成功后的记录故障、同步预算账本读取故障、历史 Tool Call CLI、自动重试或分布式协调。
