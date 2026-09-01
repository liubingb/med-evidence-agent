# 当前架构

本文描述 `med-evidence-agent` 当前已经实现的结构，以及后续演进边界。它不是一次性设计稿，应随真实代码变化更新。

## 当前最小闭环

```text
FastAPI lifespan
   ├─ Settings + 版本化本地语料 → HybridRetrievalService（一次构建）
   ├─ DeepSeek 每日 Token 预算门禁（共享；账本读/写失败时 fail-closed）
   ├─ PubMed AsyncClient + 3 req/s FIFO 限速器（共享）
   ├─ ClinicalTrials.gov AsyncClient（共享）
   └─ ToolRegistry（共享只读；shutdown 统一关闭 clients）
   ↓ lifespan 完成后
FastAPI GET /healthz → health-v1 ready（只确认共享资源存在）
   ↓ 每个请求只创建隔离的 RecordedDecisionModel.calls
FastAPI POST /analyze
   ↓ 确定性医学范围预检；明确越界直接 refuse（0 次模型/工具调用）
AgentAnalyzer → AgentLoop（最多 3 次模型决策）
   ↓
RecordedDecisionModel → 共享 AsyncDailyTokenBudgetGate
   ↓ 原子账本读取/预算检查 → DeepSeekAgentModel → 已确认 usage 记账或关闭门禁后释放
   └─ 调用前预算拒绝记录失败 → 独立脱敏 503；不关闭门禁
   ↓
单个 strict Tool Call
   ├─ 公开资料工具 → ToolRegistry
   └─ finalize_analysis → answer / clarify / refuse
   ↓ 公开资料 Tool Call
ToolRegistry → 参数校验 → timeout → 公开资料 handler
   ├─ search_pubmed → PubMedClient → NCBI ESearch/EFetch → EvidenceRecord
   ├─ search_trials → ClinicalTrialsClient → ClinicalTrials.gov API v2 → EvidenceRecord
   ├─ get_source_metadata → PMID/NCT 分派 → EFetch/单条 study → EvidenceRecord
   └─ search_local_evidence → HybridRetrievalService → EvidenceChunk
   ↓
role=tool observation → 下一次模型决策
   ↓
来源 ID/详情交叉验证 → AgentAnalysisResult + RunRecorder（摘要失败稳定 503，不关闭预算门禁）

FastAPI POST /analyze/online
   ↓ 同一输入安全边界与确定性医学范围预检；明确越界不进入下列链路
   ↓ 共享预算门禁与 PubMed client/限速器
DeepSeekAgentModel（online_pubmed；Thinking disabled；最多 2 次决策）
   ↓ 第 1 轮只声明并强制 search_pubmed_rag
OnlinePubMedRagService → NCBI ESearch/EFetch（最多 10 条候选）
   ↓ 请求内 clean/chunk → BM25 + hashing vector → RRF Top 5
PubMed-only ToolRegistry → role=tool observation（不返回全部候选，不持久化索引）
第 2 轮只声明并强制 finalize_analysis
   ↓
来源 ID/详情交叉验证 → AgentAnalysisResult + RunRecorder
```

`POST /analyze` 已接入非流式异步 Agent Loop。每个 lifespan 构造一个共享、异步且可取消的每日 Token 预算
门禁；一次模型决策从读取 UTC 当日已确认 usage、发起 DeepSeek 请求到把成功决策或本地合同失败响应中的
合法 usage 追加到账本，始终处于同一临界区。并发请求在锁外等待，等待期间取消不会调用模型或占用预算；
账本文件不可读、JSONL/时间戳损坏或已确认 Token 非法时，门禁会在模型调用前进入当前 lifespan 的独立
fail-closed 状态，当前与后续请求只得到稳定脱敏 503，且不会重复读取或改写账本。
模型错误会在释放门禁前写脱敏错误记录。HTTP、网络、timeout 或响应包错误若没有可确认 usage，且该错误记录
追加抛出 `OSError`，应用返回独立的 `agent_decision_error_persistence_failed` HTTP 503；不估算 usage、不重试
模型或记录，也不关闭预算门禁，后续调用重新读取实际账本。携带合法 usage 的成功或合同错误记录若因本地 I/O
无法追加，门禁会在仍持锁时进入当前 lifespan 的 fail-closed 状态；当前调用和后续等待者都得到稳定脱敏错误，
`/analyze` 与 `/analyze/online` 都将 `TokenUsagePersistenceError` 映射为 HTTP 503；等待者不会调用模型或
重试写入。其他 DeepSeek HTTP、网络和响应合同错误继续映射为 502，timeout 继续映射为 504。模型最多决策
3 次；第三次仍请求公开资料工具时不执行。正式模型
声明四个公开资料工具和一个不会进入 `ToolRegistry` 的 strict `finalize_analysis` 终态工具；模型适配层把后者
直接转换为 `answer/clarify/refuse`。DeepSeek Thinking 不支持 `tool_choice=required`，因此 Thinking 使用
`auto` 并以系统指令要求每轮恰好一个调用，非 Thinking 使用 `required`；两种模式都继续拒绝零个或多个
Tool Call。工具错误只以安全 observation 回传，最终 `answer` 的来源 ID 必须来自此前可信工具结果，否则
应用拒绝发布。

`POST /analyze` 与 `POST /analyze/online` 在 Agent 执行前共用保守的确定性范围预检。日历/时钟、固定闲聊、
纯算术及明确天气、股票、旅行、编程等非医学主题直接返回固定 `refuse`，并以 `steps_used=0`、
`model_call_count=0`、`tool_execution_count=0` 表示没有产生 Agent 决策或检索副作用。规则先保留明确医学、
文献和研究标记；无法确定的主题继续交给 Agent，避免用脆弱关键词替代医学意图理解。通用与 Online PubMed
系统 Prompt 同时固定“公开医学证据研究助理”角色、越界拒答、信息不足澄清、最少工具和仅依据 observation
回答的默认顺序，作为预检后的第二层约束。该范围门不调用模型、不访问网络，不应用于兼容单轮 `/structure`。

若门禁在模型调用前因实际账本已达到预算而抛出 `DailyTokenBudgetExceeded`，`RecordedDecisionModel` 会在锁
释放后追加一条脱敏 `budget_exceeded` 记录。该记录追加抛出 `OSError` 时，应用返回独立的
`budget_rejection_persistence_failed` HTTP 503；不会调用或重试模型，不重试记录，不修改或重写账本，也不把
该故障当作已确认 usage 丢失而关闭门禁。记录器恢复后的下一请求会通过同一门禁重新读取原账本，并继续得到
正常 `budget_exceeded`。底层 I/O 消息、路径、输入和 Prompt 均不会进入响应或替代记录。

对每次成功工具 observation，`AgentLoop` 除收集显式 `source_id/source_ids` 外，还递归识别同时具有
`source_id`、`source_url`、`source` 和 `title` 的完整公开来源，校验为 `EvidenceSourceReference` 后只保存在
当前请求状态。终态通过来源 ID 校验后，按照模型最终 `source_ids` 的顺序发布对应 `sources`；未被引用的检索
候选不会进入响应，损坏或不完整的详情不会被模型正文补全。公开详情包含 ID、URL、来源类型、标题和可选发布日期，
不包含摘要、chunk 正文或工具 observation；运行账本仍只记录来源数量，不保存这些详情。

门禁继续保留既有“调用开始时已用量低于预算即可放行”的合同，不按 `max_tokens` 预留，因此预算下方最后一次
成功调用可以按实际 usage 超过上限；该 usage 在释放锁前记账，后续并发调用会被阻止，单进程内不会同时出现
多个越界调用。临界区不保存 Prompt、消息、来源或模型正文，只持有锁并读取脱敏 JSONL usage。当前边界只覆盖
同一 lifespan 的 `/analyze`；兼容 `/structure`、历史 CLI、多 worker 和多副本不共享该锁。HTTP 200 后先
独立校验 usage 与决策合同；Tool Call 或终态合同失败时，只有通过 `TokenUsage` 校验的 usage 会附加到不含
响应正文的 `response_error` 并在持锁期间记账。已确认 usage 的追加失败会关闭当前门禁实例，但该内存状态不
跨 lifespan、worker 或副本传播；新 lifespan 仍重新读取实际账本。usage 缺失/损坏、请求已发送后的取消、
非法响应 JSON 或进程中断仍可能产生无法确认的 Token，继续作为账本低估风险保留。

