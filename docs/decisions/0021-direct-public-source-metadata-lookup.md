# 0021：按规范化 PMID/NCT ID 直接查询公开来源详情

- 状态：已接受
- 日期：2026-08-05

## 背景

PubMed 与 ClinicalTrials.gov 已能按主题搜索并返回统一 `EvidenceRecord`，但正式
`get_source_metadata` 仍是不可用占位。Agent 已经持有规范化来源 ID 时，不应再次执行主题搜索，也不能依赖
模型拼接任意 URL 或解释非规范化标识。

## 决定

- `get_source_metadata` 只接受与 `EvidenceRecord` 一致的 `PMID-<数字>` 或 `NCT<8 位数字>`，拒绝 DOI、
  PMCID、NCT 连字符变体、别名、自由文本 URL 和额外字段；
- PMID 通过 NCBI EFetch 的单个 `id` 参数直接读取 XML，NCT 通过 ClinicalTrials.gov API v2 的
  `GET /studies/{nctId}` 直接读取 JSON，不先执行 ESearch 或 `/studies` 主题搜索；
- handler 在参数校验后按来源前缀分派，并将两路成功结果统一序列化为单个 `EvidenceRecord`；
- PubMed 空记录集与 ClinicalTrials.gov 404 统一映射为 `source_not_found`，记录不包含请求 ID；两类来源的
  timeout、网络、HTTP、响应解析和返回 ID 不匹配继续使用稳定脱敏错误合同，并记录实际工具名；
- 两个客户端继续允许注入 `httpx.AsyncClient`，自动测试使用 `MockTransport` 覆盖成功、未找到、timeout、
  网络、HTTP 和响应损坏，默认测试不访问网络；来源详情工具另有覆盖单次 HTTP 调用的总 timeout。

直接查询端点以 NCBI
[E-utilities In-Depth](https://www.ncbi.nlm.nih.gov/books/NBK25499/)和 ClinicalTrials.gov
[API Migration Guide](https://clinicaltrials.gov/data-about-studies/api-migration)为准。

## 影响

- 正式 Agent 可在同一有界 Loop 中解析已知 PMID/NCT 的公开详情，成功 observation 继续进入现有可信来源
  集合和最终引用校验；
- `get_source_metadata` 不扩展数据源范围，也不保存上游响应或新的持久化状态；
- 不支持的来源标识会在 HTTP 前被参数合同拒绝，后续若增加 DOI、PMCID 或第三数据源，需要单独定义规范化、
  分派、错误与数据安全边界。
