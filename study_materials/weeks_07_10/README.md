# 第 7-10 周 RAG 可靠性学习总结

整理日期：2026-07-30

本阶段会在 `golden set`、`grader`、`baseline`、`Hit@K` 或 `MRR` 第一次承担作用时就地解释。忘记前置概念时
再查上一级的[基础概念与术语索引](../00_foundations_and_glossary.md)，不用先背完整术语表。

这组资料承接[第 6 周 RAG 索引基础](../weeks_04_06/week_06_rag_indexing.md)，覆盖引用与来源过滤、检索优化、
离线评估和数据质量收口。它是后续阶段的预习总结，不代表第 6-10 周代码、实验或主项目验收已经完成。

## 四周主线

```text
第 6 周：建立可重建的 dense / BM25 检索 baseline
  ↓
第 7 周：先执行来源与许可过滤，再生成逐条可核验引用
  ↓
第 8 周：用 query rewrite、hybrid search 和 rerank 做受控对比
  ↓
第 9 周：用 golden set 分别评估检索、引用、回答与拒答
  ↓
第 10 周：修数据、切分和失败复现，不再叠加新算法
```

| 周次 | 要回答的核心问题 | 最小产物 | 本周不做 |
| --- | --- | --- | --- |
| 第 7 周 | 结果是否来自允许使用的来源，关键结论能否定位到证据？ | 服务端过滤、引用合同、证据不足拒答用例 | query rewrite、rerank |
| 第 8 周 | 新策略是否真的提高召回/排序，并且延迟可接受？ | dense/BM25/hybrid/rerank 消融表 | 凭单次演示合入策略 |
| 第 9 周 | 如何稳定发现检索、引用、回答和拒答的回归？ | `golden.jsonl`、eval CLI、pytest 参数化、失败报告 | 只用一个总分掩盖失败 |
| 第 10 周 | 失败来自数据、切分、检索、引用还是回答？ | 失败分类、切分实验、复现清单、50 条 golden set 计划 | 再增加检索算法 |

## 推荐阅读顺序

1. [第 6 周：RAG、BGE-M3、pgvector 与 BM25](../weeks_04_06/week_06_rag_indexing.md)
2. [第 7 周：引用、metadata filtering 与证据不足拒答](week_07_citations_filtering.md)
3. [第 8 周：query rewrite、hybrid search、rerank 与指标](week_08_retrieval_optimization.md)
4. [第 9 周：golden set、OpenAI Evals 思想与 pytest 参数化](week_09_evaluation.md)
5. [第 10 周：数据质量、切分实验、失败分类与复现](week_10_quality_reproducibility.md)

## 贯穿四周的固定原则

- 来源资格是硬约束，相关性分数是软排序；不能让高相似度越过白名单、许可或日期规则。
- 来源过滤必须在服务端检索查询中完成；Prompt 只能使用已经过滤的候选，不能承担访问控制。
- 引用必须从检索结果的稳定 `source_id/chunk_id` 生成，模型不得自行编造 URL 或文献编号。
- 检索、引用、回答和拒答使用不同指标；一个总成功率无法说明失败发生在哪一层。
- 新策略只有在同一 golden set 上带来可重复收益，且 P95、Token/成本和失败类型可接受时才合入。
- 第 10 周优先修资料、标签、chunk 和复现能力，不用新算法掩盖数据问题。
- 全程只使用公开、明确授权或自行编写的模拟资料，不接入患者资料、公司知识库或私密账号数据。

## 最终应能讲清楚

- 为什么 `WHERE source_id/许可/日期` 与向量相似度排序不是一回事；
- 为什么“回答里有链接”不等于“关键结论被证据支持”；
- dense、BM25、hybrid、rerank 各自解决什么问题，以及如何做消融；
- Hit@K、MRR、P95 各测什么，为什么不能互相替代；
- 为什么检索命中后仍可能引用错误、回答错误或应拒答却回答；
- 如何用一个 `case_id` 从失败报告追到语料版本、chunk 参数、索引版本和代码提交。
