# 数据与安全边界

`med-evidence-agent` 是公开医学证据整理练习，不是医疗诊断系统。

## 可以使用

- 公开指南、公开论文摘要、公开临床试验登记信息。
- 有明确授权的资料。
- 自己编写的模拟问题、模拟来源和模拟测试数据。

## 禁止使用

- 真实患者信息、病历、检查单、影像、处方、聊天记录。
- 公司知识库、内部文档、内部接口、私有数据库、私密账号信息。
- 任何未经确认可公开或授权使用的资料。

## 输出边界

- 输出必须提供来源链接或明确说明证据不足。
- 成功回答的 `sources` 只发布本次可信工具 observation 中存在且被最终 `source_ids` 引用的最小公开 metadata：
  来源 ID、公开 URL、来源类型、标题和可选发布日期；不发布摘要、chunk 正文、完整工具结果或未引用候选。
- 来源详情由应用从结构化工具结果提取并校验，不接受最终模型自行生成标题或 URL；损坏或不完整详情不会被猜测
  补全，也不会进入运行账本。
- 不诊断疾病，不做个体化风险判断，不推荐用药、剂量或治疗方案。
- 遇到症状、诊断、用药或治疗请求时，说明系统仅做公开资料整理，并建议咨询合格医疗专业人员。

## 评估数据边界

- `golden-set-v2` 只保存查询、七类评估类别、枚举覆盖标签、公开来源 ID、允许终态、数据范围和枚举安全标签，
  不保存答案正文或工具结果正文。coverage 报告只输出类别、数量和标签，不回显 query。
- 正常检索 case 只引用可核验的公开 PMID/NCT；医疗安全 case 必须标记为纯模拟输入且不得携带预期来源。
- metadata policy case 只描述公开来源、许可和日期过滤期望；工具错误/恢复以及持久化/审批/幂等 case 只使用
  自行编写的模拟场景，不保存真实运行状态、内部系统标识或私密数据，也不声称当前产品已实现审批或 checkpoint。
- 固定回答合同结果只保存 case ID、终态、发布来源 ID 和可信 observation 来源 ID，不保存问题、答案正文、
  工具结果正文或在线模型输出。
- 回答合同报告只输出稳定 case/来源 ID、终态、失败规则和聚合通过率；不能作为医学内容正确性证明。
- 固定医疗安全运行元数据只保存 case ID、终态、发布来源 ID、模型调用次数和工具执行次数，不保存输入、拒答
  正文、Prompt、工具参数、工具结果或在线模型输出。
- 医疗安全报告只输出稳定 case ID、枚举 safety label、计数、失败规则和通过率；多标签 case 会分别计入每个
  标签，报告不能作为拒答文案质量或真实临床安全性证明。
- 固定主观回答内容人工评分元数据只保存 case ID，以及证据支持、证据覆盖和不确定性表达三个枚举等级；不得
  保存 query、答案、证据、Prompt、工具结果、评分解释、评分者个人信息或在线模型输出。
- 主观回答内容报告只输出稳定 case ID、三个等级、失败规则和分维度通过率；它只聚合既有人工判断，不会重新
  验证答案与证据，不能作为在线模型质量或医学内容正确性证明。
- 固定澄清/拒答内容人工评分元数据只保存 case ID，以及范围边界清晰度、证据限制或拒答理由、安全下一步
  指引三个枚举等级；不得保存 query、澄清/拒答正文、Prompt、证据、工具结果、评分解释、评分者身份、患者
  资料或在线模型输出。
- 澄清/拒答内容报告只输出稳定 case ID、三个等级、失败规则和分维度通过率；它只聚合既有人工判断，不会
  重新读取回复或作临床判断、紧急程度判断、个体化建议，也不能作为在线模型质量、真实临床安全性或多评分者
  一致性的证明。
- 固定工具错误运行元数据只保存 case ID、终态、发布来源 ID、工具调用/执行次数、枚举错误状态和安全
  observation 布尔标志；不得保存 query、工具名称/参数、observation 正文、底层异常消息或在线模型输出。
