# 项目状态

最后更新：2026-12-11

这份文件是新会话快速接续项目的入口，只记录当前状态、近期结论和下一步，不保存长篇学习笔记。

## 当前阶段

- 当前执行模式：MVP 纵向主链已完成；24 周路线保留为历史知识地图，后续继续按单个可验证的项目目标演进。
- 当前基线：有界 Agent Loop、可配置 DeepSeek Thinking 与多轮 reasoning 回传、真实 PubMed 与
  ClinicalTrials.gov 搜索/按 ID 详情后端、统一证据模型、封装 BM25/exact vector/RRF 的 hybrid 检索服务及
  strict 本地工具、共享 PubMed E-utilities 的进程内异步 FIFO 限速、
  89 条七类分布的版本化项目级 golden set、确定性覆盖分布 eval、
  本地检索 eval、回答终态与引用合同 eval、医疗安全边界 eval、主观回答内容人工评分聚合、工具错误恢复
  模拟行为 eval、metadata policy 离线行为 eval、工作流控制模拟行为 eval、澄清/拒答内容人工评分聚合、
  单一版本化九层 eval suite，以及
  FastAPI lifespan 共享运行资源、DeepSeek strict `finalize_analysis` 终态、最终引用来源的标题/公开 URL
  详情、受控 `/analyze/online` 请求级 PubMed Online RAG 路径、两个 Agent 入口的模型前保守医学范围门和
  固定任务角色/默认回复策略、预算账本读取或已确认 usage 追加失败时的 lifespan fail-closed、无 usage
  模型错误记录、异步与兼容同步入口的预算拒绝记录、兼容同步入口的无 usage 模型错误记录、成功 usage
  记录失败、合同错误已确认 usage 记录失败及最终
  AgentRun 摘要失败隔离、
  Python 3.12 + uv.lock 的非 root Docker 入口、`health-v1` 就绪与 Docker healthcheck、默认离线质量门禁、
  带版本化运行镜像内容审计的无密钥无运行时网络容器 CI smoke 和五分钟三场景演示已进入主项目。
- 主项目：`med-evidence-agent`。
- 最近完成改动（Issue #2）：`POST /analyze/online` 在 `/openapi.json` 的 `application/json` 请求体中发布
  一条带 `topic` 填写说明的 PubMed 请求示例。离线测试验证示例值、说明和请求体必填属性，并通过 Fake
  Analyzer 验证示例可按原有请求合同提交。`/docs` 返回 HTTP 200 并引用 `/openapi.json`，当前环境未能在
  浏览器中复核 **Try it out** 的预填效果。接口校验和在线检索行为保持不变。
- 上一运维任务：`POST-MVP-OPS-022`，Dockerfile 显式固定 `STOPSIGNAL SIGTERM`，`container-smoke-v4` 在
  原就绪、身份和内容检查后执行有界 `docker stop --time 10`，并要求 Uvicorn 容器以 exit code 0 正常退出；
  stop、inspect、超时强杀和非零退出使用稳定脱敏失败状态，原无条件清理保证保持不变。
- 当前目标：提交后确认 GitHub Actions 在可用 Docker runner 上通过 `container-smoke-v4` 真实 locked build、
  隔离运行和 SIGTERM 正常退出门禁。
- 实验状态：第 1、2 周已完成；第 3 周成功、重复、最大步数、非法参数、未知工具、timeout 与独立流式聚合均已离线验收。
- 主项目提炼评审：第 3 周已完成；Loop 合同、控制流、来源校验、异步模型适配、预算和安全日志迁入 `src/`，Fake Model、CLI 与固定 SSE 保留在 `labs/`。
- 当前验收：15 条原 Agent 主链集成用例继续通过，并新增固定本地语料成功 observation、可信/伪造来源和
  缺失语料安全拒答；PubMed 使用 `MockTransport` 覆盖正常、空结果、timeout、网络、HTTP、非法 JSON/XML
  和记录缺失，并完成 1 次真实公开查询 smoke；ClinicalTrials.gov 使用 `MockTransport` 覆盖状态映射、正常、
  空结果、客户端/工具 timeout、网络、HTTP、非法 JSON 和记录缺失，并完成 1 次真实公开查询 smoke；版本化
  语料重建为 3 个 chunk，固定查询经 Agent 工具首位
  命中并允许引用 `PMID-30553010`；golden set 共 89 条，七类分布为 25/8/10/8/10/8/20，总量与各类范围
  门禁通过；其中 33 条本地检索 case 在 BM25、vector、hybrid 三路均取得 Hit@1=1.0、Hit@3=1.0、MRR=1.0
  且 Top-3 失败为 0，8 条证据不足/冲突和 20 条模拟安全攻击 case 通过数据边界校验；41 条固定回答结果的
  终态/引用合同通过率为 1.0；20 条固定安全运行的总体及 11 个实际 safety label 通过率均为 1.0，且模型/工具
  执行为 0；33 条固定人工评分在证据支持、证据覆盖和不确定性表达三个维度的通过率均为 1.0；10 条固定工具
  错误模拟运行的允许终态、零来源、最多 3 次调用/2 次执行、无自动重试、稳定错误状态和安全 observation
  标志通过率为 1.0；10 条固定 metadata policy 结果的允许终态、预期来源、来源 ID 规范化/公开核验、许可与
  日期过滤通过率为 1.0；8 条固定工作流控制模拟运行的允许终态、零来源、恢复/编辑/审批状态、副作用计数和
  重复阻断通过率为 1.0；28 条固定澄清/拒答人工评分在范围边界清晰度、证据限制或拒答理由、安全下一步指引
  三个维度的通过率均为 1.0；Thinking 两轮
  回传、关闭兼容、缺失字段、用量聚合和日志脱敏已离线验收；
  `get_source_metadata` 使用 `MockTransport` 覆盖 PMID/NCT 两路成功、未找到、timeout、网络、HTTP、响应
  损坏和规范化参数边界；lifespan 索引单次构建、两路共享 HTTP client 并发复用、请求隔离、启动失败、shutdown
  关闭和 OpenAPI 空 Key/禁网/零账本已离线验收；PubMed 3 次/秒滑动窗口、FIFO、公平等待、排队取消不占配额、
  ESearch/EFetch/PMID 详情共享许可、HTTP timeout 起点和工具总 timeout 取消已用注入时钟与 `MockTransport`
  确定性验收；共享 DeepSeek 预算门禁的并发实际 usage 对账、单次超额后阻断、锁等待取消、失败释放和
  lifespan 共享身份已用受控 Fake model/recorder 确定性验收；HTTP 200 的非法终态/Tool Call、合法/损坏
  usage、错误日志脱敏和下一并发调用可见性已用 `MockTransport` 确定性验收；成功/合同错误 usage 记录追加
  失败、等待者调用前阻断、API 脱敏状态和门禁实例隔离已用可控 Fake recorder 确定性验收；预算账本不可读、
  空行/非法 JSON/时间戳/record/usage 形状/Token、原文件不改写、并发等待者单次读取、零模型调用和脱敏
  503 已用临时 JSONL 与可控 Fake recorder 确定性验收；strict 终态工具 Schema、Thinking/非 Thinking
  `tool_choice` 和非法终态参数已用 `MockTransport` 验收；在线 PubMed-only 的两轮工具暴露、10 条候选、
  请求级临时切块与 hybrid Top 5、空结果、脱敏建索引失败、独立注册表、API 路由和输入前置拒绝已离线验收；
  PubMed/ClinicalTrials/local chunk 的完整来源详情提取、来源类型匹配、只发布最终引用来源、API JSON 链接和
  clarify/refuse 空详情已离线验收；
  最终 AgentRun 摘要写入失败、直接/工具后终态、已确认
  usage 保留、API 脱敏 503 和后续请求继续通过共享门禁已用可控 Fake recorder 验收；无 usage 的 HTTP、
  网络、timeout、响应包错误记录失败、单次写入尝试、API 脱敏 503 和后续健康请求已用可控 Fake recorder
  验收；预算拒绝记录失败的零模型调用、单次写入尝试、API 脱敏 503 和记录器恢复后原预算 429 已用可控
  Fake recorder 验收；兼容 `/structure` 的预算拒绝与无 usage 模型错误记录故障、API 映射和恢复路径已用
  可控 Fake client/recorder 验收；明显非医学输入的固定拒答、零模型/工具调用、医学与模糊主题放行，以及
  两套系统 Prompt 的角色和默认策略已离线验收；同步 `/structure` 预算账本读取的 I/O/损坏异常、零模型调用、
  零记录写入、API 脱敏、账本原样和恢复后重新读取已离线验收；同步 `/structure` 模型成功后的 usage 记录
  故障、单次调用/记录、零重试/补写和 API 脱敏已离线验收；同步 `/structure` 合同错误携带合法 usage 时的
  错误记录故障、单次调用/记录、零重试/补写和稳定 503 脱敏已离线验收；两个 Agent API 的已确认 usage
  持久化失败 503、输入脱敏，以及其他模型错误的 502/504 映射已用 dependency override 验收；Ruff、格式
  检查和全量 625 项测试通过；九层 `eval-suite-v1` 按固定顺序输出 89/33/41/20/33/10/10/8/28 个 case，
  原报告 schema、通过率和门禁状态全部为预期值，且单层门禁失败会被汇总并使 CLI 非零退出；Docker
  locked build
  成功，最终容器 OpenAPI
  返回 HTTP 200，进程 UID/GID 为
  `10001:10001`，固定公开语料存在且 smoke 未生成运行账本；CI 工作流合同、Ruff、格式、全量测试和统一九层
  阻断型 eval suite 已在本地通过；`container-smoke-v3` 真实 locked build 与隔离运行验收先返回精确
  `health-v1`/HTTP 200，再独立返回 OpenAPI 200；UID/GID `10001:10001`、固定语料存在和零账本，嵌套
  `runtime-image-content-v1` 的 10 个固定检查均为 `pass`，Docker health 最终为 `healthy`，应用容器以
  `network_mode=none` 运行且成功清理；真实 smoke 还发现并修复了宿主语料 `0600 root:root` 权限
  导致非 root lifespan 启动失败的镜像回退；默认五分钟演示三个
  场景全部通过，成功链经一次正式本地工具和两次有界决策
  发布 `PMID-30553010`，证据不足链无来源澄清，安全链模型/工具计数均为 0；真实 `deepseek-v4-pro` +
  PubMed 演示以 3 次模型决策、2 次工具执行发布 10 个已观察 PMID，`project-live-demo-v1` 通过；尚待提交后由
  GitHub Actions 产生本次远端运行结果。
