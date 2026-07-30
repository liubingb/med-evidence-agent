# 第 4-6 周完整版课程

这部分是可以直接照着学的完整版教材。上一级目录中的三份 `week_0x_*.md` 是复习提纲，本目录负责把概念讲透，
带着阅读现有代码，并提供实验和参考答案。

## 课程结构

### 第 4 周：测试一个有状态、会调用工具的 Agent

1. [测试原理课](week_04/01_testing_theory.md)
2. [现有仓库代码导读](week_04/02_repository_walkthrough.md)
3. [动手实验](week_04/03_labs.md)
4. [答案、排错与面试表达](week_04/04_answers_and_interview.md)

### 第 5 周：把项目变成可交付的 v0.1

1. [Docker 与可复现构建原理](week_05/01_docker_reproducibility.md)
2. [CI、配置、日志与 README](week_05/02_ci_operations.md)
3. [带注释的工程化示例](week_05/03_annotated_examples.md)
4. [实验、答案与面试表达](week_05/04_labs_answers_interview.md)

### 第 6 周：从公开资料到可评估检索

1. [RAG 与数据工程基础](week_06/01_rag_data_foundations.md)
2. [chunk、embedding 与相似度](week_06/02_chunk_embedding_similarity.md)
3. [pgvector、BM25 与检索评估](week_06/03_pgvector_bm25_evaluation.md)
4. [完整实验、答案与面试表达](week_06/04_labs_answers_interview.md)

## 怎么使用

每周建议按下面的循环学习：

```text
原理课
  -> 不看答案做“停下来想一想”
  -> 跟着代码导读定位仓库文件
  -> 手写或运行最小实验
  -> 对照答案找认知差距
  -> 用面试题口述本周能力
```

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

这些是预习教材，不改变项目真实进度。当前仍先完成第 3 周提炼评审；到对应周时再把教材中的实验转成正式代码、
测试和 Git 提交。

