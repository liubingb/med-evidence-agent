# 0009：以启动期内存索引封装本地 hybrid 检索服务

- 状态：已接受
- 日期：2026-08-02

## 背景

版本化 JSONL、BM25、exact vector 和 RRF 已分别具备稳定合同，但调用方仍需了解 loader、两类索引和融合
顺序。Agent 工具接入前需要先建立一个项目级边界，统一查询输入、融合输出和语料/索引故障，同时保持自动
测试离线且不泄漏文件路径或 embedding provider 内部信息。

## 决定

- 新增同步 `HybridRetrievalService`；通过 `from_corpus_jsonl` 一次加载并验证语料，在服务构建期为相同
  `EvidenceChunk` 集合建立 BM25 和 exact vector 内存索引；
- 使用 `HybridRetrievalQuery` 约束可检索文本最长 1000 字符、`limit` 为 1 到 100，拒绝额外字段；
- 查询时让两路使用相同 query 和 limit，再以固定 RRF 合并；`HybridRetrievalResult` 只公开最终
  `HybridSearchHit`，同时回传语料 schema、embedding metadata、fusion 版本和 `rrf_k`；
- 默认继续使用无需网络的 hashing embedding，允许构造服务时注入符合现有合同的 provider；
- 将缺失或不可读文件映射为 `corpus_unavailable`，损坏合同或非法 UTF-8 映射为 `corpus_invalid`，空语料或
  embedding/index 构建问题映射为 `retrieval_index_build_failed`，查询期 metadata 漂移或 provider 问题映射为
  `retrieval_index_query_failed`；错误记录不包含语料路径、查询正文或底层异常消息；
- 本任务不注册 Agent 工具、不改变 `/analyze`，也不实现持久化向量索引、ANN 或在线 embedding。

## 影响

- 后续 Agent 工具 handler 只需依赖查询/结果合同，不再重复 loader、index 或 RRF 编排；
- 当前索引在服务构建时同步生成，适合固定小语料；扩大语料前需要评估启动耗时、内存和持久化索引；
- 合法查询的空命中属于正常结果，但当前 exact top-k 没有相似度阈值，因此非空索引通常仍会返回向量候选；
- hashing embedding 仍只是离线基线，检索质量是否足够必须由后续 golden set 和 eval 决定。
