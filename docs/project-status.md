# 项目状态

最后更新：2026-07-30

这份文件是新会话快速接续项目的入口，只记录当前状态、近期结论和下一步，不保存长篇学习笔记。

## 当前阶段

- 24 周计划：第 1 阶段，Sprint 02。
- 当前周：第 3 周 Day 1-2 离线 Agent Loop 与流式聚合实验已完成。
- 主项目：`med-evidence-agent`。
- 当前目标：对 Day 1-2 产物执行第 3 周主项目提炼评审，再把可复用能力接入 `analyze -> tool -> observe -> clarify/refuse -> answer`。
- 实验状态：第 1、2 周已完成；第 3 周成功、重复、最大步数、非法参数、未知工具、timeout 与独立流式聚合均已离线验收。
- 主项目提炼评审：第 1、2 周已完成；第 3 周 Day 1-2 代码暂留 `labs/sprint_02/`，Day 3 开始前执行迁入/保留/废弃分类。
- 本周验收：七类 Loop/流式场景均不访问网络；错误 observation 不含参数正文；timeout 任务被取消；全量 85 passed。

## 第 1 周收口结果

- [x] 阅读 DeepSeek First API Call、JSON Output、Token usage 和错误码。
- [x] 完成一次真实 API 调用并记录 request ID、延迟和 usage。
- [x] 完成预算保护和错误 Key 人工验收。
- [x] 建立复用主项目能力的最小 FastAPI `POST /analyze` 接口。
- [x] 验证 5 个公开医学主题都能通过结构化解析。
- [x] 对本周当前产物完成“迁入主项目 / 保留样例 / 废弃重做”分类。
- [x] 将配置、Client、数据模型、错误类型和运行记录能力提炼到 `src/med_evidence_agent/`。
- [x] 让实验脚本调用主项目模块，并完成相应主项目测试。
- [x] 更新 Sprint README、项目状态并形成第 1 周 Git 提交。

第 1 周只有以上门槛全部关闭后才能进入第 2 周；如果某项不迁入主项目，必须在 Sprint README 记录原因。

## 已完成