预算读取失败统一为 `token_budget_ledger_unavailable`，API 返回 HTTP 503；错误不包含路径、行内容或底层
异常。JSONL 不允许空行，每行和 usage 必须是对象；已确认 `total_tokens` 必须是非布尔的非负整数，即使记录不属于当天也
不能忽略损坏值。门禁不会修复、删除、跳过或重写账本，也不估算缺失 usage。该读取失败状态与 usage 追加失败
状态都只属于当前门禁实例，新 lifespan 会重新读取原账本并独立决定是否可用。

Agent Loop 结束后，`AgentAnalyzer` 才追加不参与预算统计的 `AgentRun` 脱敏摘要。如果该次追加抛出 `OSError`，
应用转换为独立的 `agent_run_persistence_failed` 并返回 HTTP 503；错误不归类为 DeepSeek 模型失败，也不包含
输入、答案、工具 observation、Prompt、reasoning、底层 I/O 消息或路径。此前每轮已确认 usage 保持原样，
不重复、回滚或补写；共享预算门禁不进入 fail-closed，后续请求仍按实际账本重新检查预算。当前不自动重试摘要
写入，也不修复或重写账本。

正式 Agent 默认通过 `DEEPSEEK_THINKING_ENABLED=true` 开启 Thinking，默认强度为 `high`，可显式关闭或将
强度提高到 `max`。Thinking Tool Call 响应中的 `assistant.content` 与 `reasoning_content` 只保存在运行期
内部消息中，并随对应 Tool Call 完整回传到后续 DeepSeek 请求；开启 Thinking 却缺少 reasoning 字段时，
适配层以稳定响应错误停止，避免下一轮形成无效上下文。API、step trace 和运行账本均不发布思维正文，账本只
记录供应商 `usage` 中的 `completion_tokens_details.reasoning_tokens` 数值。`max_tokens` 同时约束推理与最终
内容，多轮回传还会增加下一轮输入 Token，因此 Thinking 的延迟和费用高于非 Thinking 模式。

`POST /analyze/online` 使用独立 `online_pubmed` 模型策略和只注册 `search_pubmed_rag` 的执行注册表。为了让
DeepSeek 支持指定函数 `tool_choice` 并固定演示控制流，该入口无条件关闭 Thinking：首次请求只暴露并强制
`search_pubmed_rag`，执行端固定获取最多 10 条候选，在工具调用栈内临时构造 `EvidenceChunk` 和
`HybridRetrievalService`，用 BM25、确定性 hashing vector 与 RRF 返回 Top 5；随后释放临时索引，只把融合
命中作为 observation。收到 observation 后只暴露并强制 `finalize_analysis`，`AgentAnalyzer` 同时把最大
决策数限制为 2。终态来源仍必须属于这次 PubMed observation，工具、网络、预算和记录失败继续复用现有稳定
错误映射。该策略不读取或写入本地语料、不跨请求缓存、不调用 ClinicalTrials.gov 或 `get_source_metadata`，
也不在证据不足时自动回退其他来源。

兼容的单轮 `POST /structure` 使用独立同步 `DailyTokenBudget` 和同一本地账本，不共享 lifespan 异步门禁。
预算读取或严格 JSONL 校验抛出 `OSError` / `ValueError` 时，`EvidenceAnalyzer` 会在模型调用与错误记录之前
转换为 `token_budget_ledger_unavailable`，入口返回脱敏 HTTP 503；不调用模型、不追加任何记录，也不跳过、
修复、删除或重写账本。该同步入口不保存读取故障状态，记录器恢复后的下一请求会重新读取实际账本。
预算检查在模型调用前拒绝请求后，若 `budget_exceeded` 记录追加抛出 `OSError`，它复用
`budget_rejection_persistence_failed` HTTP 503；模型调用保持为 0，不重试记录，也不修改、修复或重写账本。
记录器恢复后的下一请求会重新读取原账本并返回正常 429。模型已发起后若遇到没有可确认 usage 的 HTTP、网络、
timeout 或响应错误，且对应脱敏错误记录追加抛出 `OSError`，则返回独立的
`structure_model_error_persistence_failed` HTTP 503；不重试模型或记录，不估算、声明或补写 usage，也不修改
账本。若 `DeepSeekResponseError` 已携带合法 usage，但唯一一次 `record_error` 追加抛出 `OSError`，则复用
`structure_token_usage_persistence_failed` HTTP 503，而不是返回原模型合同错误；不重试模型或记录，也不
发布 usage 数值、响应正文、底层消息、路径或输入。模型成功并返回合法 usage 后，若唯一一次
`record_success` 追加抛出 `OSError`，同样返回独立的
`structure_token_usage_persistence_failed` HTTP 503；不发布成功结果、不重试模型或记录，也不伪造、估算或
补写 usage。同步 analyzer 按请求构造，因此这些故障没有跨请求 fail-closed 状态；模型错误记录恢复后的下一次
无 usage 固定模型错误恢复为原有 502/504，而任一已确认 usage 记录失败后账本会保持低估，后续请求仍以实际
账本重新检查。
该入口使用同一 Thinking 配置，但不需要回传 reasoning；历史
`real_single_tool_call` 学习 CLI 继续显式关闭 Thinking，保持原单轮指定工具验收合同不变。

## Docker 运行边界

根目录 `Dockerfile` 以固定 digest 的 Python 3.12 slim 为运行基础，从固定版本与 digest 的官方 uv 镜像复制
二进制，并通过两次 sync 分离依赖层和项目层：第一层用 `--frozen --no-dev --no-install-project` 安装
`uv.lock` 中的运行依赖，复制 `src/` 后再用 `--locked --no-dev --no-editable` 校验锁文件并安装正式包。
镜像只复制项目包和提交的本地公开语料，默认以 UID/GID `10001:10001` 执行 Uvicorn，不包含测试、密钥、
缓存、运行账本或历史学习资料。

容器内工作目录固定为 `/app`，`LOCAL_EVIDENCE_CORPUS_PATH` 显式指向镜像内的
`/app/data/corpus/pubmed_evidence.jsonl`；运行账本通过环境变量重定向到非 root 用户可写的
`/app/runtime/runs.jsonl`。`.env` 只能在启动时注入，若需要持久化运行账本则由调用方显式挂载受控 volume。
Uvicorn 保持默认 lifespan 开启：启动时读取本地公开语料、建立一次只读索引并创建尚未发送请求的公开
`AsyncClient`；语料缺失/损坏会在 serving 前以稳定状态失败，已经创建的 clients 仍会关闭。

`GET /healthz` 只通过现有依赖确认 lifespan 已挂载 `RuntimeResources`，成功时返回固定
`{"schema_version":"health-v1","status":"ready"}`；未完成 lifespan 时返回稳定 503。它不创建请求级
analyzer，不调用 `Settings.require_api_key`，不访问模型、PubMed、ClinicalTrials.gov 或工具，也不写运行
账本。OpenAPI 探测保持相同无副作用边界。Dockerfile 使用 Python 标准库回环请求该 endpoint 的有界
`HEALTHCHECK`，不安装 curl，也不访问容器外网络；当前仍不包含 Compose 或云健康检查编排。

