# 12 天离职前冲刺计划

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

- 完成[第 4 周答案与面试表达](full_course/week_04/04_answers_and_interview.md)；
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

- 完成[第 5 周实验与答案](full_course/week_05/04_labs_answers_interview.md)；
- 按 5 分钟结构口述一次；
- 准备一个正常场景和一个 timeout/拒绝场景；
- 用 README 检查全新环境能否理解启动方式；
- 完成 v0.1 收口清单，不把未实现能力说成已完成。

完成标志：5 分钟内能讲清架构、证据、失败边界和限制。

## Day 9-12：第 6 周 RAG

### Day 9：数据与 chunk

- 阅读[RAG 与数据工程基础](full_course/week_06/01_rag_data_foundations.md)；
- 读最小 RAG 链和数据合同；
- 为 3 条模拟公开资料写 manifest 样例；
- 比较两组 chunk 参数；
- 说明每个 chunk 如何追溯到 source。

完成标志：删除索引后仍能从 manifest 重建。

### Day 10：BGE-M3 与向量

- 阅读[chunk、embedding 与相似度](full_course/week_06/02_chunk_embedding_similarity.md)；
- 阅读 BGE-M3 模型卡的 dense 用法；
- 理解 query/document 同模型、维度和归一化；
- 设计两个相似句和一个不相似句的 smoke test；
- 记录 CPU/Apple Silicon 下对 FP16 的谨慎点。

完成标志：能解释 embedding 是表示，不是事实或答案。

### Day 11：pgvector 与 exact search

- 阅读[pgvector、BM25 与检索评估](full_course/week_06/03_pgvector_bm25_evaluation.md)；
- 理解 vector 列、cosine distance、`ORDER BY ... LIMIT k`；
- 比较 exact、HNSW、IVFFlat；
- 为 10 篇资料选择 exact search 并写出理由；
- 设计维度不匹配和空向量错误测试。

完成标志：不会在小数据集上先调 ANN 参数。

### Day 12：BM25 与检索对比

- 完成[第 6 周完整实验与答案](full_course/week_06/04_labs_answers_interview.md)；
- 理解词频、稀有词和文档长度三个直觉；
- 准备精确术语、同义表达、中英文三类查询；
- 设计 dense vs BM25 top-5 对比表；
- 口述 loader -> chunk -> embed -> index -> retrieve -> rebuild。

完成标志：能解释 dense 和 BM25 为什么是互补 baseline。

## 冲刺后的正确接续

冲刺完成不等于第 4-6 周已验收。回到仓库时仍按真实进度执行：

1. 先完成第 3 周主项目提炼评审与接入；
2. 第 4 周把测试设计变成代码并完成 Sprint 02；
3. 第 5 周再新增 Docker/CI 并打 v0.1；
4. 第 6 周才把 RAG 实验写入新的 Sprint 目录；
5. 每周都执行主项目提炼评审、更新状态并形成提交。