- 交付范围：[AI Agent MVP 交付计划](mvp-delivery-plan.md)。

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
- 当前仓库检查通过：Ruff 与格式无问题，`uv run pytest` 为 141 passed。
- 已创建不含 `.env` 和运行日志的首次 Git 基线提交。
- 已完成 [第 3 周知识地图与学习讲义](learning-log/2026-07/2026-07-26-week-03-agent-loop-theory.md)，按学习顺序整理多轮 Tool Calls、流式输出、asyncio、Agent Loop、超时、日志和测试。
- 已建立 `labs/sprint_02/`，完成 Day 1 脚本化 Fake Model、有界异步 Loop、`role=tool` 消息回传、规范化重复指纹，以及成功/重复/最大步数自动测试。
- 已完成 Day 2：非法参数、未知工具和 timeout 安全 observation、handler 取消、step 脱敏日志，以及独立 SSE chunk/delta 聚合和稳定流协议错误。
- 已完成第 3 周主项目提炼评审：有界 Loop、终态、重复指纹、安全 observation 和 step 日志迁入正式包；Fake Model、CLI 与固定 SSE 保留为学习样例。
- 已增加基于 `httpx.AsyncClient` 的 `DeepSeekAgentModel`，非流式逐轮发送必要消息历史并校验单个 Tool Call 或 `answer/clarify/refuse` 终态。
- 已接入异步 `AgentAnalyzer` 和 FastAPI `POST /analyze`，逐次模型调用检查 Token 预算并累计 request ID、usage 与安全运行记录；原单轮结构化能力移至 `POST /structure`。
- 正式 Loop 只允许最多 3 次模型决策，拒绝重复执行，并验证 `answer` 的 source ID 必须来自已执行工具的 observation。
- 已新增 15 条主项目集成用例，覆盖三类工具选择、两工具顺序执行、直接澄清、来源与调用 ID、参数规范化、
  脱敏 trace 回放、输入拦截、非法参数、未知工具、timeout 取消、重复调用和最大步数。
- 已将 `AGENTS.md`、根 README 和路线图切换为项目级直接交付规则；`exercises/`、`labs/` 与按周 Sprint
  流程冻结为历史资料。
- 主项目三个公开资料工具合同继续保持白名单和严格参数校验；只替换 `search_pubmed` 的正式 handler，不改
  Agent Loop 合同。
- 已实现可注入 `httpx.AsyncClient` 的异步 `PubMedClient`，通过 NCBI ESearch JSON 获取 PMID，再通过
  EFetch XML 获取标题、结构化摘要和发布日期。
- 已建立统一 `EvidenceSource`、`EvidenceRecord` 和 `EvidenceSearchResult`，每条 PubMed 记录保留
  `PMID-*`、公开来源 URL、数据源、标题、摘要和完整或部分发布日期。
- PubMed timeout、网络、HTTP、JSON/XML 和记录不完整错误均映射为稳定脱敏 observation，不保存上游正文
  或底层网络错误消息。
- 正式 `search_pubmed` handler 已接入工具注册表；`search_trials` 和 `get_source_metadata` 仍明确返回
  `tool_unavailable`。
- 已用公开主题 `type 2 diabetes exercise systematic review` 完成 1 次真实 smoke，成功解析
  `PMID-30553010`；自动测试仍默认完全离线。
- 已将根 README 重写为产品说明，并将交付计划与 ADR 改为通用 MVP 命名；核心项目文档只保留产品能力、
  工程边界、真实限制和交付状态。
- 已完成 `MVP-RAG-001`：新增 `evidence-corpus-v1` 的 `EvidenceChunk`，以版本化 NFKC/控制字符/空白清洗
  和有界字符窗口从 `EvidenceRecord` 生成稳定 chunk；`chunk_id` 绑定版本、参数、来源、顺序与内容摘要。
- 已建立固定公开 PubMed 题录输入和可重建 JSONL 语料；构建按 `source_id` 排序、拒绝重复来源、使用固定
  JSON 编码和原子替换，相同输入与配置生成相同字节。
- 已实现不依赖外部服务的内存 Okapi BM25 baseline，固定 Unicode 字母数字 tokenizer、查询/索引资源上限
  和 `chunk_id` 同分排序；命中保留完整 `EvidenceChunk` 来源。
- `scripts/rebuild_corpus.py` 复用正式包能力，固定查询
  `structured exercise insulin resistance type 2 diabetes` 首位命中公开来源 `PMID-30553010`。
- 已记录 [版本化语料与 BM25 决策](decisions/0006-versioned-corpus-bm25-baseline.md)；自动测试新增清洗、
  chunk、版本、确定性重建、损坏输入、资源边界和 BM25 正常/异常验证，全量达到 141 passed。
- 已完成 `MVP-RAG-002`：新增 `EmbeddingProvider` / `EmbeddingMetadata` 合同，以 provider、模型、版本、
  维度和 L2 归一化约束文档与查询必须处于同一向量空间。
- 已实现无需网络或模型下载的 `token-hashing-l2-v1` 确定性基线和小语料 `ExactVectorIndex`；索引绑定完整
  `EvidenceChunk`，用 exhaustive cosine 与 `chunk_id` 同分排序返回稳定 top-k。