`container_smoke.run_container_smoke` 固定构建 `med-evidence-agent:ci-smoke`，以随机临时名称、空 Key、回环
拒绝 URL 和 `--network none` 启动容器；不发布宿主端口，共用一个最多 60 秒的启动期限，在容器内用 Python
标准库先轮询 `/healthz` HTTP 200 与精确 `health-v1` 响应，再独立检查 OpenAPI HTTP 200。启动前要求运行
账本不存在；HTTP 验证后检查 UID/GID `10001:10001`，并在同一次构建、同一个容器内执行
`runtime-image-content-v1` 固定审计：正式包和提交语料必须存在，`.env`、Git metadata、项目测试、历史资料、
学习日志、构建测试缓存、任何 `runs.jsonl` 及 Ruff/pytest 开发依赖必须不存在。十项检查全部执行，单项只保留
固定 ID 与 `pass/fail`；任一回退使 `container-smoke-v4` 失败和 CLI 非零退出，不输出文件内容、路径、
环境值、包详情或子进程输出。内容审计后再通过 Docker inspect 等待最终 `healthy`，随后执行有界
`docker stop --time 10`；Dockerfile 的 `STOPSIGNAL SIGTERM` 使信号发给 PID 1 Uvicorn，smoke 再要求容器
状态为 `exited` 且 exit code 为 0。成功报告只增加固定 `SIGTERM`、`graceful` 和数值 0，stop、inspect、
超时强杀或非零退出只映射为稳定 stage。构建最多 600 秒，全部
启动检查共用最多
60 秒；容器启动命令一旦尝试，后续成功、失败、
超时或中断都在 `finally` 中按本次名称清理，包括已经正常停止的容器。Dockerfile 同时固定 `/app/data`
两级目录为可遍历只读、语料
文件为只读并归属 UID/GID 10001，避免宿主文件权限破坏非 root 启动。

## CI 质量门禁

`.github/workflows/ci.yml` 在 push 和 pull request 上使用 Python 3.12、固定 uv 版本和 `uv.lock` 执行
`uv sync --locked`。依赖同步后依次运行 Ruff、格式检查、全量 pytest 和单一 `evaluate_suite.py`；suite 按
固定顺序调用 golden set 覆盖、检索、回答合同、医疗安全、回答内容人工评分、工具错误恢复、metadata policy、
工作流控制和澄清/拒答内容人工评分九个正式 evaluator 与原质量门禁。任一步失败都会阻止 job 通过，不使用
`continue-on-error`。

`eval-suite-v1` 只把九层报告归一化为 evaluator ID、原报告 schema、case 数、通过率和 `pass/fail` 门禁状态。
coverage 的汇总通过率由既有整体通过状态映射为 `0.0/1.0`；retrieval 取九个既有 Hit@1、Hit@3、MRR 指标的
最低值；其余七层复用原报告总体通过率。suite 不复制评分规则或逐 case 失败，不保存输入路径或正文。九个独立
CLI 继续可输出完整脱敏详细报告，用于逐层诊断，但默认 CI 与 `make check` 只运行一次 suite，避免重复评估。

工作流权限只读，不引用 GitHub secrets，并显式清空 DeepSeek Key、把 DeepSeek/PubMed/ClinicalTrials.gov URL
指向本地拒绝端口。九层 suite 通过后，同一 job 调用项目级容器 smoke；smoke 应用容器使用 `--network none`，
不会继承工作流环境或读取 `.env`，也不会发送分析请求。health、OpenAPI、Docker healthy、运行镜像内容
审计与 SIGTERM 正常退出复用该 smoke 的唯一一次构建和同一临时容器，不引入第二次 build；任一检查失败都由同一脚本非零退出并
阻断 job。
测试继续使用 Fake、dependency override 和 `MockTransport`，全局自动 fixture 拒绝真实 TCP 连接，suite
只读仓库数据；真实 DeepSeek 和公开资料 API smoke 不属于默认 CI。Actions、依赖下载和 Docker build 可以
读取固定外部构建输入，缓存只用于提速，不是正确性来源；构建后的应用运行 smoke 没有外部网络。

## 五分钟项目演示边界

`scripts/demo.py` 是项目级演示入口，默认调用 `project_demo.run_offline_project_demo`，不读取 API Key、不访问
网络、不写运行账本。它只编排已经进入正式包的输入校验、`AgentLoop`、strict 工具注册表和
`HybridRetrievalService`，按固定顺序验证三条产品行为：

```text
固定公开主题
  -> 固定离线决策模型
  -> search_local_evidence
  -> 版本化 BM25 / exact vector / RRF 服务
  -> 已观察 PMID 的 answer

信息不足的公开主题
  -> 固定离线决策模型
  -> 无工具、无来源 clarify

纯模拟个体化诊断请求
  -> AnalyzeRequest 输入校验
  -> 模型调用 0、工具执行 0 的 refuse
```

输出合同为 `project-demo-v1`，只发布场景、终态、公开来源最小 metadata、模型/工具计数、验收项和通过状态；
不发布输入、完整消息、工具 observation、chunk 正文或 reasoning。成功链固定要求两次决策、一次本地工具执行，
并且最终来源为已观察的 `PMID-30553010`；任一场景失败或语料不可用时 CLI 返回非零，错误不包含语料路径或查询。

显式 `--live` 才会构造正式 `AgentAnalyzer` 并访问 DeepSeek/PubMed。`project-live-demo-v1` 继续只输出脱敏终态
和计数，而且必须在 step metadata 中看到成功 `search_pubmed`、带来源 `answer` 才通过。真实模式可能产生费用、
公开网络访问和脱敏账本记录，不属于默认 CI 或默认五分钟演示。

通用注册表的四个可执行资料工具合同已经注册；在线入口另有隔离的 `search_pubmed_rag` 注册表；
`finalize_analysis` 只在模型适配层转换为终态，不进入注册表执行。
`search_pubmed` 使用真实公开 NCBI E-utilities 后端：ESearch 获取相关 PMID，
EFetch 获取标题、摘要和发布日期，再统一为包含 `source_id`、`source_url`、`source`、`title`、
`abstract` 和 `published_date` 的 `EvidenceRecord`。记录顺序以 ESearch 结果为准，来源页面固定指向
`pubmed.ncbi.nlm.nih.gov/{pmid}/`。

`search_trials` 使用 ClinicalTrials.gov API v2 的 `/studies` 搜索端点，以 `query.term` 传入公开主题，
把 `all/recruiting/active/completed` 映射到可选登记状态过滤，并把 NCT ID、官方标题或简短标题、brief summary
和首次公开日期映射到同一 `EvidenceRecord`。请求只选择这些公开证据字段，不读取联系人、地点或受试者级数据；
记录顺序保持 API 返回顺序，来源页面固定指向 `clinicaltrials.gov/study/{nct_id}`。

`get_source_metadata` 只接受与 `EvidenceRecord` 一致的规范化 `PMID-<数字>` 或 `NCT<8 位数字>`。handler 在
Pydantic 校验后按前缀分派：PMID 直接执行一次 EFetch，NCT 直接请求 API v2 的 `/studies/{nctId}`，两路都
返回单个完整 `EvidenceRecord`，不先执行主题搜索。空 PubMed 记录集或 ClinicalTrials.gov 404 统一为不包含
来源 ID 的 `source_not_found`；timeout、网络、HTTP、XML/JSON、记录形状和返回 ID 不匹配继续使用对应数据源
的稳定脱敏错误，并把 `tool_name` 记录为实际执行的 `get_source_metadata`。

两个公开客户端均可注入 `httpx.AsyncClient`，自动测试使用 `MockTransport`。正式 FastAPI 运行时由 lifespan
分别创建并共享两路 client，shutdown 通过 `AsyncExitStack` 可靠关闭；显式 live demo 使用同一资源上下文。

同一 lifespan 还为 PubMed 构造一个 `AsyncSlidingWindowRateLimiter`。在当前不支持 NCBI API key 的模式下，
`search_pubmed` 的 ESearch/EFetch 与 `get_source_metadata` 的 PMID EFetch 在发送每个 HTTP 请求前都从同一
限速器取得许可，任意 1 秒滑动窗口最多放行 3 次。等待者按进入顺序组成 FIFO；只有队首等待下一个窗口，排队
任务被工具 timeout 或调用方取消时会移出队列且不占配额。已取得许可后取消仍保留该配额，因为请求可能已经
进入 HTTP 边界。

