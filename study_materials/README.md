# med-evidence-agent 学习资料入口

`study_materials/` 保存的是知识地图和历史课程资料，不决定当前项目开发顺序。当前要写什么代码，以
[`docs/project-status.md`](../docs/project-status.md) 中的“当前目标”和唯一下一步为准。

## 第一次阅读怎么开始

直接进入当前主题。每篇课程会在关键术语第一次承担作用的位置就地解释，不要求先背术语表。例如第 9 周第一次使用
`golden set` 时，会立即说明它是“经过核验的固定考卷”，并在同一处区分 `grader`、`metric` 和 `baseline`。

推荐顺序：

1. 根据当前问题进入对应周次；
2. 在正文中理解术语当下的用途；
3. 忘记旧词或需要跨主题比较时，再查[基础概念与术语索引](00_foundations_and_glossary.md)；
4. 第一次学习 RAG 时，优先读[用 3 条资料从零理解 RAG](weeks_04_06/full_course/week_06/00_rag_from_zero.md)。

术语索引是查漏工具，不是需要从头背到尾的前置课程。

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

| 现在想弄懂什么 | 直接进入 | 忘记术语时查 |
| --- | --- | --- |
| 测试、fixture、mock、集成测试 | [第 4 周测试](weeks_04_06/week_04_testing.md) | [测试与工程索引](00_foundations_and_glossary.md#五测试工程与可靠性) |
| Docker、镜像、容器、CI | [第 5 周工程化](weeks_04_06/week_05_engineering.md) | [测试与工程索引](00_foundations_and_glossary.md#五测试工程与可靠性) |
| RAG、chunk、embedding、BM25 | [RAG 从零主课](weeks_04_06/full_course/week_06/00_rag_from_zero.md) | [RAG 索引](00_foundations_and_glossary.md#三rag-与检索基础) |
| hybrid、RRF、Hit@K、MRR | [第 8 周检索优化](weeks_07_10/week_08_retrieval_optimization.md) | [检索与评估索引](00_foundations_and_glossary.md#四评估基础) |
| golden set、grader、rubric、baseline | [第 9 周评估](weeks_07_10/week_09_evaluation.md) | [Golden set 索引](00_foundations_and_glossary.md#二重点golden-set-到底是什么) |
| 引用、grounding、证据不足 | [第 7 周引用](weeks_07_10/week_07_citations_filtering.md) | [证据与回答索引](00_foundations_and_glossary.md#六证据回答与医疗安全) |
| state、checkpoint、幂等、重试 | [第 11-15 周](weeks_11_15/README.md) | [Agent 与可靠性索引](00_foundations_and_glossary.md#七agent运行观测与协议) |
| trace、metric、安全、MCP | [第 16-20 周](weeks_16_20/README.md) | [运行与协议索引](00_foundations_and_glossary.md#七agent运行观测与协议) |
| 打包、系统设计、发布 | [第 21-24 周总览](weeks_21_24/README.md) | 对应周次正文的就地解释 |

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