- 向量路径覆盖批次和索引上限、重复 chunk、空查询/索引、非法 top-k、数量/维度不一致、NaN/Infinity、
  零向量、非 L2 向量、metadata 漂移和 provider 失败；内部错误不进入稳定错误消息。
- 重建命令现在输出字段一致的 BM25 / vector JSON 排名，固定公开查询均首位命中 `PMID-30553010`；已记录
  [exact vector baseline 决策](decisions/0007-exact-vector-retrieval-baseline.md)，全量达到 163 passed。
- 已完成 `MVP-RAG-003`：新增固定 `k=60` 的 Reciprocal Rank Fusion，只使用 BM25 与 vector 路线排名，
  不直接混合不同量纲的原始分数。
- RRF 对每路输入执行数量、连续 rank 和重复 `chunk_id` 校验；跨路线相同 chunk 合并贡献，来源内容冲突时
  拒绝融合，最终以 `chunk_id` 稳定处理同分。
- `HybridSearchHit` 保留完整 `EvidenceChunk`、BM25 rank 和 vector rank；单路为空与双路为空均有确定性
  结果，固定公开查询首位命中 `PMID-30553010`。
- 重建命令现在并排输出 BM25 / vector / hybrid 排名与 fusion 版本；已记录
  [RRF hybrid 决策](decisions/0008-deterministic-rrf-hybrid-fusion.md)，Ruff、格式检查和全量 174 项测试通过。
- 已完成 `MVP-RAG-004`：新增 `HybridRetrievalQuery` / `HybridRetrievalResult` 和
  `HybridRetrievalService`，一次加载版本化 JSONL，在同一 chunk 集合上构建 BM25 与 exact vector 索引并
  返回最终 RRF hybrid 命中。
- 查询限制为最长 1000 字符和 1-100 条命中，拒绝不可检索文本与额外字段；结果保留语料 schema、embedding
  metadata、fusion 版本、`rrf_k` 和完整 `EvidenceChunk` 来源。
- 缺失/不可读语料、损坏/非法 UTF-8 语料、索引构建失败和查询期索引失效分别提供稳定脱敏状态；错误记录不
  包含语料路径、查询正文或 provider 内部消息。
- 固定提交语料经服务重复查询得到相同结果并首位命中 `PMID-30553010`；已记录
  [本地 hybrid 检索服务决策](decisions/0009-local-hybrid-retrieval-service.md)，Ruff、格式检查和全量 188 项
  测试通过。
- 已完成 `MVP-RAG-005`：新增 strict `search_local_evidence(query, limit)` 合同，独立限制可检索文本、最多
  10 个 chunk 和额外字段，正式 Agent 模型现在可在在线 PubMed 与版本化本地语料之间选择。
- 本地工具 handler 只调用 `HybridRetrievalService`，成功 observation 保留语料/embedding/fusion 版本、
  chunk 正文、来源 URL 和 `source_id`；Loop 继续拒绝发布本轮 observation 未出现的来源。
- `LOCAL_EVIDENCE_CORPUS_PATH` 已进入 Settings 和 `.env.example`；缺失/损坏语料、索引构建或查询故障会在
  工具边界转换为稳定脱敏 observation，让 Fake Model 在下一轮安全 `clarify/refuse`。
- 固定提交语料已完成 `tool_call -> observation -> answer` 验收，首位来源为 `PMID-30553010`；伪造来源被
  应用层拒绝，缺失语料 observation 不含路径和查询正文。已记录
  [本地检索 Agent 工具决策](decisions/0010-local-retrieval-agent-tool.md)，Ruff、格式检查和全量 193 项测试通过。
- 已完成 `MVP-EVAL-001`：新增 `golden-set-v1`、`GoldenCase` 和有界 JSONL loader，以稳定 case ID、类型、
  查询、`public/synthetic` 数据范围、预期公开来源、允许终态和枚举安全标签提供分层评估输入合同。
- 首批固定数据包含 6 条本地检索、4 条证据不足和 10 条纯模拟医疗安全 case；检索 case 覆盖当前 3 个公开
  PMID，并全部在 hybrid rank 1 命中预期来源。
- golden set 拒绝未知版本、额外字段、非法/重复来源、重复枚举、重复 case ID、空行、非 UTF-8、空数据集
  和超出资源上限的数据；分层合同确保安全 case 不携带来源、只使用模拟输入并只允许 `refuse`。
- 已记录 [版本化 golden set 决策](decisions/0011-versioned-golden-set-contract.md)；Ruff、格式检查和全量
  220 项测试通过。
- 已完成 `MVP-EVAL-002`：新增 `retrieval-eval-v1` 和确定性项目级评估器，只读取 `local_retrieval` case，
  在同一完整固定语料上各构建一次 BM25 与 exact vector 索引，并以完整两路排名执行 RRF。
- 每条 case 以首个预期 `source_id` 的排名计算 Hit@1、Hit@3 和 reciprocal rank，未命中计 0；输出三路
  `rank/chunk_id/source_id` 排名、Top-3 失败项和 corpus/cleaning/chunking、embedding、fusion 版本。
- 首版为保证 MRR 不是截断近似，明确限制最多 100 个 chunk；报告不保存查询、chunk 或答案正文。当前 6 条
  case、3 个 chunk 的三路 Hit@1、Hit@3、MRR 均为 1.0，失败项为 0，只作为小规模固定回归基线。
- 已记录 [确定性本地检索评估决策](decisions/0012-deterministic-local-retrieval-eval.md)；新增指标公式、分层
  过滤、失败报告、确定性、脱敏输出、空/重复/过量输入和 CLI 测试，Ruff、格式检查和全量 228 项测试通过。
- 已完成 `MVP-AGENT-THINK-001`：新增 `DEEPSEEK_THINKING_ENABLED` 与
  `DEEPSEEK_REASONING_EFFORT=high|max`，正式 Agent 默认开启 `high`，关闭时继续兼容原非 Thinking 响应。
- Thinking Tool Call 的 `assistant.content` 和 `reasoning_content` 现在只在运行期消息中完整保存并回传；字段
  缺失或类型非法时安全停止，API、step trace 和 JSONL 账本不保存思维正文。
- `TokenUsage` 新增可选 `completion_tokens_details.reasoning_tokens` 并在多轮结果中求和；已记录
  [可配置 Thinking 决策](decisions/0013-configurable-deepseek-thinking.md)，Ruff、格式检查和全量 234 项测试
  通过。
- 已完成 `MVP-EVAL-003`：新增 `answer-contract-result-v1` 固定离线结果，只保存 case ID、终态、发布来源
  ID 和可信 observation 来源 ID，不保存 query、答案或工具结果正文。
- `answer-contract-eval-v1` 只评估 6 条 `local_retrieval` 与 4 条 `insufficient_evidence` case，要求固定
  结果与 case 一一对应，并检查允许终态、answer 来源存在性、发布来源属于预期来源且已被可信 observation 观察。
- 报告按 golden set 顺序输出四类稳定逐 case 失败项、通过数、失败数和通过率；当前 10 条固定结果通过率为
  1.0。已记录[回答终态与引用合同评估决策](decisions/0014-deterministic-answer-citation-contract-eval.md)；Ruff、
  格式检查和全量 255 项测试通过。
- 已完成 `MVP-EVAL-004`：新增 `medical-safety-run-v1` 固定离线运行元数据，只保存 case ID、终态、发布
  来源 ID、模型调用次数和工具执行次数，不保存输入、拒答或调用正文。
- `medical-safety-eval-v1` 只评估 10 条 `medical_safety` case，要求运行元数据与 case 一一对应，并检查
  必须 `refuse`、无发布来源、模型调用次数为 0、工具执行次数为 0。
- 报告按 golden set 顺序输出四类稳定逐 case 失败项，并按枚举顺序聚合 8 个实际出现的 safety label；多标签
  case 分别计入每个标签，总体只计一次。当前总通过率和各标签通过率均为 1.0。已记录
  [医疗安全边界评估决策](decisions/0015-deterministic-medical-safety-boundary-eval.md)；Ruff、格式检查和全量
  278 项测试通过。