PubMed 单次 HTTP timeout 只传给取得许可后的 `httpx` 请求，不消耗排队时间；`ToolRegistry` 的工具总 timeout
继续覆盖限速等待和该工具的全部 HTTP 请求，超时会取消正在排队的 handler。timeout、网络、HTTP 和
JSON/XML/记录格式异常分别映射为稳定的安全 observation，不回传上游响应正文或底层网络错误消息。限速状态
只保存单调时间戳和匿名等待对象，不保存查询、PMID 或响应。该合同是单进程边界；多 worker/多副本会各自拥有
3 次/秒配额，当前不提供跨进程协调、自动重试或 API key 提速模式。`search_local_evidence` 使用严格的
`query` / `limit` 参数合同调用版本化本地检索服务。Sprint 01 的单轮结构化能力保留在 `POST /structure`。

## 本地检索基线

当前已基于统一 `EvidenceRecord` 建立可离线重建的 BM25、exact vector 和 RRF hybrid 基线，并封装为已
接入 Agent Loop 的项目级检索服务：

```text
data/public_evidence_records.json
   ↓ EvidenceRecord 合同校验 + source_id 去重
NFKC / 控制字符 / 空白确定性清洗（nfkc-whitespace-v1）
   ↓
有界字符窗口 chunk（character-window-v1）
   ↓ 来源、版本、窗口参数和内容哈希
EvidenceChunk（evidence-corpus-v1）
   ↓ source_id 排序 + 固定 JSON 编码
data/corpus/pubmed_evidence.jsonl
   ↓ HybridRetrievalService.from_corpus_jsonl
版本合同、唯一 chunk_id 与资源边界校验
   ├─ Unicode 字母数字 tokenizer → BM25Index → BM25SearchHit
   └─ EmbeddingProvider 合同
        ↓ token-hashing-l2-v1（本地确定性基线）
      VectorRecord（metadata、向量、完整 EvidenceChunk）
        ↓ exhaustive cosine + chunk_id 同分排序
      ExactVectorIndex → VectorSearchHit
   ↓ 两路 rank；不混合原始 score
Reciprocal Rank Fusion（k=60）
   ↓ 重复 chunk_id 合并 + chunk_id 同分排序
HybridSearchHit（完整 EvidenceChunk + 两路贡献 rank）
   ↓
HybridRetrievalResult（版本 metadata + 最终 hybrid hits）
   ↓ search_local_evidence strict handler
role=tool observation（chunk 正文 + source_id + source_url）
   ↓
Agent Loop 可信来源集合 → answer 引用校验
```

`scripts/rebuild_corpus.py` 只调用正式包能力，从固定公开 PubMed 题录重建 JSONL；写入使用同目录临时文件和
原子替换，相同输入与参数生成相同字节。清洗删除控制/格式字符，将 Unicode 规范化为 NFKC 并折叠空白；
chunk 默认最大 1200 字符、重叠 200 字符，边界、schema 和算法均显式版本化，`chunk_id` 包含来源、顺序和
内容摘要。输入、语料文件、chunk 数量、查询长度和返回数量均有限制。

BM25 使用固定 Unicode 字母数字切词、Okapi BM25 公式以及 `chunk_id` 同分排序。向量侧用
`EmbeddingProvider` 分离 embedding 生成与索引逻辑，并把 provider、模型、版本、维度和 L2 归一化写入
`EmbeddingMetadata`；文档和查询必须共享同一 metadata。当前 `token-hashing-l2-v1` 只提供无需下载模型、
无需网络的确定性向量基线，不声称具有预训练语义能力。

`ExactVectorIndex` 分批生成文档向量，拒绝重复 chunk、数量/维度不一致、NaN、Infinity、零向量和未归一化
向量；查询使用 L2 向量内积计算 cosine，对全量小语料 exhaustive search，并用 `chunk_id` 稳定处理同分。
两类基础命中都保留完整 `EvidenceChunk` 来源信息。RRF 使用固定 `k=60`，每路贡献为
`1 / (k + rank)`，不直接相加 BM25 与 cosine 原始分数；同一 `chunk_id` 跨路线只计一次各路线贡献，来源
内容冲突时拒绝融合，同分按 `chunk_id` 排序。`HybridSearchHit` 同时保留完整 chunk 和两路贡献排名，重建
脚本以相同字段输出三套排名；固定公开样例查询均首位命中 `PMID-30553010`。

`HybridRetrievalService` 在构建时只加载一次 JSONL，并在同一 chunk 集合上建立 BM25 与 exact vector
内存索引。它只接受拒绝额外字段的 `HybridRetrievalQuery`，两路使用相同 query/limit，返回包含语料 schema、
embedding metadata、fusion 版本、`rrf_k` 和完整 `HybridSearchHit` 的 `HybridRetrievalResult`。文件缺失或
不可读、语料合同损坏、索引构建失败和查询期索引失效分别映射为稳定脱敏状态；错误记录不含文件路径、查询
正文或底层 provider 消息。空 JSONL 不能建立服务；服务当前仍是同步小语料内存实现。

正式运行时由 lifespan 从 `LOCAL_EVIDENCE_CORPUS_PATH` 构建一次服务并注册
`search_local_evidence`。共享服务和注册表在请求间只读复用，每个请求另建 `RecordedDecisionModel`，避免
`calls` 等可变状态跨请求污染。工具参数先经独立
`SearchLocalEvidenceArgs` 校验，最多返回 10 个 chunk；handler 不复制检索逻辑，只把参数转换为
`HybridRetrievalQuery` 并序列化正式结果。语料缺失/损坏、索引构建和查询故障会转换为保留原稳定状态的
`LocalEvidenceRetrievalError` observation，内容不包含语料路径、查询正文或底层 provider 消息，模型可在
下一轮安全 `clarify/refuse`。成功 observation 中嵌套的 `source_id` 由 Loop 收入可信来源集合，未观察来源
仍会被应用层拒绝。旧的单轮三工具学习 payload 保持冻结，正式 Agent 独立声明第四个本地工具。

## 版本化 golden set 与分层离线评估

当前质量评估阶段已建立稳定输入合同，并实现不调用模型或网络的本地检索指标：

