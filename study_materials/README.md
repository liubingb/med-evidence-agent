# med-evidence-agent 学习资料入口

`study_materials/` 保存的是知识地图和历史课程资料，不决定当前项目开发顺序。当前要写什么代码，以
[`docs/project-status.md`](../docs/project-status.md) 中的“当前目标”和唯一下一步为准。

## 第一次阅读先从这里开始

如果看到 `golden set`、`BM25`、`embedding`、`grader`、`grounding` 等词还说不清含义，不要直接从周计划
硬读。先读：

1. [基础概念与术语手册](00_foundations_and_glossary.md)：先知道“是什么、有什么用、在本项目哪里出现”；
2. [第 6 周 RAG 从零主课](weeks_04_06/full_course/week_06/00_rag_from_zero.md)：用 3 条公开资料走一遍完整链路；
3. 再根据当前问题进入对应周次，而不是机械地从第 4 周顺序读到第 24 周。

最小概念链如下：

```text
公开资料
  -> 清洗后的 EvidenceRecord
  -> 切成 EvidenceChunk
  -> BM25 / vector 索引
  -> query 检索 top-k
  -> Agent 读取 observation
  -> 生成带来源的 answer / clarify / refuse
  -> 用 golden set + grader 评估
  -> 与 baseline 比较，决定是否发生 regression
```

## 按问题找资料

| 现在想弄懂什么 | 先读 | 再读 |
| --- | --- | --- |
| 测试、fixture、mock、集成测试 | [基础术语：测试与工程](00_foundations_and_glossary.md#五测试工程与可靠性) | [第 4 周测试](weeks_04_06/week_04_testing.md) |
| Docker、镜像、容器、CI | [基础术语：测试与工程](00_foundations_and_glossary.md#五测试工程与可靠性) | [第 5 周工程化](weeks_04_06/week_05_engineering.md) |
| RAG、chunk、embedding、BM25 | [基础术语：RAG](00_foundations_and_glossary.md#三rag-与检索基础) | [RAG 从零主课](weeks_04_06/full_course/week_06/00_rag_from_zero.md) |
| hybrid、RRF、Hit@K、MRR | [基础术语：检索与评估](00_foundations_and_glossary.md#四评估基础) | [第 8 周检索优化](weeks_07_10/week_08_retrieval_optimization.md) |
| golden set、grader、rubric、baseline | [Golden set 专题](00_foundations_and_glossary.md#二重点golden-set-到底是什么) | [第 9 周评估](weeks_07_10/week_09_evaluation.md) |
| 引用、grounding、证据不足 | [基础术语：证据与回答](00_foundations_and_glossary.md#六证据回答与医疗安全) | [第 7 周引用](weeks_07_10/week_07_citations_filtering.md) |
| state、checkpoint、幂等、重试 | [基础术语：Agent 与可靠性](00_foundations_and_glossary.md#七agent运行观测与协议) | [第 11-15 周](weeks_11_15/README.md) |
| trace、metric、安全、MCP | [基础术语：运行与协议](00_foundations_and_glossary.md#七agent运行观测与协议) | [第 16-20 周](weeks_16_20/README.md) |
| 打包、系统设计、发布 | [第 21-24 周总览](weeks_21_24/README.md) | 对应周次专题 |

## 全部课程

- [第 4-6 周：测试、工程化与 RAG 基础](weeks_04_06/README.md)
- [第 7-10 周：引用、检索优化与评估](weeks_07_10/README.md)
- [第 11-15 周：状态持久化与可靠性](weeks_11_15/README.md)
- [第 16-20 周：持续评估、可观测性、安全与 MCP](weeks_16_20/README.md)
- [第 21-24 周：项目说明、打包、系统设计与发布](weeks_21_24/README.md)

## 学一个名词的最低验收

“看过定义”不等于已经掌握。每个术语至少能回答下面四个问题：

1. 它是什么？用一句不依赖其他生词的话说明。
2. 它解决什么问题？如果不用会怎样？
3. 它不是什么？最容易和哪个概念混淆？
4. 它在本项目的哪个文件、字段或命令里出现？

不要背英文缩写。能用自己的例子说明输入、输出和失败情况，才算真正理解。