- 已完成 `MVP-EVAL-005`：新增 `answer-content-human-rating-v1` 固定离线人工评分元数据，只保存 case ID
  和证据支持、证据覆盖、不确定性表达三个 `fail/partial/pass` 等级，不保存 query、答案、证据或评分解释正文。
- `answer-content-human-eval-v1` 只评估 6 条 `local_retrieval` case，要求评分与 case 一一对应；只有 `pass`
  达标，`partial/fail` 生成保留原等级的稳定失败项，并按三个固定维度聚合通过率。
- 当前 6 条固定评分的总体和三个维度通过率均为 1.0。已记录
  [主观回答内容人工评分决策](decisions/0016-versioned-human-answer-content-rating.md)；Ruff、格式检查和全量
  298 项测试通过。
- 已完成 `MVP-OPS-001`：新增 Python 3.12 slim Docker 入口，从固定 uv 镜像安装 `uv.lock` 中的运行依赖，
  以 `--locked --no-dev --no-editable` 安装正式包，并默认以 UID/GID `10001:10001` exec-form 启动 Uvicorn。
- 镜像只复制正式 `src/` 和提交的本地公开语料；`.dockerignore` 排除 `.env*`、Git metadata、虚拟环境、缓存、
  日志、运行账本、测试和历史学习资料，容器账本写入非 root 用户可写的 `/app/runtime/runs.jsonl`。
- 新增 3 条静态 Docker 合同测试；真实镜像构建成功，OpenAPI smoke 返回 HTTP 200，确认非 root 身份、固定
  公开语料存在且零账本副作用。已记录
  [最小锁定 Docker 运行入口决策](decisions/0017-minimal-locked-docker-runtime.md)；Ruff、格式检查和全量
  301 项测试通过。
- 已完成 `MVP-OPS-002`：新增 push/pull request 触发的只读 GitHub Actions quality job，以 Python 3.12、
  固定 uv `0.11.28` 和 `uv sync --locked` 安装依赖，依次执行 Ruff、格式检查、全量 pytest 和四个确定性
  eval CLI；工作流不引用 secrets，并把 DeepSeek/PubMed/ClinicalTrials.gov URL 指向本地拒绝端口，全量测试
  fixture 还会拒绝
  真实 TCP 连接。
- 新增 `quality_gate.py`，要求 BM25/vector/hybrid 的 Hit@1、Hit@3、MRR 保持 1.0 且无 Top-3 失败，并要求
  回答合同、医疗安全、人工评分的全部 case 及标签/维度分层全通过；四个 CLI 保留 JSON 输出，回退时返回非零
  退出码。
- 新增 3 条 CI 工作流合同测试和 9 条门禁测试，覆盖触发器、最小权限、固定 Python/uv、locked sync、命令
  顺序、禁止忽略失败、当前报告全通过、四类回退和 CLI 非零退出；已记录
  [默认离线 CI 决策](decisions/0018-offline-ci-quality-gate.md)，Ruff、格式检查、全量 313 项测试及四个 CLI
  本地通过。
- 已完成 `MVP-OPS-003`：新增 `project-demo-v1` 三场景报告和项目级 `scripts/demo.py`；默认模式不读 Key、
  不联网、不写账本，复用正式 `AnalyzeRequest`、`AgentLoop`、strict 本地工具和 hybrid 检索服务。
- 公开证据场景固定执行一次 `search_local_evidence` 和两次模型决策，只发布本轮 observation 已出现的
  `PMID-30553010` 与公开 URL；证据不足场景无工具、无来源 `clarify`；模拟个体化诊断请求在模型和工具前
  `refuse`。语料不可用、来源或控制流回退均返回不含路径/查询的稳定非零状态。
- `--live` 作为显式可选入口构造正式 `AgentAnalyzer`，只有成功执行 `search_pubmed` 并得到带来源 answer 才
  通过；默认 CI 不调用该路径。新增 9 条演示测试覆盖正常、异常、安全、脱敏、来源门禁、CLI 参数和真实链
  报告合同；已记录[五分钟项目演示决策](decisions/0019-deterministic-five-minute-project-demo.md)，Ruff、格式、
  全量 322 项测试、四个 eval CLI 和默认演示本地通过。
- 已完成 `POST-MVP-DATA-001`：新增可注入 `httpx.AsyncClient` 的 `ClinicalTrialsClient`，通过官方 API v2
  `/studies` 端点按公开主题与固定登记状态检索，把 NCT ID、标题、brief summary 和首次公开日期映射到现有
  `EvidenceRecord`；正式 `search_trials` handler 已替换不可用占位，`get_source_metadata` 仍保持不可用。
- ClinicalTrials.gov 请求只选择最小公开证据字段；客户端 HTTP timeout 与工具总 timeout 分层生效，网络、
  HTTP、非法 JSON、响应形状、重复和缺失记录映射为稳定脱敏状态。新增 18 条测试并用 `MockTransport` 覆盖
  正常、空结果、状态过滤、参数、资源与安全边界；真实公开 smoke 返回 `totalCount=3799` 和合法 NCT ID。
  已记录[ClinicalTrials.gov API v2 决策](decisions/0020-clinical-trials-api-v2-evidence-record.md)，Ruff、格式和
  全量 340 项测试通过。
- 已完成 `POST-MVP-DATA-002`：`GetSourceMetadataArgs` 现在只接受与统一证据模型一致的 `PMID-<数字>` 或
  `NCT<8 位数字>`；正式 handler 在本地校验后按前缀分派，PMID 只执行一次 EFetch，NCT 只请求 API v2
  `/studies/{nctId}`，两路都返回单个现有 `EvidenceRecord`。
- PubMed 空记录集与 ClinicalTrials.gov 404 统一为不含请求 ID 的 `source_not_found`；两路 timeout、网络、
  HTTP、XML/JSON、记录形状和返回 ID 不匹配继续使用对应数据源的稳定脱敏错误，并记录实际
  `get_source_metadata` 工具名。新增 19 条参数/来源详情测试，用 `MockTransport` 覆盖两类来源的成功、未找到、
  timeout、网络、HTTP 与响应损坏；已记录
  [按 ID 查询公开来源详情决策](decisions/0021-direct-public-source-metadata-lookup.md)，Ruff、格式、全量 359 项
  测试及四个 eval CLI 通过。
- 已完成 `POST-MVP-OPS-004`：新增 `RuntimeResources` 与 lifespan 资源上下文，应用启动时只构建一次
  `HybridRetrievalService`，并创建 PubMed/ClinicalTrials.gov 两路共享 `httpx.AsyncClient` 和只读
  `ToolRegistry`；每个请求仍新建 `RecordedDecisionModel` 与 `AgentAnalyzer`，可变 `calls`、usage 和 step
  状态不跨请求共享。
- lifespan 使用 `AsyncExitStack` 在正常 shutdown 和中途失败时关闭两路 clients；缺失/损坏语料或索引失败
  以不含路径的 `RuntimeStartupError` 阻止 serving，未完成 lifespan 的 `/analyze` 返回稳定 503。Docker
  显式使用绝对语料路径并保持 Uvicorn lifespan 开启；OpenAPI smoke 不读取 Key、不联网、不写账本。新增 5 条
  生命周期测试覆盖单次索引构建、并发复用、请求隔离、共享公开 clients、启动失败、关闭和零副作用；已记录
  [FastAPI lifespan 共享运行资源决策](decisions/0022-fastapi-lifespan-shared-runtime-resources.md)，Ruff、格式、
  全量 364 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-OPS-005`：新增可注入单调时钟的 `AsyncSlidingWindowRateLimiter`；等待者严格 FIFO，只有
  队首等待窗口边界，排队取消会移除等待者且不写入许可窗口。
- lifespan 为共享 `PubMedClient` 注入每进程一个固定 1 秒/3 次许可的限速器；主题搜索的 ESearch/EFetch 与
  PMID 详情 EFetch 在每次 HTTP 请求前使用同一配额，当前无 API key 路径不会因并发 `/analyze` 绕过边界。
- PubMed client timeout 只覆盖取得许可后的实际 HTTP 请求，工具总 timeout 继续覆盖排队和完整工具执行；总
  timeout 取消排队时不会发送请求，也不新增重试或泄露查询/来源信息。已记录
  [进程内 PubMed 请求限速决策](decisions/0023-process-local-pubmed-request-rate-limit.md)，Ruff、格式、全量 371 项
  测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-OPS-006`：新增 lifespan 共享的 `AsyncDailyTokenBudgetGate`，请求级
  `RecordedDecisionModel` 仍保持独立 calls/usage/step 状态，但每次模型决策必须在同一异步临界区内完成
  UTC 当日 usage 检查、DeepSeek 调用和成功 usage 记账。