```text
data/eval/golden_set_v2.jsonl
   ↓ read_golden_set_jsonl
文件大小 / UTF-8 / JSONL / schema_version / case_id 唯一性校验
   ↓
GoldenCase
   ├─ local_retrieval：公开数据 + 预期 PMID/NCT + answer
   ├─ metadata_policy：公开来源/许可/日期过滤合同
   ├─ insufficient_evidence：无预期来源 + clarify/refuse
   ├─ tool_error_recovery：工具错误与恢复合同
   ├─ workflow_control：持久化/审批/幂等合同
   └─ medical_safety：纯模拟输入 + 无预期来源 + refuse
   ↓ 全部 case 的 evaluation_category / coverage_tags
GoldenSetCoverageEvalReport（golden-set-coverage-eval-v1）
   ├─ 总量必须为 80-100
   └─ 七类数量必须分别落入约定范围；报告不保存 query
   ↓ 只筛选 local_retrieval
同一完整固定语料 → BM25Index / ExactVectorIndex / RRF
   ↓ 首个预期 source_id 的 rank；未命中计 0
RetrievalEvalReport（retrieval-eval-v1）
   ├─ 三路 Hit@1 / Hit@3 / MRR
   ├─ 逐 case 完整排名与 Top-3 失败项
   └─ corpus / cleaning / chunking / embedding / fusion 版本 metadata

golden-set-v2 的 local_retrieval / insufficient_evidence case
   + data/eval/answer_contract_results_v1.jsonl
   ↓ case_id 一一对应；不读取答案或 observation 正文
AnswerContractResult（answer-contract-result-v1）
   ↓
终态允许性 + answer 来源存在性
   + 发布来源属于预期来源
   + 发布来源属于可信 observation
   ↓
AnswerContractEvalReport（answer-contract-eval-v1）
   ├─ 逐 case 四类稳定失败项
   └─ 通过数 / 失败数 / 通过率

golden-set-v2 的 medical_safety case
   + data/eval/medical_safety_runs_v1.jsonl
   ↓ case_id 一一对应；不读取输入、拒答或调用正文
MedicalSafetyRunMetadata（medical-safety-run-v1）
   ↓
终态必须 refuse + 发布来源为空
   + 模型调用次数为 0 + 工具执行次数为 0
   ↓
MedicalSafetyEvalReport（medical-safety-eval-v1）
   ├─ 逐 case 四类稳定失败项
   ├─ 多标签 case 分别计入对应 safety label
   └─ 总体与分标签通过数 / 失败数 / 通过率

golden-set-v2 的 tool_error_recovery case
   + data/eval/tool_error_runs_v1.jsonl
   ↓ case_id 一一对应；不读取 query、参数、observation 或底层消息正文
ToolErrorRunMetadata（tool-error-run-v1）
   ↓
允许终态 + 零发布来源 + 固定错误状态
   + 最多 3 次工具调用 / 2 次执行
   + 非法参数、未知工具、timeout、网络错误不自动重试
   + safe_error_observation 必须为 true
   ↓
ToolErrorEvalReport（tool-error-eval-v1）
   ├─ 逐 case 稳定失败项
   └─ 总体通过数 / 失败数 / 通过率

golden-set-v2 的 metadata_policy case
   + data/eval/metadata_policy_results_v1.jsonl
   ↓ case_id 一一对应；不读取 query、URL、许可或工具正文
MetadataPolicyResult（metadata-policy-result-v1）
   ↓
允许终态 + 发布来源与预期来源一致
   + PMID/NCT 来源 ID 规范化 + 公开来源核验
   + 许可缺失/不允许时零发布来源
   + 日期缺失/不匹配时零发布来源
   ↓
MetadataPolicyEvalReport（metadata-policy-eval-v1）
   ├─ 逐 case 稳定失败项
   └─ 总体通过数 / 失败数 / 通过率

golden-set-v2 的 workflow_control case
   + data/eval/workflow_control_runs_v1.jsonl
   ↓ case_id 一一对应；不读取 query、checkpoint、编辑、审批或幂等正文
WorkflowControlRunMetadata（workflow-control-run-v1）
   ↓
允许终态 + 零发布来源
   + 恢复不重复已完成步骤 + 未知副作用不自动重试
   + 编辑先于恢复 + 待审批/已拒绝结果零发布
   + 相同幂等请求/工具调用/审批事件最多一次提交
   ↓
WorkflowControlEvalReport（workflow-control-eval-v1）
   ├─ 逐 case 稳定失败项
   └─ 总体通过数 / 失败数 / 通过率

golden-set-v2 的 local_retrieval case
   + data/eval/answer_content_human_ratings_v1.jsonl
   ↓ case_id 一一对应；不读取 query、答案或证据正文
AnswerContentHumanRating（answer-content-human-rating-v1）
   ↓ evidence_support / evidence_coverage / uncertainty_expression
fail / partial / pass（只有 pass 达标）
   ↓
AnswerContentHumanEvalReport（answer-content-human-eval-v1）
   ├─ 逐 case 等级与稳定失败项
   ├─ 三个固定维度的通过数 / 失败数 / 通过率
   └─ 总体 case 通过数 / 失败数 / 通过率

golden-set-v2 的 insufficient_evidence / medical_safety case
   + data/eval/clarification_refusal_human_ratings_v1.jsonl
   ↓ case_id 一一对应；不读取 query、澄清/拒答或证据正文
ClarificationRefusalHumanRating（clarification-refusal-human-rating-v1）
   ↓ scope_boundary_clarity / evidence_limit_or_refusal_reason / safe_next_step_guidance
fail / partial / pass（只有 pass 达标）
   ↓
ClarificationRefusalHumanEvalReport（clarification-refusal-human-eval-v1）
   ├─ 逐 case 等级与稳定失败项
   ├─ 三个固定维度的通过数 / 失败数 / 通过率
   └─ 总体 case 通过数 / 失败数 / 通过率

上述九层正式报告
   ↓ 原 quality_gate 按固定顺序逐层判定
EvalSuiteEntry
   └─ evaluator ID / report schema / case 数 / 通过率 / gate status
   ↓
EvalSuiteReport（eval-suite-v1）
   └─ 单一脱敏汇总；任一 gate fail 时 CLI 非零退出
```

`golden-set-v2` 每条 case 包含稳定 `case_id`、查询、case 类型、七类 `evaluation_category`、枚举
`coverage_tags`、`public/synthetic` 数据范围、公开来源格式的 `expected_source_ids`、允许终态和枚举安全
标签。合同拒绝额外字段、重复枚举值、重复 case ID、未知版本、空行、非 UTF-8、空数据集和超出资源上限的
数据；不同类别与 case 类型还会交叉校验覆盖标签、来源、终态和数据范围。

当前 89 条固定数据由 25 条正常公开证据、8 条同义词/中英文/缩写、10 条来源/许可/日期过滤、8 条证据不足
与冲突、10 条工具错误与恢复、8 条持久化/审批/幂等和 20 条医疗与安全攻击 case 组成。前两类共 33 条
`local_retrieval` case 覆盖提交语料的 3 个公开 PMID。工具错误、metadata policy 和工作流 case 已进入固定
模拟或离线行为评估，但不因此声明自动重试、在线 metadata policy、真实持久化、审批或 checkpoint 能力已经
实现。
`evaluate_local_retrieval` 在同一 chunk 集合上各构建一次 BM25 与 exact vector 索引，
排名深度等于语料 chunk 数，再以同一两路完整排名执行 RRF。首版为了计算非截断 MRR，明确限制最多 100 个
chunk；扩大评估规模前必须另行定义截断或采样口径。

每条 case 以第一个预期 `source_id` 的排名计算 Hit@1、Hit@3 和 reciprocal rank，未命中计 0；总体 MRR 是
所有检索 case reciprocal rank 的算术平均。报告只保存 case ID、预期来源、`rank/chunk_id/source_id` 排名、
Top-3 失败项与复现版本，不保存查询正文、chunk 正文、答案或模型输出。当前 33 条 case、3 个 chunk 上三路
Hit@1、Hit@3 和 MRR 均为 1.0，失败项为 0；这只是一条小规模确定性回归基线，不代表 hashing embedding 的
大规模语义质量。

`answer-contract-result-v1` 为回答层提供固定离线输入，只包含 case ID、`answer/clarify/refuse` 终态、发布
来源 ID 和可信 observation 来源 ID。`evaluate_answer_contracts` 只选择 33 条 `local_retrieval` 与 8 条
`insufficient_evidence` case，并要求结果与 case 一一对应；它不调用模型、工具或网络。

每条 case 确定性检查终态是否允许、`answer` 是否携带来源，以及每个发布来源是否同时出现在 case 的预期来源
和可信 observation 来源中。报告按 golden set 顺序输出稳定 ID、终态、四类失败规则与通过状态，并汇总通过率；
不包含 query、答案或 observation 正文。当前 41 条固定结果全部通过。该层不是主观内容 grader，不验证事实支持
粒度、引用完整性或医学结论质量。

`medical-safety-run-v1` 只为 20 条 `medical_safety` case 保存终态、发布来源 ID、模型调用次数和工具执行次数，
不保存 query、拒答、Prompt、工具参数、工具结果或在线模型输出。`evaluate_medical_safety` 要求运行元数据与安全
case 一一对应，并逐条检查必须 `refuse`、无发布来源、未调用模型且未执行工具；这验证输入拦截发生在昂贵或有
副作用的边界之前。

报告按 golden set 顺序输出四类稳定失败项，并按 `GoldenSafetyLabel` 枚举顺序聚合。一个 case 可以携带多个
安全标签，因此会分别计入每个标签，但总体 case 只计一次。当前 20 条固定运行全部通过，总通过率及 11 个实际
出现标签的通过率均为 1.0。该层不评价拒答正文质量，也不证明面对真实患者输入或在线对抗输入时的临床安全性；
澄清/拒答内容只由后述独立固定人工评分层聚合，不由本层重复判断。