- 建立 Python 3.12、`uv`、`src/`、`tests/`、`exercises/`、`labs/` 和主项目目录。
- 配置 DeepSeek API；密钥保存在被 Git 忽略的 `.env` 中。
- `labs/sprint_01/first_api_call.py` 已能调用模型并要求返回公开医学检索主题的 JSON。
- 已使用 Pydantic `EvidenceQuery` 校验 DeepSeek 输出，并生成可重复构建的 JSON Schema。
- 已将 HTTP 状态码、DeepSeek 业务错误码、本地响应错误码和超时秒数统一为安全日志字段。
- 已增加离线 Schema Demo 和错误处理 Demo，不调用真实 API 即可练习 429、超时和非法 JSON。
- 配置、Client、模型、错误和记录器已提炼到主项目，真实实验不再重复核心实现。
- 新增应用服务统一执行预算检查、DeepSeek 调用与安全记录；UTC 当日成功 Token 达到预算时不发起外部请求。
- 已建立最小 FastAPI `POST /analyze`，使用明确的 Pydantic 请求/响应模型，并安全映射预算、超时和上游错误。
- 已使用故意伪造的 API Key 完成一次真实 401 验收；运行账本不含该 Key，也不持久化上游错误消息。
- 已通过真实 FastAPI `/analyze` 验证 5 个固定公开医学主题，5/5 成功，共消耗 3060 Token。
- `validate_public_topics.py` 作为可重复验收的学习样例保留，不迁入主项目业务包。
- 默认每日 Token 预算已从 10000 提升为 50000，仍可通过 `DEEPSEEK_DAILY_TOKEN_BUDGET` 覆盖。
- 已删除不再使用且与当前 `src/med_evidence_agent/` 架构重复的 `projects/` 占位目录。
- 新增 mock 测试覆盖成功、HTTP 错误、超时、空输出、非法 JSON、Schema 不匹配、预算拦截和 FastAPI；第 1 周收口时为 25 passed。
- 已记录 request ID、延迟、模型和 Token `usage` 到本地 `runs.jsonl`。
- 已成功完成至少 1 次真实 API 调用。
- 已读完 DeepSeek First API Call、JSON Output、Token usage 和错误码，并将总结写入 [DeepSeek 主题笔记](learning-log/2026-07/2026-07-15-deepseek-api.md)。
- 已将 Pydantic v2 第 1 周所需核心知识整理进 [Pydantic 主题笔记](learning-log/2026-07/2026-07-15-pydantic-v2.md)，并完成代码接入和测试。
- 已补齐 [10 组 Python 单项练习](../exercises/README.md)：语法、容器、函数、OOP、异常/JSON、asyncio、HTTPX、Pydantic、FastAPI 和 pytest；这些是可选学习材料，不代表本人已完成练习验收。
- 已建立公开医学资料与医疗输出的安全边界。
- 已建立 `AGENTS.md`、当前架构、项目状态和技术决策记录，用于跨会话接续开发。
- 已将完整 24 周执行摘要写入 `docs/roadmap.md`，新会话无需依赖 Word 或旧聊天即可了解后续路线。
- 已将 DeepSeek Tool Calls、strict mode、`tool_choice`、参数校验与安全执行边界整理进 [第 2 周主题笔记](learning-log/2026-07/2026-07-20-deepseek-tool-calls.md)。
- 已实现 `search_pubmed` strict 工具定义、指定函数请求体和 `SearchPubMedArgs` 本地校验；离线 CLI 不发送请求，非法 JSON、空查询、越界数量、缺字段和额外字段均被拒绝。
- 已实现只注册一个模拟 `search_pubmed` 的异步白名单注册表；合法参数正确分发，非法参数不执行 handler，未知工具在参数解析前被拒绝。
- 已增加 `search_trials`、`get_source_metadata` 离线合同和模拟 handler，并完成 `tool_choice="auto"` 请求结构与首个 `tool_calls` 响应解析。
- 已为所有注册工具增加可配置超时，慢 handler 返回稳定 `tool_timeout` 并被取消。
- 六场景离线 CLI 验收通过；选择来源明确标记为固定模拟模型响应，不冒充真实模型准确率。
- 已通过 DeepSeek Beta 完成两次真实单轮 Tool Call：指定函数消耗 446 Token，`auto` 消耗 706 Token，均执行本地模拟 `search_pubmed` 后停止。
- 已确认 thinking mode 不支持指定函数 `tool_choice`，单轮确定性验收显式关闭 thinking；真实 Tool Call 的可选 `index` 字段已进入响应合同。
- Tool Call 账本只记录 request ID、延迟、usage 和工具名，不记录 arguments、Prompt、密钥或工具结果正文。
- 已新增 [第二周代码总结与调用链路](learning-log/2026-07/2026-07-23-week-02-code-summary.md)，集中说明文件职责、阅读顺序、注册/执行区别和真实单轮链路。
- 当前仓库检查通过：Ruff 与格式无问题，`uv run pytest` 为 85 passed。
- 已创建不含 `.env` 和运行日志的首次 Git 基线提交。
- 已完成 [第 3 周知识地图与学习讲义](learning-log/2026-07/2026-07-26-week-03-agent-loop-theory.md)，按学习顺序整理多轮 Tool Calls、流式输出、asyncio、Agent Loop、超时、日志和测试；Day 1 代码实验已完成，15 条集成验收未开始。
- 已建立 `labs/sprint_02/`，完成 Day 1 脚本化 Fake Model、有界异步 Loop、`role=tool` 消息回传、规范化重复指纹，以及成功/重复/最大步数自动测试。
- 已完成 Day 2：非法参数、未知工具和 timeout 安全 observation、handler 取消、step 脱敏日志，以及独立 SSE chunk/delta 聚合和稳定流协议错误。
- 已建立 [第 4-6 周集中学习资料](../study_materials/weeks_04_06/README.md)，包含快速复习卡、12 天预习计划和
  [12 章完整版课程](../study_materials/weeks_04_06/full_course/README.md)，覆盖原理、仓库导读、带注释示例、
  动手实验、答案、排错与面试表达；这不代表对应周代码或验收已完成。
