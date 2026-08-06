# 0029：提供受控的在线 PubMed 分析入口

- 状态：已接受；直接返回 5 条记录的实现细节已被 [0031](0031-request-scoped-online-pubmed-rag.md) 替代
- 日期：2026-08-06

## 背景

通用 `POST /analyze` 允许模型在本地检索、PubMed、ClinicalTrials.gov 和来源详情之间自主选择。该设计适合
展示有界 Agent 控制，但模型可能连续选择两个资料工具后，在第三次也是最后一次决策中继续请求工具，最终安全
进入 `max_steps_exceeded`。现场演示需要一条明确只访问在线公开资料、成本和控制流可预期的路径，同时不能
放宽来源校验、增加无限轮次或复制 PubMed 客户端实现。

## 决定

- 新增 `POST /analyze/online`，请求继续使用现有 `AnalyzeRequest`，响应继续使用 `AgentAnalysisResult`；
- 新增 `online_pubmed` 模型策略：无 observation 时只声明并指定 `search_pubmed`，收到 observation 后只声明并
  指定 strict `finalize_analysis`；该策略显式关闭 Thinking，因为 DeepSeek Thinking 不支持指定函数
  `tool_choice`；
- 为在线入口建立只注册 `search_pubmed` 的共享只读注册表，模型协议和执行白名单两层都不暴露本地检索、
  ClinicalTrials.gov 或来源详情工具；
- 在线 PubMed strict Schema 把单次结果限制为最多 5 条；执行端继续复用现有参数模型、PubMed client、每进程
  FIFO 限速和稳定错误映射；
- 在线 Analyzer 最多执行两次模型决策和一次资料工具；所有发布 PMID 仍必须来自本次可信 observation；
- 自动测试默认断网，使用 `MockTransport`/Fake 覆盖两轮 payload、注册表隔离和 API 响应；另以显式真实 HTTP
  请求完成 DeepSeek + PubMed 验收。

## 影响

- 演示调用固定为“生成 PubMed 查询 → 在线检索 → 结构化回答”，不会因模型探索其他工具耗尽三轮上限；
- 新入口继续产生 DeepSeek Token 费用和 NCBI 公开请求，共享现有每日预算与限速，不提供自动重试或预算绕过；
- 关闭 Thinking 是该受控路径的有意成本与兼容性取舍，不改变通用 `/analyze` 的默认 Thinking 配置；
- 该入口不是多源 Agent，也不会在 PubMed 空结果时回退本地语料；证据不足必须 `clarify/refuse`。