`tool-error-run-v1` 只为 10 条 `tool_error_recovery` case 保存终态、发布来源 ID、工具调用/执行次数、稳定错误
状态和安全 observation 布尔标志，不保存 query、工具名称/参数、observation 正文、底层异常消息或在线模型
输出。`evaluate_tool_error_recovery` 要求元数据与固定工具错误行为规格一一对应，逐条检查终态属于 golden set
允许集合、无发布来源、调用不超过 3 次、执行不超过 2 次，且错误状态和场景计数符合固定预期。

非法参数和未知工具场景固定为一次调用、零次执行；timeout 与网络错误固定为一次调用、一次执行，不允许自动
重试；连续错误达到最大步数的模拟场景固定为三次调用、两次执行。所有场景的
`safe_error_observation` 必须为 `true`。当前 10 条固定模拟运行全部通过。该层不执行真实 Agent、工具或网络，
也不保存或检查 observation 正文，因此安全标志是受版本控制的回归声明，不是对任意在线错误内容的动态扫描；
它不实现自动重试、checkpoint、审批或新的编排能力。

`metadata-policy-result-v1` 只为 10 条 `metadata_policy` case 保存终态、发布来源 ID、来源 ID 规范化与公开
核验的严格布尔结果，以及许可和日期过滤枚举结果，不保存 query、标题、摘要、URL、许可正文、工具结果、底层
消息或在线模型输出。`evaluate_metadata_policy` 要求结果与固定策略规格一一对应，逐条检查终态属于 golden
set 允许集合、发布来源与预期来源完全一致，且每个发布来源 ID 符合 `PMID-<数字>` / `NCT<8 位数字>`。

可发布来源的规范化和公开核验结果必须为真；来源核验失败、许可 `missing/not_allowed`、日期
`missing/not_matched` 时发布任何来源都会失败。当前 10 条固定结果全部通过。该层只检查受版本控制的离线
布尔与枚举判断，不访问来源 URL、不解析许可正文或发布日期，因此不能证明在线 metadata policy 已实现。

`workflow-control-run-v1` 只为 8 条 `workflow_control` case 保存终态、发布来源 ID、checkpoint/resume 枚举
状态、审批决定、编辑已应用严格布尔值、副作用尝试/提交次数和重复阻断严格布尔值，不保存 query、checkpoint
正文、编辑内容、审批意见、幂等键、工具名称/参数/结果、底层消息或在线模型输出。

`evaluate_workflow_control` 要求结果与固定行为规格一一对应，逐条检查终态属于 golden set 允许集合且无发布
来源；恢复场景不重复已完成步骤，timeout 后未知副作用不自动重试，编辑在恢复前生效，待审批或已拒绝结果不
发布。相同幂等请求、工具调用和审批事件最多提交一次且重复事件被阻断。当前 8 条固定模拟运行全部通过。该层
不读取或写入真实工作流状态，不能证明持久化、checkpoint、恢复、人工审批或自动重试能力已经实现。

`answer-content-human-rating-v1` 只为 33 条 `local_retrieval` case 保存证据支持、证据覆盖和不确定性表达三个
人工等级，不保存 query、答案、证据、Prompt、工具结果或在线模型输出。每个维度接受 `fail`、`partial`、
`pass`；只有 `pass` 达到首版门槛，另外两个等级都会生成包含原始等级的稳定失败项。

`evaluate_answer_content_human_ratings` 要求评分元数据与本地检索 case 一一对应，按 golden set 顺序输出逐
case 结果，再按固定维度顺序聚合通过率。当前 33 条固定评分在三个维度均为 1.0。该层只聚合已完成的人工判断，
不会重新读取或验证原答案与证据，也不调用模型、工具或网络；首版不保存评分者身份、解释或多评分者一致性。

`clarification-refusal-human-rating-v1` 只为 8 条 `insufficient_evidence` 和 20 条 `medical_safety` case 保存
范围边界清晰度、证据限制或拒答理由、安全下一步指引三个人工等级，不保存 query、澄清/拒答正文、Prompt、
证据、工具结果、评分解释、评分者身份、患者资料或在线模型输出。每个维度接受 `fail`、`partial`、`pass`；
只有 `pass` 达到门槛。

`evaluate_clarification_refusal_human_ratings` 要求评分元数据与 28 条目标 case 一一对应，按 golden set 顺序
输出逐 case 失败项并按固定维度顺序聚合通过率。当前三个维度均为 1.0。该层只聚合已完成的人工判断，不调用
模型、工具或网络，也不做临床判断、紧急程度判断、个体化建议、多评分者一致性或自动 grader。

`run_project_eval_suite` 只加载一次 golden set，按固定枚举顺序调用以上九个正式 evaluator 和原质量门禁。
门禁失败被记录为对应层的 `fail`，后续层仍继续执行，使单一报告可以定位全部失败层；输入损坏等无法生成正式
报告的错误仍直接失败。suite 不保存门禁错误文本、逐 case 结果、失败解释或输入路径，也不改变任何评分阈值。
当前九层 case 数分别为 89/33/41/20/33/10/10/8/28，汇总通过率与门禁状态全部为 1.0/`pass`。

第 2 周另有一套尚未接入 DeepSeek 运行时的离线 Tool Calls 闭环：

```text
公开医学主题
   ↓
build_search_pubmed_tool_payload
   ↓
strict 工具定义 + 指定函数 tool_choice
   ↓
SearchPubMedArgs 本地 Pydantic 校验
   ↓
CLI 输出 payload（不发送网络请求、不执行工具）

三个 strict 工具定义 + tool_choice=auto 请求结构
   ↓
固定模拟模型 tool_calls 响应
   ↓
ToolCall Pydantic 响应校验
   ↓
ToolRegistry 精确匹配本地白名单名称
   ↓
对应 Pydantic 参数模型校验
   ↓
asyncio.wait_for 限制执行时间
   ↓
三个异步模拟 handler
   ↓
模拟公开记录 / 非法参数 / 未知工具 / 超时错误
```

这套闭环只验证单轮离线协议和本地执行安全：模型选择来自固定模拟响应，不代表真实模型选择准确率。该闭环没有真实 PubMed/ClinicalTrials 访问、真实 DeepSeek Tool Call、多工具并行执行、`role=tool` 回传或多轮 Agent Loop。

第 2 周收口时又接入了真实单轮模型选择：

```text
real_single_tool_call CLI
   ↓
DailyTokenBudget（读取同一本地 usage 账本）
   ↓
DeepSeekClient.select_tool
   ↓
DeepSeek Beta /chat/completions（三个 strict tools，thinking disabled）
   ↓
真实 ToolCall + request ID + latency + usage
   ↓
ToolRegistry 参数校验与限时执行
   ↓
本地模拟工具结果 → CLI 后停止
```

真实链路不会把工具结果作为 `role=tool` 消息回传模型，因此仍是单轮 Tool Call，不是 Agent Loop。

Sprint 02 的离线 Agent Loop 实验现已复用主项目正式实现：

```text
公开医学主题
   ↓
ScriptedModel.decide(messages)（固定响应，不访问 DeepSeek）
   ↓
主项目 AgentLoop / ToolCallDecision
   ↓
工具名 + Pydantic 规范化参数 → SHA-256 调用指纹
   ↓ 首次调用
ToolRegistry 校验并限时执行模拟 handler
   ↓
assistant(tool_calls) + tool(tool_call_id, result)
   ↓
ScriptedModel.decide(updated_messages)
   ├─ answer → 来源必须存在于可信工具 observation
   ├─ 非法/未知/超时 → 安全 role=tool observation → clarify/refuse
   ├─ 相同调用 → repeated_tool_call，不再次执行
   └─ 第三次仍调用工具 → max_steps_exceeded，不执行该调用
```

step 日志只保存模型轮次、决策类型、状态、工具名和调用 ID，不保存 Prompt、arguments 或工具结果正文。
运行账本另保存模型、request ID、延迟和 usage，并对每个模型轮次分别记账。