- 已完成 [第 6-10 周 RAG 与评估资料学习总结](learning-log/2026-07/2026-07-30-weeks-06-10-rag-eval-summary.md)，并建立[第 7-10 周详细讲义](../study_materials/weeks_07_10/README.md)，覆盖引用与服务端过滤、query rewrite/hybrid/rerank、Hit@K/MRR/P95、golden set、数据质量和失败复现；这不代表对应周代码或验收已完成。
- 已完成 [第 11-15 周状态持久化与可靠性资料学习总结](learning-log/2026-07/2026-07-30-weeks-11-15-state-reliability-summary.md)，并建立[第 11-15 周详细讲义](../study_materials/weeks_11_15/README.md)，覆盖 LangGraph state/graph、checkpoint/interrupt、人工审批、幂等/重试/取消、Agents SDK + DeepSeek 兼容性比较和 v0.3 故障注入；这不代表对应周代码或验收已完成。
- 已完成 [第 16-20 周生产化、评估、安全与 MCP 资料学习总结](learning-log/2026-07/2026-07-30-weeks-16-20-production-mcp-summary.md)，并建立[第 16-20 周详细讲义](../study_materials/weeks_16_20/README.md)，覆盖分层 eval/CI 门禁、OpenTelemetry 脱敏 trace、prompt injection/SSRF/MCP 威胁、Python MCP Server 和 v0.4 生产化收口；这不代表对应周代码或验收已完成。
- 已完成 [第 21-24 周作品集、部署与面试表达资料学习总结](learning-log/2026-07/2026-07-30-weeks-21-24-portfolio-release-summary.md)，并建立[第 21-24 周详细讲义](../study_materials/weeks_21_24/README.md)，覆盖作品集 README、10 分钟空环境复现、唯一配套工具打包、20 题 Q&A、系统设计、5 分钟演示和 v1.0 发布清单；这不代表对应周代码、部署、面试或发布验收已完成。
- 已完成 [AI Agent 面试可用性审计](learning-log/2026-07/2026-07-30-ai-agent-interview-review.md)，并在根 [README](../README.md) 增加统一入口；[面试专稿](../study_materials/interview/README.md)包含面向 8 年后端候选人的职业叙事、当前实现证据地图、36 个完整问答、代码题、系统设计、AI/生产 STAR、简历表达和 7 天冲刺；其中 RAG、LangGraph、eval、trace、MCP 与部署内容仍明确标记为学习/设计，不代表已经实现。

## 尚未完成

- 真实公开资料 API 访问未实现；当前三个 handler 都是明确标记的学习期模拟工具。
- 第 3 周各知识模块的“掌握标准”尚未逐项学习和验收。
- 第 3 周主项目提炼、真实异步模型 Client、`analyze` Agent Loop 接入和 15 条集成用例尚未实现。

## 下一次会话建议

唯一下一步：先对 Day 1-2 产物执行第 3 周主项目提炼评审，明确哪些合同、Loop 控制、错误 observation 和 step 日志迁入 `src/`，哪些 CLI、Fake Model 与固定 SSE 保留为学习样例；评审完成前不直接复制代码。

## 已知风险与阻塞

- `runs.jsonl` 只适合作为本地学习期调用账本，不是正式可观测性系统。
- 当前预算按 UTC 日期和已完成调用的实际 `usage` 统计；并发请求可能竞态，且预算下方的最后一次调用可能使实际值超过上限，正式系统需要原子预留。
- 默认预算提高到 50000 后，单日潜在用量也随之提高；需要时通过环境变量主动调低。
- HTTP 200 但本地响应解析失败时也可能消耗 Token；当前账本只累计成功记录中的 usage，可能低估真实消耗。

## 更新规则

- 每次编码会话结束时更新本文件。
- 每周结束前必须同时更新“当前周、实验状态、主项目提炼评审、本周验收和唯一下一步”。
- 主项目提炼评审即使结论为“不迁入”，也必须记录原因，不能留空。
- 详细学习过程写入 `docs/learning-log/YYYY-MM/YYYY-MM-DD-topic.md`；本文件不重复保存长篇笔记。
- 只保留当前有效状态；已过时的详细过程移入 Sprint README、学习日志或 Git 历史。
- 不在本文件中记录 API Key、患者信息、公司资料或大段模型输出。
