# 0031：在线 PubMed 入口采用请求级临时 RAG

- 状态：已接受
- 日期：2026-08-06

## 背景

`POST /analyze/online` 原先把 PubMed 排序靠前的最多 5 条完整记录直接交给第二轮模型。该路径是真实在线检索，
但应用没有对候选内容执行切块和二次相关性排序，不能称为 Online RAG。现场演示需要保留固定两轮控制流，同时
展示检索增强流程，又不能把每次在线结果写入版本化本地语料或引入数据库、外部向量服务和长时导入任务。

## 决定

- 保留 `POST /analyze/online` 路径和最多两次模型决策，把第一轮专用工具改为 `search_pubmed_rag`；
- 工具参数只允许公开医学 `query`，候选数和输出数由应用固定，模型不能扩大资源边界；
- 每次工具执行通过现有 PubMed client 获取最多 10 条候选，使用正式 `build_corpus` 清洗和切块；
- 只在当前调用栈内构建 `HybridRetrievalService`，使用 BM25、确定性 256 维 hashing embedding、exact vector
  和 RRF 融合，向模型返回 Top 5 chunk 及公开来源 metadata；
- 不返回全部候选记录，不写 JSONL、不保存索引、不修改本地语料、不跨请求缓存；空结果直接返回空 hits；
- 临时建索引和查询故障分别映射为 `online_rag_index_build_failed` 与 `online_rag_query_failed`，错误不包含 query；
- 自动测试使用 Fake/MockTransport；真实 smoke 只访问公开 NCBI，不调用 DeepSeek。

本决策替代 0029 中“在线入口直接返回最多 5 条 PubMed 记录”和“在线注册表执行通用 `search_pubmed`”的当前
实现细节；0029 的固定两轮、PubMed-only、关闭 Thinking、共享预算/限速和引用校验决定继续有效。

## 影响

- 在线入口现在具备完整的请求级“retrieve → chunk → hybrid rank → augment → answer”链路，且无需提前导入文档；
- 每次请求都会重复执行切块和小型索引构建，以少量 CPU/内存换取零持久化和请求隔离；10 条候选的规模使该
  成本保持有界；
- 当前 vector 路线是确定性 hashing baseline，不是医学语义 embedding 或 cross-encoder reranker；它适合可重复
  演示，不能声称达到生产级语义召回质量；
- 数据源仍严格限定为 PubMed，不是全网搜索；空结果或 Top 5 证据不足时仍必须澄清或拒绝，不能编造引用。
