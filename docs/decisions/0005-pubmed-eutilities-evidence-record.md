# 0005：使用 ESearch + EFetch 建立统一 PubMed 证据记录

- 状态：已接受
- 日期：2026-07-30

## 背景

Agent Loop 已能安全执行白名单工具并验证答案来源，但正式 `search_pubmed` 仍返回
`tool_unavailable`。下一阶段的 RAG、引用过滤和 eval 都需要稳定、可追溯且不依赖模型自由文本的数据合同。

## 决定

- 使用 NCBI 官方 E-utilities：ESearch 以 JSON 返回按相关性排序的 PMID，EFetch 以 XML 返回完整公开记录；
- 在项目内定义 `EvidenceSource`、`EvidenceRecord` 和 `EvidenceSearchResult`，保留来源 ID、公开 URL、数据源、
  标题、摘要和完整或部分发布日期；
- `PubMedClient` 接受可注入的 `httpx.AsyncClient`，生产默认路径自行管理连接，自动测试使用
  `MockTransport` 且不访问网络；
- 保留单次 HTTP timeout 和工具 handler 总 timeout 两层资源边界；
- timeout、网络、HTTP 和响应解析失败转换成稳定工具错误，只公开错误类型、状态码、timeout 或响应错误码，
  不回传上游正文和底层网络消息；
- `search_trials` 和 `get_source_metadata` 在真实后端实现前继续明确返回 `tool_unavailable`。

NCBI 参数与使用规则以
[E-utilities In-Depth](https://www.ncbi.nlm.nih.gov/books/NBK25499/) 和
[NCBI Policies and Disclaimers](https://www.ncbi.nlm.nih.gov/home/about/policies/) 为准。调用固定包含
`tool` 参数，并允许通过 `PUBMED_EMAIL` 配置有效联系邮箱；当前低频 MVP 不使用 API key。

## 影响

- Agent 已可从真实 PubMed observation 收集并校验 `PMID-*` 引用，不再依赖模拟记录生成 PubMed 答案；
- ESearch 与 EFetch 是两次串行外部请求，工具总 timeout 必须大于两次单请求 timeout；
- PubMed 的发布日期可能只有年份、月份或自由格式 `MedlineDate`，因此统一模型保留字符串而非强制完整日期；
- 下一步可以直接基于 `EvidenceRecord` 建立确定性 chunk、可重建语料和 BM25 baseline。
