# 第 6-10 周 RAG 与评估资料学习总结

日期：2026-07-30

## 总结

第 6-10 周不是五组孤立技术，而是一条逐层收紧的可靠性链：

```text
可追踪语料与可重建索引
  -> 服务端来源过滤
  -> 结论到 chunk 的引用
  -> 有 baseline 的检索优化
  -> 分层 golden set 评估
  -> 数据/切分/失败复现收口
```

详细讲义：

- [第 6 周：RAG、BGE-M3、pgvector 与 BM25](../../../study_materials/weeks_04_06/week_06_rag_indexing.md)
- [第 7-10 周总览](../../../study_materials/weeks_07_10/README.md)
- [第 7 周：引用、metadata filtering 与证据不足拒答](../../../study_materials/weeks_07_10/week_07_citations_filtering.md)
- [第 8 周：query rewrite、hybrid search、rerank 与指标](../../../study_materials/weeks_07_10/week_08_retrieval_optimization.md)
- [第 9 周：golden set、OpenAI Evals 思想与 pytest 参数化](../../../study_materials/weeks_07_10/week_09_evaluation.md)
- [第 10 周：数据质量、切分实验、失败分类与复现](../../../study_materials/weeks_07_10/week_10_quality_reproducibility.md)

## 每周核心结论

### 第 6 周

- RAG 首先是可验证的检索流水线，不是“文件放进向量库后让模型回答”。
- document/chunk 必须保留稳定 ID、来源、日期、许可、checksum、模型和切分版本。
- 10-50 篇小语料先用 exact vector search 与 BM25 baseline，不急着调 HNSW。
- BGE-M3 可支持 dense、sparse 和 multi-vector，但第一轮只选 dense，避免变量混杂。

### 第 7 周

- 白名单、许可、状态和日期是硬过滤；相关性只对通过过滤的候选排序。
- 过滤必须在服务端 repository/SQL 层完成，Prompt 不能承担访问控制。
- 引用正确包含两层：引用 ID/URL 有效，以及引用片段真正支持相邻结论。
- 无允许来源、只有部分证据或来源冲突时，应返回稳定的证据不足状态；医疗安全拒答另用独立 reason code。

### 第 8 周

- query rewrite 只改变检索表达，不能改变用户意图、过滤规则或安全边界；生成的扩展不是证据。
- dense 与 BM25 的失败类型互补，RRF 可以用名次融合不可直接比较的分数。
- reranker 只能重排候选池，无法找回召回阶段漏掉的文档，并会增加 P95。
- 新策略必须在同一 corpus/golden/chunk/filter 版本上做消融，只合入收益明确且延迟可接受的方案。

### 第 9 周

- golden set 需要分别标注检索来源、必需/禁止结论、引用、回答/拒答状态和过滤条件。
- Hit@K、MRR 测检索；citation validity/precision/coverage 测引用；回答与拒答另有 rubric 和混淆矩阵。
- 能用代码判定的先用确定性 grader；开放语义先由人工标注，模型 grader 必须与人工标签校准。
- 截至 2026-07-30，OpenAI 已公布旧 Evals 平台的弃用时间线。本项目只学习 eval-driven development 思想，
  不接入即将下线的平台，继续使用供应商无关的 `golden.jsonl + pytest + eval CLI`。

### 第 10 周

- 本周不学新检索算法，先排除语料、许可、解析、重复、标签和 chunk 问题。
- chunk 实验一次只改变一个主要变量，并为每组生成独立 index version。
- 失败按 ingestion、chunking、retrieval、rewrite/rerank、citation、answer/refusal 和 system 分类，记录最早根因。
- 每次 eval 保存代码、锁文件、语料、golden、配置、模型和硬件版本，使任一 case 可一条命令复现。

## 指标速记

- `Hit@K`：有多少查询在 top-k 至少命中一个预期来源；
- `MRR`：第一个相关结果名次倒数的平均值；
- `P95`：95% 测量值不超过的延迟位置，必须注明样本量、冷启动、硬件和测量边界；
- citation precision：实际引用中真正支持结论的比例；
- claim citation coverage：需要证据的结论中有有效引用的比例；
- refusal false negative：应该拒答却回答，是必须单独监控的安全失败。

## 对主项目的约束

- 当前真实进度仍是第 3 周 Day 1-2，不能因为完成预习就跳过第 3-5 周验收。
- 第 6 周先建立检索 baseline；第 7 周后才允许回答层消费检索结果。
- 非白名单引用、患者/公司私密资料、个体化诊疗输出必须始终为 0。
- 每周仍需单独完成实验、验收、主项目提炼评审、测试、状态更新和 Git 提交。