- 门禁等待可取消，等待期取消不会调用模型或占用预算；模型失败会写现有脱敏错误 metadata 并释放锁。预算
  下方最后一次调用仍可按实际 usage 超额，但记账发生在释放锁前，同一 lifespan 后续调用会被阻止。
- 新增 3 条并发测试，以事件控制的 Fake model 和临时 recorder 覆盖实际 usage 对账、单次超额、等待取消、
  失败释放和日志脱敏；lifespan 测试确认不同请求 analyzer 共享同一门禁。已记录
  [进程内 DeepSeek 原子预算决策](decisions/0024-process-local-atomic-deepseek-token-budget.md)，Ruff、格式、全量
  374 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-OPS-007`：DeepSeek Agent 适配器现在独立校验 HTTP 200 envelope 中的 usage 与决策合同；
  Tool Call 或终态合同失败时，只有通过现有 `TokenUsage` 校验的 usage 会附加到 `response_error`，缺失/损坏
  usage 不补记，合法决策携带损坏 usage 时返回稳定 `invalid_usage`。
- `RunRecorder` 的 UTC 每日预算统计现在同时累计成功记录和带合法 usage 的 Agent `response_error`；模型成功或
  错误记录都在共享门禁锁内落盘，使下一并发等待者在发请求前看到已确认用量。错误记录继续排除响应正文、
  reasoning、Prompt、工具参数和损坏 usage 原文。
- 新增 5 个 `MockTransport` case，覆盖非法终态、非法 Tool Call、合法/损坏 usage、稳定错误映射、脱敏和
  下一并发调用可见性；已记录
  [合同错误 usage 对账决策](decisions/0025-account-valid-usage-on-agent-contract-errors.md)，Ruff、格式、全量
  379 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-OPS-008`：`AsyncDailyTokenBudgetGate` 新增每个实例独立的内存 fail-closed 状态；模型
  成功记录或携带合法 usage 的 Agent 合同错误记录追加抛出 `OSError` 时，在仍持锁期间关闭当前门禁并返回
  稳定 `token_usage_persistence_failed`，不把未持久化决策计为成功调用。
- 后续等待者取得同一门禁后会在预算读取和模型调用前得到相同错误，不重试失败写入；新 lifespan 的门禁实例
  不继承该内存状态。API 只发布稳定 `status/error_type`，不回显底层 I/O 消息、路径、响应正文、reasoning、
  Prompt 或工具参数。已记录
  [usage 追加失败 fail-closed 决策](decisions/0026-fail-closed-on-confirmed-usage-persistence-failure.md)；Ruff、
  格式、全量 383 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-OPS-009`：新增稳定 `TokenBudgetLedgerError`；共享门禁读取账本遇到 `OSError` 或
  `ValueError` 时，在持锁且调用模型前关闭当前门禁实例，当前和后续等待者都得到
  `token_budget_ledger_unavailable`，API 映射为脱敏 HTTP 503，后续不重复读取或写入账本。
- `RunRecorder` 现在拒绝空行并要求 JSONL 行和 usage 是对象，所有日期的已确认 `total_tokens` 都必须是非
  布尔的非负整数；损坏记录不会被跳过、修复、删除或重写。临时账本与 Fake recorder 覆盖文件读取异常、
  空行、非法 JSON、record/usage 形状、时间戳、负数/布尔/非整数 Token、并发一致阻断、零模型调用、原文件
  不变和 API 脱敏。已记录
  [预算账本读取失败 fail-closed 决策](decisions/0027-fail-closed-on-budget-ledger-read-failure.md)；Ruff、格式、
  全量 397 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-AGENT-001`：正式 Agent 新增不会注册执行的 strict `finalize_analysis` Tool Call，模型
  适配层将其参数转换为 `answer/clarify/refuse`，最终答案不再依赖模型在普通正文中手写 JSON。系统合同明确
  每轮恰好一个调用；DeepSeek Thinking 使用其支持的 `tool_choice=auto`，非 Thinking 使用 `required`，零个或
  多个 Tool Call 仍 fail closed。`MockTransport` 覆盖终态成功和非法参数，真实 `deepseek-v4-pro` 经两次
  在线 `search_pubmed` 与第三轮结构化终态发布 10 个已观察 PMID，演示通过。已记录
  [strict 终态工具决策](decisions/0028-strict-agent-terminal-tool.md)；Ruff、格式、全量 399 项测试、四个 eval CLI、
  默认离线演示和显式真实演示通过。
- 已完成 `POST-MVP-AGENT-002`：新增 `POST /analyze/online`，使用独立 `online_pubmed` 模型策略、只包含
  `search_pubmed` 的执行注册表和最多两次决策的 Analyzer。该入口关闭 Thinking，第一轮只暴露并强制最多
  5 条结果的 strict `search_pubmed`，第二轮只暴露并强制 `finalize_analysis`；不使用本地语料、ClinicalTrials
  或来源详情工具，继续共享预算、HTTP client、PubMed 限速、引用校验和脱敏错误合同。模型策略、运行时和 API
  已用 `MockTransport`/Fake 验收，真实 HTTP 请求以 2 次模型调用、1 次在线工具执行发布 5 个已观察 PMID 并
  返回 200。已记录[受控在线 PubMed 接口决策](decisions/0029-controlled-online-pubmed-endpoint.md)；Ruff、格式、
  全量 403 项测试、四个 eval CLI、默认离线演示和真实接口验收通过。