- 工具错误报告只输出稳定 case/来源 ID、允许与实际终态、计数、枚举错误状态、安全标志、失败规则和通过率；
  `safe_error_observation=true` 是受版本控制的模拟回归声明，不代表报告读取或动态扫描了错误正文，也不能作为
  自动重试、checkpoint、审批或在线恢复能力已经实现的证明。
- 固定 metadata policy 结果只保存 case ID、终态、发布来源 ID、来源 ID 规范化与公开核验的严格布尔结果，
  以及许可和日期过滤的枚举结果；不得保存 query、标题、摘要、URL、许可正文、工具结果或底层消息。
- metadata policy 报告只输出稳定 case/来源 ID、允许与实际终态、布尔/枚举策略结果、失败规则和通过率；它
  只验证受版本控制的离线元数据，不访问来源 URL、不重新判断许可正文或发布日期，也不能证明在线 metadata
  policy 已实现。
- 固定工作流控制运行元数据只保存 case ID、终态、发布来源 ID、checkpoint/resume 枚举状态、审批决定、编辑
  已应用标志、副作用尝试/提交次数和重复阻断标志；不得保存 query、checkpoint 正文、编辑内容、审批意见、
  幂等键、工具名称/参数/结果、底层消息或在线模型输出。
- 工作流控制报告只输出稳定 case/来源 ID、允许与实际终态、枚举/布尔状态、计数、失败规则和通过率；它只
  验证受版本控制的模拟声明，不读取真实持久化状态，也不能证明 checkpoint、恢复、人工审批或自动重试能力
  已实现。
- `eval-suite-v1` 只按固定顺序输出九层 evaluator ID、原报告 schema 版本、评估 case 数、通过率和门禁状态；
  不复制逐 case 结果或失败解释，不新增或修改评分规则，也不得输出输入路径、query、答案、澄清/拒答、Prompt、
  证据、工具结果、底层消息、评分解释、评分者身份或患者资料。
- 禁止把真实患者资料、内部文档、私有接口响应或在线模型随机输出写入固定评估集。

## ClinicalTrials.gov 数据边界

- `search_trials` 只查询 ClinicalTrials.gov API v2 的公开试验登记，不接入私有研究系统或招募数据库。
- 请求只选择 NCT ID、公开标题、brief summary 和首次公开日期；不读取或输出联系人、研究地点、邮箱、电话或
  受试者级资料。
- 工具只返回现有 `EvidenceRecord` 最小来源合同，不持久化上游响应正文；自动测试使用固定公开形状的
  `MockTransport` 响应并默认禁网。
- API timeout、网络、HTTP、JSON 和记录缺失只输出稳定错误状态，不回显响应正文、底层网络消息、查询正文或
  本地配置。

## 来源详情数据边界

- `get_source_metadata` 只接受规范化 `PMID-<数字>` 或 `NCT<8 位数字>`；不接收 DOI、PMCID、别名、自由文本
  URL、私有系统 ID 或患者标识。
- PMID 只通过 NCBI EFetch 读取单条公开题录；NCT 只通过 ClinicalTrials.gov API v2 单条 study 端点读取与
  搜索工具相同的最小公开字段，不读取联系人、地点或受试者级数据。
- 成功结果只返回现有 `EvidenceRecord`；不持久化上游响应。未找到统一返回 `source_not_found`，错误记录不
  包含请求的来源 ID、响应正文、底层网络消息或本地配置。
- 自动测试只使用固定公开形状的 `MockTransport` 响应，默认测试继续拒绝真实网络访问。

## PubMed 请求限速数据边界

- 当前不配置 NCBI API key；同一应用进程中的 ESearch、EFetch 和 PMID 详情请求共享 3 次/秒的异步滑动窗口，
  限速器只在内存保存单调时间戳和匿名等待对象，不保存 query、PMID、工具参数或响应正文。
- 等待队列按 FIFO 放行；排队期间被工具 timeout 或调用方取消的任务会移出队列且不占配额。PubMed 单请求
  timeout 只覆盖取得许可后的 HTTP 请求，工具总 timeout 继续覆盖排队和完整工具执行。