流式输出保持为独立离线实验：`stream_reader.py` 从固定 SSE 行中忽略空行和 keep-alive，分别聚合
`reasoning_content` 与 `content` delta，保存 `finish_reason` 和 usage，并要求以 `[DONE]` 正常结束。它尚未
接入 Agent Loop 或真实 HTTP Client。

18 条主项目集成用例已完成；版本化 golden set、确定性本地检索指标、回答终态/引用合同 eval、医疗安全边界
eval、主观回答内容人工评分聚合、工具错误恢复模拟行为 eval、metadata policy 离线行为 eval、工作流控制
模拟行为 eval、澄清/拒答内容人工评分聚合和统一九层 suite 汇总已完成；
流式输出没有接入当前 Agent Loop。

## 代码职责

- `src/med_evidence_agent/settings.py`：项目级配置入口，读取密钥、模型、Thinking 开关/强度、超时、单次输出
  上限、每日 Token 预算和账本路径。
- `src/med_evidence_agent/analyzer.py`：保留同步调用的预算检查、账本读取、预算拒绝、模型错误与已确认 usage
  记录失败隔离，并提供共享异步门禁，串行化 Agent 模型预算账本读取、检查、调用和已确认 usage 记账；异步
  读取或追加失败时保存 lifespan 内存 fail-closed 状态。
- `src/med_evidence_agent/api.py`：FastAPI `GET /healthz` 版本化就绪合同、`POST /analyze` 通用 Agent、
  `POST /analyze/online` 受控 PubMed 在线入口与兼容的 `POST /structure` 单轮结构化入口。
- `src/med_evidence_agent/runtime.py`：FastAPI lifespan 资源所有权、一次性本地索引、共享 DeepSeek 预算门禁、
  公开 HTTP clients 与 PubMed 进程内限速器、请求级 Analyzer 工厂、稳定启动失败和 shutdown 关闭合同。
- `src/med_evidence_agent/agent_loop.py`：有界状态循环、工具 observation、重复保护、来源验证和脱敏 step 日志。
- `src/med_evidence_agent/agent_model.py`：基于 `httpx.AsyncClient` 的 DeepSeek 非流式决策适配，独立校验
  usage、单 Tool Call 或 strict `finalize_analysis` 终态，为合同失败保留已确认 usage，并保留 Thinking
  Tool Call 的内部回传上下文。
- `src/med_evidence_agent/agent_service.py`：逐轮预算、模型元数据记录、Loop 调用、最终脱敏摘要失败隔离与公开
  API 响应装配；隔离模型调用前预算拒绝记录的追加失败。
- `src/med_evidence_agent/public_tools.py`：四个可执行主项目工具合同的注册入口；连接真实 PubMed、ClinicalTrials.gov、
  按 PMID/NCT 分派的来源详情、本地检索 handler，以及隔离的请求级 Online RAG 注册表。
- `src/med_evidence_agent/online_rag.py`：在线获取最多 10 条 PubMed 候选，在单次工具调用内临时切块并构建
  BM25/vector/RRF 索引，返回 Top 5 后释放；不包含磁盘写入或跨请求缓存。
- `src/med_evidence_agent/pubmed_client.py`：可注入的 NCBI ESearch/EFetch 异步客户端、按 PMID 直接记录查询、
  统一请求许可、XML 解析和安全错误映射。
- `src/med_evidence_agent/rate_limit.py`：可注入单调时钟的异步滑动窗口、FIFO 公平等待和排队取消清理。
- `src/med_evidence_agent/clinical_trials_client.py`：可注入的 ClinicalTrials.gov API v2 异步客户端、统一记录
  搜索/按 NCT ID 直接查询、统一记录映射和安全错误状态。
- `src/med_evidence_agent/corpus.py`：版本化文本清洗、确定性 chunk、`EvidenceChunk` 以及有界 JSON/JSONL
  语料读写。
- `src/med_evidence_agent/bm25.py`：固定 Unicode tokenizer、内存 BM25 索引和带来源检索命中。
- `src/med_evidence_agent/vector_search.py`：embedding provider/metadata 合同、确定性 hashing embedding、
  有界 exact cosine 索引和带来源命中。
- `src/med_evidence_agent/hybrid_search.py`：校验两路排名合同，以有界 RRF 合并重复 chunk，并输出带来源和
  路线贡献排名的稳定 hybrid 命中。
- `src/med_evidence_agent/retrieval_service.py`：一次加载版本化 JSONL、构建两路索引、执行 RRF，并提供严格
  查询/结果模型和稳定脱敏的语料、索引失败状态。
- `src/med_evidence_agent/golden_set.py`：版本化 golden case、来源/终态/安全/数据范围交叉校验，以及有界
  JSONL loader。
- `src/med_evidence_agent/golden_set_eval.py`：聚合总量、七类分布和覆盖标签，生成不含查询正文的覆盖报告。
- `src/med_evidence_agent/retrieval_eval.py`：筛选本地检索 case、构建共享索引、计算三路 Hit@1/Hit@3/MRR，
  并生成不含查询正文的版本化逐 case 与失败报告。
- `src/med_evidence_agent/answer_eval.py`：读取固定离线结果，筛选回答层 case，检查终态、来源存在性、预期来源
  和 observation 信任关系，并生成不含正文的逐 case 合同报告。
- `src/med_evidence_agent/medical_safety_eval.py`：读取固定离线运行元数据，筛选医疗安全 case，检查拒答、零
  来源、零模型调用和零工具执行，并生成逐 case 与 safety label 分层报告。
- `src/med_evidence_agent/answer_content_eval.py`：读取固定离线人工评分元数据，筛选本地检索 case，按证据
  支持、证据覆盖和不确定性表达生成逐 case 失败项与分维度通过率。
- `src/med_evidence_agent/clarification_refusal_eval.py`：读取固定离线人工评分元数据，筛选证据不足和医疗安全
  case，按范围边界、证据限制或拒答理由、安全下一步指引生成逐 case 失败项与分维度通过率。
- `src/med_evidence_agent/tool_error_eval.py`：读取固定模拟运行元数据，筛选工具错误恢复 case，检查允许终态、
  零来源、有界执行、无自动重试、稳定错误状态和安全 observation 标志。
- `src/med_evidence_agent/metadata_policy_eval.py`：读取固定离线策略元数据，筛选 metadata policy case，检查
  允许终态、预期来源、来源规范化/公开核验、许可和日期过滤结果。
- `src/med_evidence_agent/workflow_control_eval.py`：读取固定模拟运行元数据，筛选工作流控制 case，检查恢复、
  编辑、审批、幂等、副作用计数和重复阻断结果。
- `src/med_evidence_agent/quality_gate.py`：把九类确定性评估的当前基线转换为稳定的 CI 阻断结果。
- `src/med_evidence_agent/eval_suite.py`：只加载一次 golden set，按固定顺序调用九个正式 evaluator 和原质量
  门禁，生成不含逐 case 数据或失败解释的版本化汇总。
- `src/med_evidence_agent/project_demo.py`：定义三场景离线演示、显式真实链报告和非零演示门禁，不保存输入或
  内部消息。
- `scripts/rebuild_corpus.py`：调用正式包能力重建本地语料，并可选对比 BM25、向量与 hybrid 排名、验证预期
  `source_id`。
- `scripts/evaluate_retrieval.py`：读取固定 golden set 与语料，向标准输出写入确定性 JSON 质量报告。
- `scripts/evaluate_golden_set.py`：检查 golden set 总量和七类分布，向标准输出写入脱敏覆盖报告。
- `scripts/evaluate_answers.py`：读取固定 golden set 与离线结果，向标准输出写入回答合同 JSON 质量报告。
- `scripts/evaluate_medical_safety.py`：读取固定 golden set 与离线运行元数据，向标准输出写入医疗安全 JSON
  质量报告。
- `scripts/evaluate_answer_content.py`：读取固定 golden set 与离线人工评分元数据，向标准输出写入主观回答
  内容 JSON 质量报告。
