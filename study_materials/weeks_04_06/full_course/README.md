# 第 4-6 周完整版课程

这部分是可以直接照着学的完整版教材。上一级目录中的三份 `week_0x_*.md` 是复习提纲，本目录负责把概念讲透，
带着阅读现有代码，并提供实验和参考答案。

课程正文会在关键术语第一次使用时就地解释。忘记前置概念时，可回到
[`study_materials` 基础概念与术语索引](../../00_foundations_and_glossary.md)快速查询，不需要先背术语表再继续课程。

## 课程结构

### 第 4 周：测试一个有状态、会调用工具的 Agent

1. [测试原理课](week_04/01_testing_theory.md)
2. [现有仓库代码导读](week_04/02_repository_walkthrough.md)
3. [动手实验](week_04/03_labs.md)
4. [答案、排错与口述复盘](week_04/04_answers_and_review.md)

### 第 5 周：把项目变成可交付的 v0.1

1. [Docker 与可复现构建原理](week_05/01_docker_reproducibility.md)
2. [CI、配置、日志与 README](week_05/02_ci_operations.md)
3. [带注释的工程化示例](week_05/03_annotated_examples.md)
4. [实验、答案与口述复盘](week_05/04_labs_answers_review.md)

### 第 6 周：从公开资料到可评估检索

1. [主课：用 3 条资料从零理解 RAG](week_06/00_rag_from_zero.md)
2. [RAG 数据合同、版本与重建](week_06/01_rag_data_foundations.md)
3. [chunk、embedding 与相似度](week_06/02_chunk_embedding_similarity.md)
4. [pgvector、BM25 与检索评估进阶](week_06/03_pgvector_bm25_evaluation.md)
5. [完整实验与答案](week_06/04_labs_answers_review.md)
6. [本周统一思考题与口述复盘](week_06/05_weekly_thinking_review.md)

## 怎么使用

每周建议按下面的循环学习：

```text
原理课
  -> 跟着代码导读定位仓库文件
  -> 手写或运行最小实验
  -> 一周结束时集中回答周级思考题
  -> 对照参考答案和原文定位找认知差距
  -> 用 60 秒模板口述本周能力
```

第 6 周的思考题按周集中维护，不再散落在每个章节；后续整理其他周时也沿用这一结构。

不要只复制示例。每一段示例都要能回答：

1. 输入是什么？
2. 输出或副作用是什么？
3. 哪个失败边界由谁处理？
4. 测试如何证明它真的发生了？
5. 哪些信息绝对不能进入日志或测试快照？

## 学完后的产出

| 周次 | 能力证明 | 不是能力证明 |
| --- | --- | --- |
| 第 4 周 | 能设计失败矩阵，并证明 timeout、重复调用和最大步数安全收敛 | “pytest 是绿色的” |
| 第 5 周 | 新环境和 CI 用锁定依赖完成同一套检查，镜像不含密钥 | “我会写 Dockerfile” |
| 第 6 周 | 索引可重建，dense 与 BM25 有固定查询和人工标签对比 | “向量库能返回五条结果” |

## 当前进度提醒

这些教材不决定项目开发顺序。当前正式项目已经完成 `EvidenceRecord`、确定性 chunk、可重建语料和 BM25 baseline，
正在执行 `MVP-RAG-002`：embedding 合同与本地 exact dense retrieval。项目顺序以
`docs/project-status.md` 和 `.local/20-day-study-plan.md` 为准。