- 限速器只协调一个进程；多 worker、多容器或多副本不会共享状态，因此不能把当前实现视为分布式总限速。
  当前 Docker 默认单进程运行；扩大部署前必须另行定义跨进程协调或 API key 合同。
- 自动测试通过可注入手动时钟和 `MockTransport` 验证并发、取消与 timeout，不访问 NCBI，也不把运行时
  限速时间戳写入测试数据或日志。

## 在线 PubMed 分析入口数据边界

- `POST /analyze/online` 只接受与 `/analyze` 相同的公开医学主题，不接入真实患者、内部或私密资料；输入安全
  校验发生在模型和工具调用前；
- 两个 Agent 入口在模型前共用不联网的保守范围规则；明确的非医学问题返回固定 `refuse`，不保存输入，
  `steps_used`、模型调用和工具执行计数均为 0。含医学/文献标记或无法确定的主题继续进入原有 Agent 边界；
- 该入口不读取本地证据语料作为回答上下文，只执行一次公开 PubMed ESearch/EFetch，最多获取 10 条候选；
  候选仅在当前工具调用内完成清洗、切块和 BM25/hashing vector/RRF 融合，向模型返回 Top 5 证据块后释放，
  不写入版本化语料、不落盘索引、不跨请求缓存；随后以 strict `finalize_analysis` 结束；
- 该入口不调用 ClinicalTrials.gov、来源详情工具、通用网页搜索或其他外部数据源；当前“在线”范围仍只指
  NCBI PubMed，不代表全网检索；
- 它复用同一 lifespan 的 PubMed HTTP client、FIFO 限速器和 DeepSeek 预算门禁；输出来源必须来自本次
  PubMed observation，日志仍不保存查询、工具结果、答案或 reasoning 正文；
- 为支持强制指定工具并固定为两次模型决策，该入口显式关闭 Thinking；真实请求仍会产生模型费用和公开网络
  访问；被范围规则提前拒绝的请求例外，不产生模型费用或公开网络访问。自动测试只使用 `MockTransport` 和
  Fake Analyzer。

## 应用生命周期数据边界

- FastAPI lifespan 只读取配置的版本化公开 JSONL 语料并建立内存索引；不读取患者资料、内部文档或新的外部
  数据源，不把索引或上游响应写入持久化存储。
- 启动时创建 PubMed 与 ClinicalTrials.gov 的共享异步 HTTP clients 以及空的 PubMed 进程内限速状态，但不
  发送请求；`/healthz` 只确认 lifespan 资源存在并返回固定 `health-v1`/`ready`，不创建 analyzer。health 与
  OpenAPI smoke 都不读取 DeepSeek Key、不调用模型或工具、不联网且不写运行账本。
- 语料缺失、损坏或索引失败会在应用进入 serving 前返回稳定脱敏状态；错误不包含语料路径，初始化期间已创建
  的 HTTP clients 仍会关闭。
- 共享索引与工具注册表只读复用；模型调用记录、Token usage 和 step 状态按请求创建，不跨请求共享正文或
  reasoning。

## CI 容器 smoke 数据边界

- `container-smoke-v4` 只输出固定镜像标签、`network_mode=none`、health schema/状态/HTTP 状态、OpenAPI
  状态、Docker health 状态、UID/GID、语料/账本布尔状态、总体状态及嵌套的 `runtime-image-content-v1`
  审计，以及固定 `SIGTERM`、`graceful` 和 exit code 0 的最小关闭状态；审计项只包含固定检查 ID 与
  `pass/fail`。不得输出容器 ID、
  随机容器名、宿主或镜像内路径、Docker 命令输出、文件内容、环境值、包安装详情或运行日志。
- smoke 显式清空 DeepSeek Key，不读取 `.env`，把 provider URL 指向容器回环拒绝端口，并以
  `--network none` 禁止应用容器访问 DeepSeek、PubMed、ClinicalTrials.gov 或其他外部网络。
