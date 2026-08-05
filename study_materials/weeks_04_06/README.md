# 第 4-6 周集中学习资料

整理日期：2026-07-30

第一次接触测试、Docker 或 RAG 时，先读上一级的[基础概念与术语手册](../00_foundations_and_glossary.md)，再进入
周次课程。这里默认读者已经能用白话解释常见基础名词。

这套资料分成两层：

- 本目录的三份周总结是快速复习卡，帮助先建立知识地图；
- [完整版课程](full_course/README.md)包含原理讲解、当前代码导读、带注释示例、动手实验、参考答案、排错与口述复盘。

资料不代表对应 Sprint 已完成，也不会提前向主项目接入代码。

## 三周主线

```text
第 4 周：测试与故障回放
  保证 Agent Loop 的正常、异常和安全路径可以稳定复现
        ↓
第 5 周：Docker、CI 与 v0.1 工程化收口
  保证同一套检查能在新机器和自动化环境重复执行
        ↓
第 6 周：RAG 检索基础
  把公开医学资料变成可追踪、可重建、可比较的检索证据
```

| 周次 | 核心问题 | 最小产物 | 暂时不要做 |
| --- | --- | --- | --- |
| 第 4 周 | 如何证明 API 与 Agent Loop 遇到失败也能安全收敛？ | fixture、依赖覆盖、mock、异常 trace 回放、smoke test | Docker、向量库、新 Agent 框架 |
| 第 5 周 | 如何让项目离开本机后仍能一键构建和回归？ | Dockerfile、CI、配置/日志说明、5 分钟演示、v0.1 | RAG、工作流框架、部署平台 |
| 第 6 周 | 如何把公开资料变成稳定、可追溯的检索证据？ | EvidenceRecord、EvidenceChunk、BM25、embedding 合同与 exact dense | 先上 pgvector、复杂 rerank、大型框架 |

## 推荐阅读顺序

1. 先打开[完整版课程总入口](full_course/README.md)；
2. 每学完一周，用[第 4 周](week_04_testing.md)、[第 5 周](week_05_engineering.md)和
   [第 6 周](week_06_rag_indexing.md)总结快速复习；
3. 按[12 天集中学习计划](study_plan_12_days.md)安排每日进度。

## 最短学习法

每学一个主题只做四件事：

1. 用 20-30 分钟读本资料中的“必须懂”与官方资料；
2. 用仓库现有代码指出输入、边界、输出和失败点；
3. 完成一个最小练习或写出伪代码，不立刻搭大框架；
4. 不看笔记回答该周的自测题，并记录还讲不清的地方。

学习顺序不要倒置。没有第 4 周的可回放测试，第 5 周 CI 只能自动重复不可靠的检查；没有第 5 周的可复现
环境，第 6 周的向量模型和数据库实验很容易变成“只在自己机器上跑过一次”。

## 与当前仓库的关系

- 当前项目已切换为纵向 MVP 交付，周次资料只作为知识地图。
- 第 4 周内容可用于复盘 `tests/test_api.py`、Agent Loop 集成测试和失败 trace。
- 第 5 周内容用于后续工程化收口，不决定当前项目顺序。
- 第 6 周应紧贴正式 `EvidenceRecord -> EvidenceChunk -> BM25 -> exact dense` 数据流学习。
- 所有资料只使用公开、明确授权或自行编写的模拟内容，并保留来源。
- 资料中的命令默认在仓库根目录执行；真实外部调用、模型下载和 Docker 镜像下载会消耗网络或磁盘，
  到对应实验时再执行。

## 三周结束后应该能讲清楚

- fixture、mock、monkeypatch 和 FastAPI dependency override 各解决什么问题；
- 单元测试、API 集成测试、smoke test 和异常 trace 回放如何分工；
- `uv.lock`、Docker image 和 CI 各自保证哪一层可复现性；
- `EvidenceRecord`、`EvidenceChunk`、BM25、embedding、cosine 和 top-k 如何串成最小检索链；
- 为什么小数据集先做 exact search 和 BM25 baseline，而不是先调 HNSW；
- 如何保证公开医学资料的来源、许可、安全边界和重建过程可追踪。
