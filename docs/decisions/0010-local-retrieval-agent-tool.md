# ADR 0010：以 strict 本地工具接入版本化检索服务

## 状态

已接受，2026-08-03。

## 背景

项目已有一次加载版本化 JSONL、构建 BM25/exact vector 索引并执行 RRF 的
`HybridRetrievalService`，但 Agent Loop 只能调用在线 PubMed 或尚不可用的工具。若直接在 handler 内复制
检索实现，会形成第二套输入、版本和错误合同；若把语料初始化错误抛出依赖构造，则模型也无法根据安全
observation 收敛。

## 决策

- 正式 Agent 新增 strict `search_local_evidence(query, limit)`；查询最长 1000 字符，单次最多返回 10 个
  chunk，拒绝额外字段和不可检索文本。
- handler 只把已校验参数转换为 `HybridRetrievalQuery` 并调用 `HybridRetrievalService.search`，成功时返回
  正式 `HybridRetrievalResult`，不复制 loader、索引或融合逻辑。
- 运行时通过 `LOCAL_EVIDENCE_CORPUS_PATH` 指定版本化 JSONL。语料初始化失败仍注册该工具，在执行时返回
  稳定安全 observation，使有界 Loop 能进入 `clarify/refuse`。
- `RetrievalServiceError` 在工具边界转换为 `LocalEvidenceRetrievalError`，保留
  `corpus_unavailable`、`corpus_invalid`、`retrieval_index_build_failed` 或
  `retrieval_index_query_failed` 状态，但不暴露路径、查询正文或 provider 细节。
- 成功结果保留完整 `EvidenceChunk` 来源。Agent Loop 继续只从可信 observation 的显式 `source_id` 收集
  引用，未观察来源不会发布。
- 冻结的三工具单轮学习 payload 不扩展；正式 Agent 模型独立声明第四个本地工具。

## 后果

- 固定本地语料现在能完成 `tool_call -> observation -> answer` 的最小 RAG 闭环，且不访问网络或下载模型。
- 语料和索引故障成为可测试、可收敛的工具失败，不会在 Agent 依赖构造阶段泄漏内部信息。
- 当前索引仍是同步内存小语料实现；每次构造 Agent 依赖都会重新加载和建索引。应用级缓存、在线 embedding、
  golden set 和 eval 不属于本决策范围。