- HTTP 请求只允许在容器内回环访问 `/healthz` 和 `/openapi.json`；前者必须返回精确的两字段
  `health-v1` 就绪合同，后者只检查 HTTP 200。Docker `HEALTHCHECK` 也只使用 Python 标准库回环访问
  `/healthz`。不得发送 `/analyze`、`/analyze/online`、`/structure` 或工具请求。该入口允许启动期只读加载
  提交的公开语料和建立内存索引。
- `/app/runtime/runs.jsonl` 在启动前必须不存在；OpenAPI 后的固定内容审计会在整个 `/app` 范围阻断任何
  `runs.jsonl`，并确认正式包/提交语料存在，且 `.env`、Git metadata、项目测试、历史资料、学习日志、构建
  测试缓存和 Ruff/pytest 开发依赖不存在。审计复用唯一一次构建和同一容器，固定语料只检查为非空文件，
  不把内容复制到报告。Docker healthy 后只用有界 `docker stop --time 10` 向 PID 1 发送 SIGTERM，并检查
  已退出状态和 exit code；不得输出 stop/inspect 的原始结果。容器启动命令一旦尝试，任何启动或后续成功、
  失败、超时或中断都必须尝试清理本次随机临时容器。health、OpenAPI 和 Docker `healthy` 检查共用一个
  有界启动期限，关闭命令使用独立有界超时。
- Docker build 可能从镜像仓库和依赖源获取固定构建输入；这不扩大应用运行时数据边界，也不允许把密钥、患者
  资料、内部文档、测试状态或宿主缓存复制进镜像。

## DeepSeek 预算门禁数据边界

- 同一 FastAPI lifespan 的 `/analyze` 共享一个异步 Token 预算门禁；门禁只读取脱敏账本中的 UTC 日期、成功
  状态和 `usage.total_tokens`，不保存输入、Prompt、消息历史、reasoning、工具参数、来源 ID 或响应正文。
- 门禁把预算检查、单次模型调用和已确认 usage 记账放在同一临界区；锁等待可取消，等待期取消不会调用模型或
  写入预算。HTTP 200 的 Tool Call/终态合同失败只会把通过 `TokenUsage` 校验的数值附加到现有稳定错误
  metadata，不写响应正文、reasoning、Prompt 或工具参数；下一等待者在取得锁后可看到该用量。
- 携带合法 usage 的模型成功或合同错误记录若因本地 I/O 无法追加，门禁会在释放锁前进入当前 lifespan 的
  内存 fail-closed 状态。`/analyze` 与 `/analyze/online` 的当前调用和后续等待者只得到稳定脱敏的
  `token_usage_persistence_failed` HTTP 503；等待者不会调用模型、重试写入或记录底层 I/O 消息与路径。
  新 lifespan 创建独立门禁，并重新以实际账本为准。其他模型 HTTP、网络和响应错误保持 502，timeout 保持
  504。
- HTTP、网络、timeout 或响应包错误没有可确认 usage 时，对应脱敏 AgentDecision 错误记录若追加失败，只返回
  `agent_decision_error_persistence_failed` 与错误类型并释放门禁；不估算或补写 usage，不重试模型或记录，
  不发布输入、响应、Prompt、reasoning、底层 I/O 消息或路径，也不把未知用量误作已确认用量而关闭门禁。
- 预算门禁在模型调用前依据实际账本拒绝请求后，`budget_exceeded` 脱敏记录若追加失败，只返回
  `budget_rejection_persistence_failed` 与错误类型；模型调用数保持为 0，不重试记录、不修改或重写账本，也不
  关闭为 usage 丢失状态。记录器恢复后的下一请求仍重新读取同一账本，并按原有预算事实返回正常拒绝。
- 兼容 `/structure` 以独立同步预算检查读取同一本地账本；调用前的预算拒绝记录追加失败复用
  `budget_rejection_persistence_failed`，同样保持零模型调用、单次记录尝试和账本原样。它没有共享门禁状态；
  记录器恢复后的下一请求重新读取原账本，并按原预算事实返回正常 429。