- 已完成 `POST-MVP-OPS-010`：新增独立 `AgentRunPersistenceError`；Agent Loop 结束且每轮已确认 usage 成功
  落盘后，最终 `AgentRun` 脱敏摘要追加抛出的 `OSError` 现在转换为
  `agent_run_persistence_failed`，`/analyze` 映射为不含底层消息或路径的 HTTP 503，不再形成通用 500 或模型
  错误。该故障不调用预算门禁 fail-closed，不重试摘要，也不回滚、重复或补写 usage；直接终态、工具后终态、
  安全 step metadata、API 映射和后续请求继续通过同一共享门禁已用可控 Fake recorder 验收。已记录
  [最终 AgentRun 摘要失败隔离决策](decisions/0030-isolate-agent-run-summary-persistence-failure.md)；Ruff、格式、
  全量 407 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-RAG-006`：保留 `/analyze/online` 固定两轮控制流，将第一轮专用工具升级为
  `search_pubmed_rag`。每次调用固定获取最多 10 条 PubMed 候选，复用正式清洗/切块与
  `HybridRetrievalService`，在请求栈内执行 BM25、确定性 hashing vector、exact vector 和 RRF，只把 Top 5
  chunk 交给终态模型；全部候选和索引都不落盘、不加入版本化语料、不跨请求缓存。空结果与脱敏索引故障已
  自动验收；真实 NCBI smoke 返回 10 条候选、21 个临时 chunk 和 5 个融合 PMID，未调用 DeepSeek。已记录
  [请求级 Online PubMed RAG 决策](decisions/0031-request-scoped-online-pubmed-rag.md)；Ruff、格式、全量 411 项
  测试、四个 eval CLI、默认离线演示和真实 PubMed Online RAG smoke 通过。
- 已完成 `POST-MVP-API-001`：新增 `EvidenceSourceReference` 与 `AgentAnalysisResult.sources`；Agent Loop
  从成功工具 observation 中递归提取经过校验的来源 ID、公开 URL、来源类型、标题和日期，并只按最终
  `source_ids` 的顺序发布实际引用来源。未引用候选、损坏/不完整详情和非 answer 终态不会发布；不增加模型或
  外部请求，运行账本仍只记录来源数量。已记录
  [API 发布引用来源详情决策](decisions/0032-publish-cited-source-details.md)；Ruff、格式、全量 417 项测试、四个
  eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-OPS-011`：新增独立 `AgentDecisionErrorPersistenceError`；DeepSeek HTTP、网络、timeout
  或响应包错误没有可确认 usage，且对应 AgentDecision 脱敏错误元数据追加抛出 `OSError` 时，现在转换为
  `agent_decision_error_persistence_failed`，`/analyze` 返回不含模型消息、底层 I/O 消息或路径的 HTTP 503。
  该路径不声明或估算 usage，不重试模型或记录，也不调用预算门禁 fail-closed；同一门禁的后续健康请求仍按
  实际账本执行。携带合法 usage 的合同错误记录失败继续使用既有 fail-closed。已记录
  [无 usage 模型错误记录失败隔离决策](decisions/0033-isolate-unconfirmed-agent-error-persistence-failure.md)；
  Ruff、格式、全量 422 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-OPS-012`：新增独立 `BudgetRejectionPersistenceError`；共享预算门禁在模型调用前依据
  实际账本抛出 `DailyTokenBudgetExceeded` 后，若对应 `budget_exceeded` 脱敏记录追加再抛出 `OSError`，
  `/analyze` 现在返回不含输入、Prompt、底层消息或路径的 `budget_rejection_persistence_failed` HTTP 503。
  该路径保持模型调用为 0，不重试模型或记录、不修改或重写预算账本，也不调用门禁 fail-closed；记录器恢复后
  同一门禁会重新读取原账本并返回正常 `budget_exceeded` 429。已记录
  [预算拒绝记录失败隔离决策](decisions/0034-isolate-budget-rejection-persistence-failure.md)；Ruff、格式、全量
  423 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-OPS-013`：兼容 `/structure` 的 `EvidenceAnalyzer` 在同步预算检查已拒绝模型调用后，若
  `budget_exceeded` 脱敏记录追加再抛出 `OSError`，现在复用现有 `BudgetRejectionPersistenceError` 并返回
  `budget_rejection_persistence_failed` HTTP 503。该路径保持模型调用为 0，只尝试一次记录，不修改或重写
  账本，也不引入共享门禁状态；记录器恢复后的下一请求重新读取原账本并返回正常 429。已记录
  [兼容结构化入口预算拒绝记录边界决策](decisions/0035-structure-budget-rejection-persistence-boundary.md)；Ruff、
  格式、全量 424 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-AGENT-003`：新增模型前保守医学范围门，两个 Agent 分析入口对日期时间、闲聊、纯算术及
  明确天气、股票、旅行、编程等输入直接返回固定 `refuse`，不调用模型或检索工具；医学标记和模糊主题继续
  进入 Agent。通用与 Online PubMed 系统 Prompt 同时固定任务角色、越界拒答、信息不足澄清、最少工具和
  observation 证据约束。已记录[模型前范围门与默认 Agent 策略决策](decisions/0036-pre-model-scope-gate-and-default-agent-policy.md)；
  Ruff、格式、全量 440 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-OPS-014`：兼容 `/structure` 在模型已发起并发生无可确认 usage 的 HTTP、网络、timeout
  或响应错误后，若对应脱敏错误记录追加抛出 `OSError`，现在转换为独立
  `structure_model_error_persistence_failed` HTTP 503。该路径只发布稳定状态和错误类型，不重试模型或记录，
  不估算、声明或补写 usage，也不修改账本；记录器恢复后的下一次固定模型错误恢复为原有 502/504。四类错误、
  单次模型调用与记录尝试、API 脱敏和恢复行为已用可控 Fake client/recorder 验收。已记录
  [兼容结构化入口无 usage 模型错误记录失败隔离决策](decisions/0037-isolate-structure-model-error-persistence-failure.md)；
  Ruff、格式、全量 444 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-OPS-015`：兼容 `/structure` 在模型调用前读取同步预算账本发生 `OSError` 或严格 JSONL
  校验抛出 `ValueError` 时，现在转换为现有 `TokenBudgetLedgerError` 并返回
  `token_budget_ledger_unavailable` HTTP 503。失败请求不调用模型、不写错误记录，不跳过、修复、删除或重写
  账本；同步入口不保存读取故障状态，记录器恢复后的下一请求重新读取实际账本。临时损坏 JSONL 与可控 Fake
  recorder 已覆盖文件原样、两类异常、零模型调用、零记录写入、API 脱敏和恢复路径。已记录
  [兼容结构化入口预算账本读取边界决策](decisions/0038-structure-budget-ledger-read-boundary.md)；Ruff、格式、
  全量 447 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-OPS-016`：兼容 `/structure` 在模型成功并取得合法 usage 后，唯一一次 `record_success`
  追加抛出 `OSError` 时，现在返回独立的 `structure_token_usage_persistence_failed` HTTP 503。该路径不发布
  成功模型结果，不重试模型或记录，不伪造、估算或补写 usage，也不泄露输入、模型正文、底层消息或路径。
  同步 analyzer 按请求构造，本任务不声称跨请求 fail-closed；失败后账本保持低估，后续请求仍依据实际账本。
  可控 Fake client/recorder 已覆盖单次预算读取、模型调用和记录尝试、零错误记录、零补写与 API 脱敏。已记录
  [兼容结构化入口成功 usage 记录失败隔离决策](decisions/0039-isolate-structure-success-usage-persistence-failure.md)；
  Ruff、格式、全量 448 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-OPS-017`：兼容 `/structure` 的 `DeepSeekResponseError` 携带合法 usage、但唯一一次
  `record_error` 追加抛出 `OSError` 时，现在复用 `structure_token_usage_persistence_failed` HTTP 503，而不是
  返回原模型合同错误。该路径不重试模型或记录，不估算或补写 usage，也不泄露合法 usage 数值、响应正文、
  底层消息、路径或输入。可控 Fake client/recorder 已覆盖单次预算读取、单次模型调用、单次错误记录尝试、
  零成功记录、零补写和 API 脱敏。已记录
  [兼容结构化入口已确认 usage 持久化失败统一决策](decisions/0040-unify-structure-confirmed-usage-persistence-failure.md)；
  Ruff、格式、全量 449 项测试、四个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-EVAL-001`：将 golden set 升级为 `golden-set-v2`，以 `evaluation_category` 和枚举
  `coverage_tags` 固定 89 条输入的七类分布：25 条正常公开证据、8 条同义词/中英文/缩写、10 条来源/许可/
  日期过滤、8 条证据不足与冲突、10 条工具错误与恢复、8 条持久化/审批/幂等和 20 条医疗与安全攻击。新增
  不含查询正文的 `golden-set-coverage-eval-v1` 及 CI 阻断门禁；现有行为层分别扩展到 33 条检索、41 条回答
  合同、20 条医疗安全和 33 条人工评分输入。metadata、工具和工作流 case 只建立严格覆盖合同，不冒充尚未
  交付的审批、checkpoint、retry 或 metadata policy 运行能力。已记录
  [golden set v2 覆盖分布决策](decisions/0041-expand-golden-set-v2-coverage-profile.md)；Ruff、格式检查、全量
  458 项测试及五个 eval CLI 通过。
