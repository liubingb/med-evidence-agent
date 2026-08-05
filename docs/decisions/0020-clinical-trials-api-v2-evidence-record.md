# 0020：以 ClinicalTrials.gov API v2 接入第二公开资料后端

- 状态：已接受
- 日期：2026-08-05

## 背景

MVP 已用 PubMed 和版本化本地语料闭合公开论文检索，但 `search_trials` 仍只有 strict 参数合同和不可用
handler。项目需要在不改变 Agent Loop、引用校验和医疗安全边界的前提下，验证第二个真实公开资料后端也能复用
统一证据模型。

## 决定

- 使用 ClinicalTrials.gov API v2 的 `GET /api/v2/studies`，以 `query.term` 搜索公开主题，以 `pageSize`
  限制最多 10 条，并请求 `totalCount`；
- 将本地 `all/recruiting/active/completed` 映射为无过滤或 API 的 `RECRUITING`、
  `ACTIVE_NOT_RECRUITING`、`COMPLETED` 状态过滤；
- 只选择 NCT ID、简短/官方标题、brief summary 和首次公开日期，映射为现有 `EvidenceRecord`；来源 URL 固定
  指向公开的 `clinicaltrials.gov/study/{nct_id}`；
- `ClinicalTrialsClient` 接受可注入 `httpx.AsyncClient`；自动测试使用 `MockTransport`，正式请求默认自行管理
  client 生命周期；
- 客户端 HTTP timeout 与 `ToolRegistry` 总 timeout 分层生效；网络、HTTP、非法 JSON、响应形状和缺失记录
  映射为稳定脱敏错误，不发布上游正文或底层错误消息；
- `get_source_metadata` 继续返回 `tool_unavailable`，本任务不增加新数据源、框架或持久化。

API 端点、参数与字段结构以 ClinicalTrials.gov 的
[API 迁移指南](https://clinicaltrials.gov/data-api/about-api/api-migration)、
[API 说明](https://clinicaltrials.gov/data-api/api)和
[Study Data Structure](https://clinicaltrials.gov/data-api/about-api/study-data-structure)为准。

## 影响

- 正式 Agent 可在不修改 Loop 合同的情况下执行真实 `search_trials`，并继续用本轮可信 observation 校验 NCT
  引用；
- 工具只返回登记信息，不代表试验结果、疗效、安全性或招募建议；
- 状态过滤是首版固定枚举映射，不覆盖 ClinicalTrials.gov 的全部登记状态；扩展枚举前需同步 strict schema、
  客户端映射和回归数据；
- 默认 CI 仍完全离线，真实公开 API smoke 只作为显式手工验收。