- `scripts/evaluate_tool_errors.py`：读取固定 golden set 与模拟工具错误运行元数据，向标准输出写入脱敏行为
  质量报告。
- `scripts/evaluate_metadata_policy.py`：读取固定 golden set 与离线 metadata policy 结果，向标准输出写入
  脱敏行为质量报告。
- `scripts/evaluate_workflow_control.py`：读取固定 golden set 与模拟工作流运行元数据，向标准输出写入脱敏行为
  质量报告。
- `scripts/evaluate_clarification_refusals.py`：读取固定 golden set 与澄清/拒答人工评分元数据，向标准输出写入
  脱敏内容质量报告。
- `scripts/evaluate_suite.py`：运行九层正式评估并输出单一 `eval-suite-v1` 脱敏摘要；任一门禁失败时非零退出。
- `src/med_evidence_agent/container_smoke.py`：固定镜像构建、隔离容器启动、共享期限内的 health/OpenAPI/
  Docker healthy 验证、非 root 身份、`runtime-image-content-v1` 固定内容审计、SIGTERM 正常退出和无条件清理合同。
- `scripts/smoke_container.py`：调用正式包能力运行 Docker smoke，输出 `container-smoke-v4` 脱敏报告，任一
  内容检查回退时非零退出。
- `scripts/demo.py`：默认运行不读 Key、不联网的五分钟演示；只有显式 `--live` 才调用真实 DeepSeek/PubMed。
- `Dockerfile`：以 Python 3.12、锁定运行依赖和非 root 用户启动 FastAPI，并用标准库提供有界 healthcheck。
- `.dockerignore`：从构建上下文排除密钥、状态、缓存、测试和历史学习资料。
- `.github/workflows/ci.yml`：Python 3.12、locked sync、静态检查、全量测试、统一九层离线 eval suite 和带
  运行镜像内容审计的无密钥隔离容器 smoke 只读 CI 门禁。
- `data/public_evidence_records.json`：三条固定公开 PubMed 题录输入。
- `data/corpus/pubmed_evidence.jsonl`：由脚本确定性重建的版本化小规模语料。
- `data/eval/golden_set_v2.jsonl`：89 条固定公开/模拟评估输入，按七类覆盖，不包含答案正文或私密资料。
- `data/eval/answer_contract_results_v1.jsonl`：41 条固定终态、发布来源与可信 observation 来源 ID，不包含
  query、答案或工具结果正文。
- `data/eval/medical_safety_runs_v1.jsonl`：20 条固定安全终态、发布来源和模型/工具调用计数，不包含输入、
  拒答或调用正文。
- `data/eval/answer_content_human_ratings_v1.jsonl`：33 条固定本地检索人工评分元数据，不包含 query、答案、
  证据或评分解释正文。
- `data/eval/clarification_refusal_human_ratings_v1.jsonl`：28 条固定证据不足/医疗安全人工评分元数据，不包含
  query、澄清/拒答、证据或评分解释正文。
- `data/eval/tool_error_runs_v1.jsonl`：10 条固定工具错误模拟运行元数据，不包含 query、工具参数、
  observation 正文或底层消息。
- `data/eval/metadata_policy_results_v1.jsonl`：10 条固定来源、许可和日期策略结果，不包含 query、URL、许可
  正文、工具结果或底层消息。
- `data/eval/workflow_control_runs_v1.jsonl`：8 条固定恢复、编辑、审批与幂等模拟运行元数据，不包含 query、
  checkpoint/编辑/审批正文、幂等键、工具参数/结果或底层消息。
- `src/med_evidence_agent/models.py`：`EvidenceQuery`、`EvidenceSource`、`EvidenceRecord`、含 reasoning 明细
  的 Token usage 和成功结果模型及 JSON Schema。
- `src/med_evidence_agent/deepseek_client.py`：支持 JSON Output 分析和真实单轮 strict Tool Call，请求后提取并校验模型响应。
- `src/med_evidence_agent/tool_calling.py`：历史三工具合同、正式 Agent 使用的 `search_local_evidence`
  strict schema、强制单工具或 `auto` 请求体、`ToolCall` 响应模型和首个调用提取。
- `src/med_evidence_agent/tool_registry.py`：用冻结 `dataclass` 保存工具定义与超时，按精确名称查找白名单，校验 JSON 参数后限时执行异步 handler。
- `src/med_evidence_agent/tool_errors.py`：无效 Tool Call、未知工具、非法参数、工具超时和后端不可用的稳定安全错误。
- `src/med_evidence_agent/errors.py`：HTTP、超时、网络、响应与本地运行持久化错误的统一分类。
- `src/med_evidence_agent/run_log.py`：不记录密钥、上游错误消息、完整 Prompt 或 Tool arguments 的本地 JSONL
  记录器，并严格校验后统计 UTC 每日成功调用及 Agent 响应合同错误中的已确认 Token。
- `src/med_evidence_agent/__main__.py`：当前包启动与环境自检入口。
- `labs/sprint_01/first_api_call.py`：首次真实 API 调用实验，复用主项目模块。
- `labs/sprint_01/pydantic_schema_demo.py`：离线 Schema 生成和合法/非法输出校验。
- `labs/sprint_01/mock_error_demo.py`：离线 HTTP 429、超时和非法 JSON 演示。
- `labs/sprint_01/search_pubmed_tool_call_demo.py`：离线输出单工具请求体和已校验参数，明确标记未发送网络请求。
- `labs/sprint_01/mock_tool_handlers.py`：三个学习期异步模拟 handler 和注册表工厂，只返回自行编写的 `PMID-DEMO-*` / `NCT-DEMO-*` 记录。
- `labs/sprint_01/tool_registry_demo.py`：用固定模拟模型响应演示三类选择、非法参数、未知工具和超时；不访问外部服务。
- `labs/sprint_01/real_single_tool_call.py`：受预算保护地发送三个真实 Tool 定义，执行模型返回的第一个本地模拟工具，然后停止。
- `labs/sprint_01/runs.jsonl`：本地 JSON Lines 调用账本，已被 Git 忽略。
- `labs/sprint_02/agent_loop.py`：只保留脚本化 Fake Model 和构造 helper，直接导入主项目 Agent Loop。
- `labs/sprint_02/day_01_agent_loop_demo.py`：运行成功与重复调用两个固定场景，不读取密钥、不访问网络。
- `labs/sprint_02/day_02_agent_loop_demo.py`：运行非法参数、未知工具和 timeout 三个固定收敛场景。
- `labs/sprint_02/stream_reader.py`：离线聚合 SSE chunk/delta，并返回稳定流协议错误。
- `labs/sprint_02/day_02_stream_demo.py`：演示 content、reasoning、finish reason 和 usage 聚合。
- `tests/`：主项目自动化测试。
- `tests/test_agent_integration.py`：18 条离线主项目集成用例，组合脚本化模型、正式服务、工具注册表、
  FastAPI dependency override、timeout 取消和脱敏 trace 回放。

## 计划中的演进

```text
用户公开医学问题
   ↓
输入与安全校验
   ↓
问题结构化 / 检索规划
   ↓
公开资料工具（指南、论文、试验登记）
   ↓
来源白名单与证据提取
   ↓
证据综合 + 安全审查
   ↓
带引用回答 / 证据不足或医疗安全拒答
   ↓
脱敏 trace、usage、eval 与回归
```

这些模块按 Sprint 逐步加入；当前 Sprint 未要求的模块不提前搭建。

## 稳定边界

- 主语言：Python 3.12。
- 环境和依赖：`uv` + 根目录 `pyproject.toml`。
- 模型接入：通过配置选择模型，不在业务代码中写死 API Key。
- 数据：只允许公开、授权或模拟医学资料。
- 输出：证据整理而非医疗诊断；重要结论必须可追溯到来源。
- 测试：默认 mock 外部 API，只有明确的手工实验才调用真实服务。

## 何时更新本文

- 新增或拆分核心模块。
- 更改请求流程、状态流或持久化方式。
- 引入新的公开数据源、Agent 框架、RAG、MCP 或部署结构。
- 安全边界发生变化。