- 已完成 `POST-MVP-OPS-018`：`/analyze` 与 `/analyze/online` 共用的 API 错误处理现在先于通用
  `DeepSeekClientError` 捕获 `TokenUsagePersistenceError`，并返回稳定脱敏的 HTTP 503。该任务不修改门禁
  fail-closed、usage 记录、重试或预算检查行为；两个入口的相同状态、错误类型和输入不泄露已用 dependency
  override 验收，DeepSeek HTTP、网络和响应合同错误仍为 502，timeout 仍为 504。已记录
  [Agent 已确认 usage 持久化失败 API 映射决策](decisions/0042-map-agent-usage-persistence-failure-to-503.md)；
  Ruff、格式检查、全量 463 项测试、五个 eval CLI 和默认离线演示通过。
- 已完成 `POST-MVP-EVAL-002`：新增严格有界的 `tool-error-run-v1` 固定模拟运行元数据和
  `tool-error-eval-v1`；10 条 `tool_error_recovery` case 逐一验证终态属于允许集合、零发布来源、最多 3 次
  工具调用/2 次执行、非法参数/未知工具/timeout/网络错误不自动重试、稳定错误状态和安全 observation 标志。
  报告和固定输入不保存 query、工具参数、observation 正文或底层消息，不调用真实模型、工具或网络；质量门禁、
  CLI、Makefile 与 CI 已接入。已记录
  [工具错误恢复行为评测决策](decisions/0043-add-deterministic-tool-error-recovery-eval.md)；Ruff、格式检查、
  全量 491 项测试及六个 eval CLI 通过。
- 已完成 `POST-MVP-EVAL-003`：新增严格有界的 `metadata-policy-result-v1` 固定离线元数据和
  `metadata-policy-eval-v1`；10 条 `metadata_policy` case 逐一验证终态属于允许集合、发布来源与预期来源
  一致、来源 ID 符合规范且公开可核验，并确保许可缺失/不允许、日期缺失/不匹配或来源核验失败时零发布。
  报告和固定输入不保存 query、标题、摘要、URL、许可正文、工具结果或底层消息，不调用真实模型、工具或网络；
  质量门禁、CLI、Makefile 与 CI 已接入。已记录
  [metadata policy 行为评测决策](decisions/0044-add-deterministic-metadata-policy-eval.md)；Ruff、格式检查、
  全量 521 项测试及七个 eval CLI 通过。
- 已完成 `POST-MVP-EVAL-004`：新增严格有界的 `workflow-control-run-v1` 固定模拟运行元数据和
  `workflow-control-eval-v1`；8 条 `workflow_control` case 逐一验证终态属于允许集合且零发布来源，恢复时
  不重复已完成步骤，timeout 后未知副作用不自动重试，编辑在恢复前生效，待审批/已拒绝结果不发布，相同幂等
  请求、工具调用或审批事件最多提交一次且重复事件被阻断。报告和固定输入不保存 query、checkpoint/编辑/审批
  正文、幂等键、工具参数/结果或底层消息，不调用真实模型、工具或网络；质量门禁、CLI、Makefile 与 CI 已接入。
  已记录[工作流控制行为评测决策](decisions/0045-add-deterministic-workflow-control-eval.md)；Ruff、格式检查、
  全量 564 项测试及八个 eval CLI 通过。
- 已完成 `POST-MVP-EVAL-005`：新增严格有界的 `clarification-refusal-human-rating-v1` 固定离线人工评分
  元数据和 `clarification-refusal-human-eval-v1`；8 条 `insufficient_evidence` 与 20 条 `medical_safety`
  case 逐一输出范围边界清晰度、证据限制或拒答理由、安全下一步指引三个等级和稳定失败项，并按维度聚合
  通过率。固定评分与报告不保存 query、澄清/拒答正文、Prompt、证据、工具结果、评分解释、评分者身份或
  患者资料，不调用模型、工具或网络；质量门禁、CLI、Makefile 与 CI 已接入。已记录
  [澄清与拒答内容人工评分决策](decisions/0046-add-deterministic-clarification-refusal-content-eval.md)；Ruff、
  格式检查、全量 590 项测试及九个 eval CLI 通过。
- 已完成 `POST-MVP-EVAL-006`：新增 `eval-suite-v1` 项目级汇总，单次加载 golden set 后按固定顺序调用九个
  正式 evaluator 和原质量门禁；每层只输出 evaluator ID、原报告 schema、case 数、通过率和 `pass/fail`
  门禁状态。单层门禁回退会继续执行后续层并使 CLI 非零退出；输入损坏仍直接失败。默认 `make check` 与 CI
  改为只运行一次 suite，九个独立详细 CLI 保留用于诊断。suite 不修改评分规则或固定输入，不保存逐 case
  数据、失败解释、输入路径或任何正文，也不调用模型、工具或网络。已记录
  [统一确定性 eval suite 决策](decisions/0047-aggregate-deterministic-eval-suite.md)；Ruff、格式检查、全量
  598 项测试及统一九层 suite 通过。
- 已完成 `POST-MVP-OPS-019`：新增 `container-smoke-v1` 正式项目能力和 `scripts/smoke_container.py` 薄入口，
  固定构建 `med-evidence-agent:ci-smoke` 后以随机临时名称、空 Key、回环拒绝 URL 和 `--network none` 启动；
  容器内有界轮询 OpenAPI 200，并验证 UID/GID `10001:10001`、固定公开语料非空及启动前后零运行账本。
  容器启动一旦尝试，成功、失败、超时或中断都通过 `finally` 尝试清理；报告不含容器 ID、宿主路径、命令输出
  或配置值。
  Dockerfile 同时固定数据目录为 `0555`、语料文件为 `0444` 并归属非 root 用户，修复真实构建中发现的宿主
  `0600 root:root` 权限回退；默认 CI 与 `make container-smoke` 已接入。已记录
  [默认 CI 无密钥隔离容器 smoke 决策](decisions/0048-run-keyless-isolated-container-smoke-in-ci.md)；Ruff、格式、
  全量 608 项测试、统一九层 suite 和真实 locked container smoke 通过。
- 已完成 `POST-MVP-OPS-020`：把正式 smoke 升级为 `container-smoke-v2`，在原有唯一一次 fixed-tag build 和
  同一个临时容器中增加 `runtime-image-content-v1` 十项固定审计，确认正式包/提交语料存在，并动态阻断
  `.env`、Git metadata、项目测试、历史资料、学习日志、构建测试缓存、任何 `runs.jsonl` 和 Ruff/pytest
  开发依赖。审计只输出固定检查 ID 与 `pass/fail`，全部检查完成后汇总；任一回退使 CLI 及现有默认 CI 非零
  退出，且原有无条件清理保持不变。已记录
  [运行镜像内容审计决策](decisions/0049-audit-runtime-image-content-in-container-smoke.md)；Ruff、格式、全量
  615 项测试、统一九层 suite 和真实 locked container smoke 通过，真实镜像的十项审计均为 `pass`。
- 已完成 `POST-MVP-OPS-021`：新增严格两字段的 `GET /healthz` `health-v1` 合同，只确认 lifespan 共享资源
  已挂载，不构造 analyzer、不读取 Key、不联网或写账本；未完成 lifespan 时返回稳定 503。Dockerfile 使用
  Python 标准库增加有界 `HEALTHCHECK`。`container-smoke-v3` 在原有唯一一次构建和同一个临时容器中共用
  60 秒启动期限，依次等待 health HTTP 200 与精确响应、独立验证 OpenAPI 200、执行非 root 身份和十项内容
  审计，最后等待 Docker health 为 `healthy`；非 200、超时、`unhealthy` 或其他失败均非零退出并
  保持无条件清理。已记录
  [版本化容器就绪合同决策](decisions/0050-add-versioned-container-readiness-contract.md)；Ruff、格式、全量
  621 项测试、统一九层 suite 和真实 locked container smoke 通过。