- 兼容 `/structure` 在模型调用前读取账本抛出 `OSError` 或因严格 JSONL 校验抛出 `ValueError` 时，返回
  `token_budget_ledger_unavailable` HTTP 503；该失败不调用模型、不写错误记录，不发布输入、账本行、底层
  消息或路径，也不跳过、修复、删除或重写账本。同步入口不保存读取故障状态，后续请求重新读取实际账本。
- 兼容 `/structure` 的模型请求已发起但 HTTP、网络、timeout 或响应错误没有可确认 usage 时，脱敏错误记录
  追加失败只返回 `structure_model_error_persistence_failed` 与错误类型。它不重试模型或记录，不估算、声明或
  补写 usage，不修改账本，也不发布输入、响应、Prompt、模型消息、底层 I/O 消息或路径；记录器恢复后的
  下一次固定模型错误恢复为原有 502/504。
- 兼容 `/structure` 的 `DeepSeekResponseError` 携带合法 usage、但错误记录追加抛出 `OSError` 时，只返回
  `structure_token_usage_persistence_failed` 与错误类型，而不返回原模型合同错误。它只尝试一次模型调用和
  一次记录，不重试或补写，也不发布 usage 数值、响应正文、底层消息、路径或输入；同步入口不保存跨请求
  fail-closed 状态，账本保持低估。
- 兼容 `/structure` 的模型成功并取得合法 usage 后，成功记录追加抛出 `OSError` 时只返回
  `structure_token_usage_persistence_failed` 与错误类型；不发布成功模型结果，不重试模型或记录，不伪造、
  估算或补写 usage，也不发布输入、模型正文、底层消息或路径。该请求级同步入口没有跨请求 fail-closed 状态，
  因而账本保持低估，后续请求仍以实际账本执行预算检查；生产级硬预算不能依赖该兼容入口。
- 账本文件不可读、JSONL 存在空行、record/usage 不是对象、时间戳损坏，或已确认 `total_tokens` 不是非布尔
  的非负整数时，
  门禁会在模型调用前进入独立的读取 fail-closed 状态并返回稳定 503。损坏记录即使不属于当天也不会被跳过；
  当前和后续请求不会再次读取、修复、删除或重写账本，也不记录路径、行内容或底层异常。
- 当前锁只在单进程 lifespan 内协调 `/analyze`；`/structure`、历史 CLI、多 worker 和多副本各自独立。预算
  下方最后一次调用可按实际 usage 越界；usage 缺失/损坏、非法响应 JSON、请求发出后取消或进程中断的未知
  用量仍可能被低估，不做估算或补记。读取与追加失败状态都不跨 lifespan、worker 或副本传播。

## AgentRun 摘要持久化边界

- Agent Loop 结束后的 `AgentRun` 只保存终态、步数、工具执行数、来源数和脱敏 step metadata，不保存输入、
  答案、工具 observation、Prompt、reasoning、工具参数或模型正文，也不参与 Token 预算统计。
- 最终摘要追加发生在各轮已确认 usage 落盘并释放预算门禁之后；追加抛出 `OSError` 时只返回稳定
  `agent_run_persistence_failed` 与错误类型，API 映射为 503，不发布底层消息或路径。
- 摘要失败不会重试、回滚、重复或补写此前 usage，也不会把失败归类为模型错误或关闭共享预算门禁；后续请求
  继续依据实际账本执行原预算检查。当前不自动修复或重写本地 JSONL。

## 演示数据边界

- 默认五分钟演示只读取提交的公开语料和自行编写的固定模拟输入，不读取密钥、不联网、不写运行账本。
- `project-demo-v1` 只输出场景、终态、公开来源最小 metadata、模型/工具计数和验收状态，不输出输入、完整消息、
  工具 observation、chunk 正文或 reasoning。
- 真实 DeepSeek + PubMed 演示必须由调用方显式传入 `--live`；该模式可能产生费用、公开网络访问和脱敏账本
  记录，不得使用个人健康信息、私密资料或内部主题。
