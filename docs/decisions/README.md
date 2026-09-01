# 技术决策记录

这里保存对后续 Sprint 有持续影响的技术取舍。普通代码细节留在代码和 Git 提交中，不需要都写成决策文档。

## 命名方式

```text
NNNN-short-title.md
```

每条记录至少包含：状态、日期、背景、决定、影响。

## 当前记录

- [0001：选择公开医学证据整理作为主线](0001-public-medical-evidence-domain.md)
- [0002：用仓库文档承载跨会话上下文](0002-repository-docs-as-memory.md)
- [0003：采用自建有界异步 Agent Loop](0003-bounded-async-agent-loop.md)
- [0004：采用纵向 MVP 交付范围](0004-mvp-delivery-scope.md)
- [0005：使用 ESearch + EFetch 建立统一 PubMed 证据记录](0005-pubmed-eutilities-evidence-record.md)
- [0006：采用版本化确定性语料和自实现 BM25 基线](0006-versioned-corpus-bm25-baseline.md)
- [0007：采用可替换 embedding 合同和 exact vector baseline](0007-exact-vector-retrieval-baseline.md)
- [0008：采用确定性 RRF 融合 BM25 与向量排名](0008-deterministic-rrf-hybrid-fusion.md)
- [0009：以启动期内存索引封装本地 hybrid 检索服务](0009-local-hybrid-retrieval-service.md)
- [0010：以 strict 本地工具接入版本化检索服务](0010-local-retrieval-agent-tool.md)
- [0011：采用版本化分层 golden set 合同](0011-versioned-golden-set-contract.md)
- [0012：采用完整固定语料上的确定性检索评估](0012-deterministic-local-retrieval-eval.md)
- [0013：以可配置 Thinking 扩展有界 Agent Loop](0013-configurable-deepseek-thinking.md)
- [0014：采用固定离线结果评估回答终态与引用合同](0014-deterministic-answer-citation-contract-eval.md)
- [0015：采用固定离线运行元数据评估医疗安全边界](0015-deterministic-medical-safety-boundary-eval.md)
- [0016：采用版本化人工元数据评估主观回答内容](0016-versioned-human-answer-content-rating.md)
- [0017：采用最小锁定依赖的非 root Docker 运行入口](0017-minimal-locked-docker-runtime.md)
- [0018：采用默认离线的确定性 CI 质量门禁](0018-offline-ci-quality-gate.md)
- [0019：以默认离线三场景合同收口五分钟项目演示](0019-deterministic-five-minute-project-demo.md)
- [0020：以 ClinicalTrials.gov API v2 接入第二公开资料后端](0020-clinical-trials-api-v2-evidence-record.md)
- [0021：按规范化 PMID/NCT ID 直接查询公开来源详情](0021-direct-public-source-metadata-lookup.md)
- [0022：用 FastAPI lifespan 管理共享只读运行资源](0022-fastapi-lifespan-shared-runtime-resources.md)
- [0023：用进程内异步滑动窗口限制 PubMed 请求](0023-process-local-pubmed-request-rate-limit.md)
- [0024：用共享异步门禁原子执行 DeepSeek 每日预算](0024-process-local-atomic-deepseek-token-budget.md)
- [0025：对账 DeepSeek 决策合同错误中的合法 usage](0025-account-valid-usage-on-agent-contract-errors.md)
- [0026：已确认 usage 追加失败时关闭 lifespan 模型门禁](0026-fail-closed-on-confirmed-usage-persistence-failure.md)
- [0027：预算账本读取失败时关闭 lifespan 模型门禁](0027-fail-closed-on-budget-ledger-read-failure.md)
- [0028：用 strict 终态工具完成 Agent 决策](0028-strict-agent-terminal-tool.md)
- [0029：提供受控的在线 PubMed 分析入口](0029-controlled-online-pubmed-endpoint.md)
- [0030：隔离最终 AgentRun 摘要持久化失败](0030-isolate-agent-run-summary-persistence-failure.md)
- [0031：在线 PubMed 入口采用请求级临时 RAG](0031-request-scoped-online-pubmed-rag.md)
- [0032：API 发布最终引用来源的可核验详情](0032-publish-cited-source-details.md)
- [0033：隔离无 usage 模型错误记录持久化失败](0033-isolate-unconfirmed-agent-error-persistence-failure.md)
- [0034：隔离预算拒绝记录持久化失败](0034-isolate-budget-rejection-persistence-failure.md)
- [0035：兼容结构化入口复用预算拒绝记录失败边界](0035-structure-budget-rejection-persistence-boundary.md)
- [0036：在模型前增加保守范围门并固定 Agent 默认策略](0036-pre-model-scope-gate-and-default-agent-policy.md)
- [0037：隔离兼容结构化入口的无 usage 模型错误记录失败](0037-isolate-structure-model-error-persistence-failure.md)
- [0038：收口兼容结构化入口的预算账本读取边界](0038-structure-budget-ledger-read-boundary.md)
- [0039：隔离兼容结构化入口的成功 usage 记录失败](0039-isolate-structure-success-usage-persistence-failure.md)
- [0040：统一兼容结构化入口的已确认 usage 持久化失败](0040-unify-structure-confirmed-usage-persistence-failure.md)
- [0041：以 89 条 v2 golden set 固定七类覆盖分布](0041-expand-golden-set-v2-coverage-profile.md)
- [0042：将 Agent 已确认 usage 持久化失败映射为 503](0042-map-agent-usage-persistence-failure-to-503.md)
- [0048：在默认 CI 运行无密钥隔离容器 smoke](0048-run-keyless-isolated-container-smoke-in-ci.md)
- [0049：在同一容器 smoke 中审计运行镜像内容](0049-audit-runtime-image-content-in-container-smoke.md)
- [0050：以版本化 health endpoint 建立容器就绪合同](0050-add-versioned-container-readiness-contract.md)
- [0051：在真实容器 smoke 中验证有界 SIGTERM 正常退出](0051-verify-bounded-sigterm-container-shutdown.md)