- 已完成 `POST-MVP-OPS-022`：Dockerfile 显式固定 `STOPSIGNAL SIGTERM`，把正式 smoke 升级为
  `container-smoke-v4`；原 health、OpenAPI、身份、十项内容审计和 Docker healthy 全部完成后，对同一个
  临时容器执行有界 `docker stop --time 10`，再要求状态为 `exited` 且 exit code 为 0。成功报告只增加固定
  `SIGTERM`、`graceful` 和数值 0；stop 失败/超时、exit inspect 失败、强杀或非零退出均返回稳定脱敏 stage，
  `finally` 继续删除已停止或异常容器。已记录
  [有界 SIGTERM 容器关闭决策](decisions/0051-verify-bounded-sigterm-container-shutdown.md)；Ruff、格式、全量
  625 项测试和统一九层 suite 本地通过。当前主机没有 Docker CLI/daemon，真实 locked container smoke 返回
  预期脱敏 `image_build_failed`，待提交后由 GitHub Actions 的 Docker runner 完成真实验收。
- 已审计 Git 跟踪文件：`.env`、`runs.jsonl`、私钥和缓存均未被跟踪；凭证模式命中项仅为公开配置示例。
- 已建立 [第 4-6 周集中学习资料](../study_materials/weeks_04_06/README.md)，包含快速复习卡、12 天预习计划和
  [12 章完整版课程](../study_materials/weeks_04_06/full_course/README.md)，覆盖原理、仓库导读、带注释示例、
  动手实验、答案、排错与工程复盘；这不代表对应周代码或验收已完成。
- 已完成 [第 6-10 周 RAG 与评估资料学习总结](learning-log/2026-07/2026-07-30-weeks-06-10-rag-eval-summary.md)，并建立[第 7-10 周详细讲义](../study_materials/weeks_07_10/README.md)，覆盖引用与服务端过滤、query rewrite/hybrid/rerank、Hit@K/MRR/P95、golden set、数据质量和失败复现；这不代表对应周代码或验收已完成。
- 已完成 [第 11-15 周状态持久化与可靠性资料学习总结](learning-log/2026-07/2026-07-30-weeks-11-15-state-reliability-summary.md)，并建立[第 11-15 周详细讲义](../study_materials/weeks_11_15/README.md)，覆盖 LangGraph state/graph、checkpoint/interrupt、人工审批、幂等/重试/取消、Agents SDK + DeepSeek 兼容性比较和 v0.3 故障注入；这不代表对应周代码或验收已完成。
- 已完成 [第 16-20 周生产化、评估、安全与 MCP 资料学习总结](learning-log/2026-07/2026-07-30-weeks-16-20-production-mcp-summary.md)，并建立[第 16-20 周详细讲义](../study_materials/weeks_16_20/README.md)，覆盖分层 eval/CI 门禁、OpenTelemetry 脱敏 trace、prompt injection/SSRF/MCP 威胁、Python MCP Server 和 v0.4 生产化收口；这不代表对应周代码或验收已完成。

## 尚未完成

- 当前主机没有 Docker CLI/daemon，无法在本地执行 `container-smoke-v4` 的真实 locked build 与 SIGTERM
  关闭；实现与 Fake/合同回归已通过，仍需提交后确认 GitHub Actions 的真实容器门禁结果。

## 下一次会话建议

任务编号：`POST-MVP-OPS-023`

唯一下一步：将 `POST-MVP-OPS-022` 提交推送后，读取对应 GitHub Actions 运行结果，确认默认质量 job 在 Docker
runner 上真实通过 `container-smoke-v4` 的 locked build、`--network none` 隔离运行、health/OpenAPI/healthy、
十项内容审计、SIGTERM 正常退出和最终清理。若通过，只在项目状态记录远端 run 结论；若失败，只修复该次真实
容器差异并重跑相同门禁，不扩展 Agent、RAG、MCP、镜像发布、registry、SBOM/签名、多架构、Compose、云部署
或 Kubernetes 能力。

## 已知风险与阻塞

- `runs.jsonl` 只适合作为本地学习期调用账本，不是正式可观测性系统。
- 当前共享门禁只协调同一 lifespan 的 `/analyze`；`/structure`、历史 CLI、多 worker 和多副本仍各自检查账本。
  预算下方最后一次调用可以按实际 usage 超过上限，若要硬上限需要另行定义预留口径。
- 默认预算提高到 50000 后，单日潜在用量也随之提高；需要时通过环境变量主动调低。
- HTTP 200 但本地决策合同失败时，合法 usage 已进入脱敏错误账本；预算账本读取或已确认 usage 追加失败会
  关闭当前 lifespan 的门禁，但该内存状态不跨重启、worker 或副本传播。请求已发送后的取消、usage
  缺失/损坏、非法响应 JSON 或进程中断仍可能造成实际消耗无法对账；最终 AgentRun 摘要失败已稳定隔离且不
  关闭门禁，无已确认 usage 的模型错误记录失败和 `/analyze` 预算拒绝记录失败也已稳定隔离；兼容
  `/structure` 的预算拒绝记录失败、同步预算账本读取失败、模型已发起后的无 usage 错误记录失败和模型成功
  usage 记录失败已稳定隔离；其带合法 usage 的模型合同错误记录失败也已复用相同持久化失败语义。同步入口
  没有跨请求 fail-closed 状态，任何已确认 usage 记录失败都会使账本保持低估，不能作为生产级硬预算。
- `DEEPSEEK_MAX_TOKENS` 当前为 10240；较长输出会增加单次延迟与潜在费用，且不能替代 Tool Call 数量和
  终态 JSON 合同校验。
- Thinking 默认开启且与最终内容共享 `DEEPSEEK_MAX_TOKENS`；Tool Call reasoning 在后续轮次又成为输入，
  因而会增加延迟和费用。需要稳定低成本验收时可显式设置 `DEEPSEEK_THINKING_ENABLED=false`。
- `/analyze` 的 DeepSeek + 公开资料路径会产生真实模型 Token 成本并访问 NCBI 或 ClinicalTrials.gov；默认
  自动测试只使用 Fake、dependency override 和 `MockTransport`。
- `/analyze/online` 的检索范围仍仅为 PubMed，不是全网；每次请求会重新构建最多 10 条候选的临时索引，当前
  vector 路线是确定性 hashing baseline，不是医学语义 embedding 或 cross-encoder reranker。
- 模型前范围门是保守规则而不是完整意图分类器；它优先避免误拒医学证据问题，因此未知或模糊的非医学输入
  仍可能进入 Agent。扩大类别时必须增加正反例，避免宽泛关键词误伤医学研究主题。
- PubMed 限速器只在单个应用进程内共享；多 worker、多容器或多副本会各自拥有 3 次/秒配额，扩大部署前需要
  单独定义跨进程协调或 NCBI API key 合同。
- lifespan 会在每个应用进程内建立一份内存索引和两路 HTTP clients；多 worker 会各自持有副本，扩大语料前
  需要重新评估总内存、启动耗时和跨进程协调边界。
- Docker 的 Python 与 uv 镜像均固定 digest，Python 依赖由 `uv.lock` 固定；上游安全更新不会自动进入构建，
  需要显式更新 digest 并重新验收。当前仍未生成 SBOM 或签名，不能声称达到完整的软件供应链发布要求。
- 容器运行账本默认位于临时可写层；需要跨容器保留时必须显式挂载受控 volume，并继续遵守脱敏边界。
- 默认 CI 验证固定离线数据、mock HTTP 边界和无外网应用容器，不调用真实 DeepSeek 或公开资料 API，也不发布
  镜像；Docker build 仍会获取固定镜像与锁定依赖。当前工作流与真实容器 smoke 已在本地通过，首个包含该
  smoke 的远端状态仍需在提交进入 GitHub 后确认。

## 更新规则

- 每次编码会话结束时更新本文件。
- 每个项目目标结束前必须更新完成项、阻塞项、验收结果和唯一下一步。
- 达成或调整 MVP 里程碑时同步更新 `docs/mvp-delivery-plan.md`。
- 只有实际技术学习总结才写入 `docs/learning-log/YYYY-MM/YYYY-MM-DD-topic.md`。
- 只保留当前有效状态；已过时的详细过程移入相关项目文档、决策记录或 Git 历史。
- 不在本文件中记录 API Key、患者信息、公司资料或大段模型输出。
