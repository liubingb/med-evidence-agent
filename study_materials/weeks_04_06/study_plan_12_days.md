# 12 天集中学习计划

适合每天投入 2-3 小时。目标是先能讲清楚和做出最小验证，不把三周正式验收压缩成“看过文档”。

## 每天固定节奏

```text
25 分钟：阅读当天讲义和官方资料
45 分钟：在现有仓库中定位对应代码与调用链
60 分钟：完成一个最小练习或测试设计
20 分钟：不看资料回答自测题
10 分钟：记录卡点和次日第一步
```

## Day 1-4：第 4 周测试

### Day 1：测试分层与 fixture

- 阅读[测试原理课](full_course/week_04/01_testing_theory.md)前六节；
- 阅读 `tests/test_api.py`、`tests/test_agent_loop.py`；
- 画出一个 API 测试从 request 到 stub analyzer 的路径；
- 写出要提炼的 fixture 清单，不急着改代码。

完成标志：能解释为什么测试默认不访问真实模型。

### Day 2：mock、monkeypatch、依赖覆盖

- 阅读[仓库代码导读](full_course/week_04/02_repository_walkthrough.md)；
- 区分三者的使用场景；
- 找出当前 `app.dependency_overrides` 的创建和清理位置；
- 设计“即使断言失败也会清理 override”的 fixture；
- 设计缺少环境变量和上游 timeout 两个测试。

完成标志：能准确说出应该 patch 哪个导入位置。

### Day 3：Agent Loop 异常矩阵

- 阅读[第 4 周动手实验](full_course/week_04/03_labs.md)；
- 阅读 `tests/test_agent_loop_errors.py`；
- 把非法参数、未知工具、timeout、重复和最大步数整理成表；
- 为每个场景写出执行次数、终态、消息顺序和日志断言；
- 检查 timeout 是否证明 handler 被取消。

完成标志：异常测试不只检查“抛了错误”。

### Day 4：trace 回放与 15 条用例

- 完成[第 4 周答案与口述复盘](full_course/week_04/04_answers_and_review.md)；
- 设计不含敏感正文的 trace case；
- 完成 8 个正例 + 7 个异常/安全用例清单；
- 运行当前 `uv run pytest`，观察测试命名和输出；
- 口述第 4 周完整验收。

完成标志：能从一条失败 trace 还原 Fake Model、工具结果和预期终态。

## Day 5-8：第 5 周工程化

### Day 5：Docker 基础

- 阅读[Docker 与可复现构建](full_course/week_05/01_docker_reproducibility.md)；
- 阅读 image、container、layer、build context；
- 给本仓库列 `.dockerignore`；
- 画出依赖层和源码层的缓存关系；
- 不放密钥，写出运行时注入配置的方式。

完成标志：能解释为什么 `.gitignore` 不能代替 `.dockerignore`。

### Day 6：uv + Docker

- 阅读[带注释的工程化示例](full_course/week_05/03_annotated_examples.md)；
- 阅读 uv Docker 官方指南；
- 根据 `pyproject.toml` 和 `uv.lock` 写 Dockerfile 伪代码；
- 标出 `uv sync --locked`、非 root 用户和 exec-form CMD；
- 列出构建、运行、health/smoke 三条命令的预期。

完成标志：能解释 lockfile 与 image 的不同职责。

### Day 7：CI

- 阅读[CI、配置、日志与 README](full_course/week_05/02_ci_operations.md)；
- 阅读 uv GitHub Actions 官方指南；
- 画出 checkout -> sync -> lint -> format -> test -> build；
- 写出最小权限和不注入生产密钥的规则；
- 比较本地 `make check` 与 CI 是否一致。

完成标志：删除 cache 后 CI 仍应正确，只是可能更慢。

### Day 8：v0.1 演示

- 完成[第 5 周实验与答案](full_course/week_05/04_labs_answers_review.md)；
- 按 5 分钟结构口述一次；
- 准备一个正常场景和一个 timeout/拒绝场景；
- 用 README 检查全新环境能否理解启动方式；
- 完成 v0.1 收口清单，不把未实现能力说成已完成。

完成标志：5 分钟内能讲清架构、证据、失败边界和限制。

## Day 9-12：第 6 周 RAG

### Day 9：用 3 条资料走通 RAG

- 阅读[用 3 条资料从零理解 RAG](full_course/week_06/00_rag_from_zero.md)；
- 分清 retrieval、augmentation 和 generation，本阶段只实现 retrieval；
- 画出 `EvidenceRecord -> EvidenceChunk -> JSONL -> retriever -> top-k`；
- 用 3 条模拟公开资料解释清洗、切分和来源追溯；
- 阅读[RAG 数据合同、版本与重建](full_course/week_06/01_rag_data_foundations.md)作为进阶。

完成标志：不看笔记也能用一条资料讲清 RAG 输入、输出和可追溯字段。

### Day 10：embedding 与 exact dense

- 阅读[chunk、embedding 与相似度](full_course/week_06/02_chunk_embedding_similarity.md)；
- 理解 embedding provider 合同、向量维度和归一化；
- 手算两个二维向量的 cosine similarity；
- 用确定性 Fake provider 设计两个相似句和一个不相似句的 smoke test；
- 对 3 个 chunk 执行 exact top-k，并验证分数降序和稳定 tie-break。

完成标志：能解释 embedding 是表示，不是事实或答案，并能说清 exact search 为什么适合当前小语料。

### Day 11：BM25 与 dense 对比

- 阅读[pgvector、BM25 与检索评估进阶](full_course/week_06/03_pgvector_bm25_evaluation.md)，先读 BM25 和评估部分；
- 准备精确术语、同义表达、中英文三类查询；
- 对同一份固定语料比较 BM25 与 dense 的 top-k；
- 记录命中、漏检、排序差异和原因；
- 把 pgvector/HNSW/IVFFlat 当作规模增长后的延伸知识，不作为当前实现目标。

完成标志：能举例解释 BM25 和 dense 各自擅长什么，并且不会在小数据集上先调 ANN 参数。

### Day 12：实现练习与复盘

- 完成[第 6 周完整实验与答案](full_course/week_06/04_labs_answers_review.md)；
- 补齐空输入、维度不匹配、非有限向量、非法 `top_k` 等错误测试；
- 确认检索结果保留 `chunk_id`、`source_id`、原文和分数；
- 统一完成[第 6 周思考题与口述复盘](full_course/week_06/05_weekly_thinking_review.md)；
- 口述 `EvidenceRecord -> clean -> chunk -> JSONL -> BM25/dense -> top-k`；
- 明确 hybrid、Agent 接入和 pgvector 都属于后续任务。

完成标志：能从输入合同讲到失败边界，并解释 dense 和 BM25 为什么是互补 baseline。

## 冲刺后的正确接续

冲刺完成不等于第 4-6 周已验收。回到仓库时仍按真实进度执行：

这份 12 天计划现在只作为历史学习地图，不决定主项目开发顺序。回到仓库时，以
[`docs/project-status.md`](../../docs/project-status.md) 和私有的 `.local/20-day-study-plan.md` 为准：

1. 新能力直接进入 `src/med_evidence_agent/` 和 `tests/`；
2. 当前先完成 embedding 合同与本地 exact dense retrieval；
3. 然后再公平比较 BM25 与 dense，评估 hybrid/RRF；
4. 不在 `exercises/` 或 `labs/` 新建第二套实现；
5. pgvector/ANN 只有在语料规模和延迟数据证明需要时再引入。
