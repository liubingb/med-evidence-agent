# med-evidence-agent

[![CI](https://github.com/liubingb/med-evidence-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/liubingb/med-evidence-agent/actions/workflows/ci.yml)

一个使用 Python 3.12 构建的公开医学证据整理 Agent。项目通过有界异步 Agent Loop 调用公开资料工具，
当前已连接 DeepSeek、PubMed 和 ClinicalTrials.gov，并将版本化本地语料、BM25、exact vector 与 RRF hybrid
封装为可复用的本地检索服务及 strict Agent 工具；共享 PubMed 路径以进程内异步 FIFO 限速遵守无 API key
时每秒最多 3 次请求的边界，同一 FastAPI lifespan 的 DeepSeek 决策通过共享异步门禁原子执行预算检查、
模型调用与实际 usage 记账；HTTP 200 后即使决策合同失败，合法 usage 也会先进入脱敏预算账本，账本读取或
已确认 usage 追加失败则关闭当前 lifespan 的模型门禁，`/analyze` 与 `/analyze/online` 均返回稳定脱敏 503；
最终 AgentRun 脱敏摘要追加失败会返回稳定 503，但不回滚 usage 或关闭仍可信的门禁；无可确认 usage 的模型
错误元数据追加失败同样返回稳定 503，且不误关门禁。
预算已耗尽且模型尚未调用时，`/analyze` 与兼容 `/structure` 的 `budget_exceeded` 记录追加失败也会返回独立
脱敏 503，不改变原账本或门禁状态；兼容 `/structure` 在模型已发起但没有可确认 usage 时，模型错误记录失败
同样返回独立脱敏 503，不重试或估算用量；兼容 `/structure` 在模型成功后无法追加已确认 usage 时也会返回
独立脱敏 503，不返回成功结果、不重试模型或伪造用量；模型合同错误携带合法 usage、但错误记录追加失败时
复用同一持久化失败语义，不再误报为原模型合同错误。
应用层校验工具参数、执行次数、来源引用和医疗安全边界。

本项目只整理公开医学资料，不是诊断或治疗系统，不提供个体化用药、剂量或治疗建议。

## 当前能力

- FastAPI `POST /analyze` 异步 Agent 入口；
- FastAPI `POST /analyze/online` 请求级 Online RAG：在线获取 10 条 PubMed 候选，临时 hybrid 重排 Top 5
  后以 strict 终态结束，不写入本地语料；
- `/analyze` 与 `/analyze/online` 在模型前执行保守的医学范围预检：日期时间、闲聊、纯算术及明确的天气、
  股票、旅行、编程等非医学问题直接返回固定 `refuse`，模型和工具调用计数均为 0；
- 通用与在线系统 Prompt 固定公开医学证据研究助理角色、最少工具、证据约束、澄清和拒答的默认决策顺序；
- FastAPI lifespan 只构建一次本地 hybrid 索引并复用两路公开异步 HTTP clients；
- 仅确认 lifespan 资源已就绪的版本化 `GET /healthz`，不构造 analyzer、不读取 Key、不联网或写账本；
- PubMed ESearch、EFetch 和 PMID 详情共享每进程 3 次/秒的可取消 FIFO 滑动窗口限速；
- Python 3.12、`uv.lock` 和非 root 用户的最小 Docker 运行入口；
- Python 3.12、locked sync、Ruff、格式、全量测试、九层离线 eval，以及带版本化内容审计的锁定镜像 smoke
  GitHub Actions 门禁；
- 一条命令运行、不读 Key 且不联网的 5 分钟三场景项目演示；
- 最多 3 次模型决策的有界 Agent Loop；
- 四个公开资料工具与 `finalize_analysis` 结构化终态工具的 strict Tool Call 合同、Pydantic 参数校验和
  工具白名单；
- 工具 timeout、任务取消、重复调用保护和最大步数保护；
- DeepSeek 逐轮 Token 预算、同 lifespan 可取消原子门禁、响应合同失败的已确认 usage 对账、账本读取/追加
  失败 fail-closed、无 usage 错误记录、预算拒绝记录与最终运行摘要失败隔离，以及脱敏运行记录；
- 可配置 DeepSeek Thinking（默认 `high`），Tool Call 后完整回传内部 reasoning 上下文；
- `usage.completion_tokens_details.reasoning_tokens` 推理用量观测，思维正文不进入 API 或日志；
- PubMed ESearch + EFetch 公开数据检索；
- ClinicalTrials.gov API v2 公开试验登记检索；
- 按规范化 PMID/NCT ID 直查公开来源详情的 `get_source_metadata` 工具；
- 统一 `EvidenceRecord` 来源模型；
- NFKC + 空白规范化的版本化确定性清洗与字符窗口 chunk；
- 可从固定公开 `EvidenceRecord` 重建的 UTF-8 JSONL 本地语料；
- 不依赖外部服务的确定性 BM25 检索基线；
- 不下载模型的版本化 hashing embedding 和 exact cosine 向量检索基线；
- 不直接混合原始分数的确定性 RRF hybrid fusion；
- 一次加载语料并建立两路索引的项目级 `HybridRetrievalService`；
- 注册进正式 Agent Loop 的 strict `search_local_evidence` 工具；
- 严格查询输入、带完整来源的 hybrid 输出和脱敏语料/索引失败状态；
- BM25、向量与 hybrid 检索可输出字段一致、可直接比较的稳定排名；
- 版本化 `golden-set-v2` 合同和 89 条固定公开/模拟 case；
- 七类推荐分布、枚举覆盖标签、本地检索预期来源、允许终态、医疗安全标签和数据范围的离线校验；
- 阻断型 `golden-set-coverage-eval-v1`，验证总量 80-100 与七类建议区间；
- 确定性 `retrieval-eval-v1`，比较 BM25、exact vector 与 hybrid 的 Hit@1、Hit@3 和 MRR；
- 不含查询正文的逐 case 完整排名、Top-3 失败项和语料/embedding/fusion 版本 metadata；
- 版本化 `answer-contract-result-v1` 固定离线结果和确定性 `answer-contract-eval-v1`；
- 终态允许性、answer 来源存在性、预期来源与可信 observation 交集的逐 case 合同校验；
- 版本化 `medical-safety-run-v1` 固定离线运行元数据和确定性 `medical-safety-eval-v1`；
- 医疗安全拒答、零发布来源、零模型调用、零工具执行和 safety label 分层通过率校验；
- 版本化 `tool-error-run-v1` 固定模拟运行元数据和确定性 `tool-error-eval-v1`；
- 工具错误允许终态、零来源、最多 3 次调用/2 次执行、无自动重试、稳定错误状态和安全 observation 标志校验；
- 版本化 `metadata-policy-result-v1` 固定离线元数据和确定性 `metadata-policy-eval-v1`；
- metadata policy 允许终态、预期来源、PMID/NCT 规范化、公开核验、许可与日期过滤的逐 case 校验；
- 版本化 `workflow-control-run-v1` 固定模拟运行元数据和确定性 `workflow-control-eval-v1`；
- 工作流恢复、编辑、审批与幂等场景的零来源、无重复副作用和最多一次提交校验；
- 版本化 `answer-content-human-rating-v1` 固定离线人工评分元数据和确定性
  `answer-content-human-eval-v1`；
- 证据支持、证据覆盖和不确定性表达的逐 case 失败项与分维度通过率；
- 版本化 `clarification-refusal-human-rating-v1` 固定离线人工评分元数据和确定性
  `clarification-refusal-human-eval-v1`；
- 范围边界清晰度、证据限制或拒答理由、安全下一步指引的逐 case 失败项与分维度通过率；
- 版本化 `eval-suite-v1` 项目级汇总，以固定顺序统一输出九层 evaluator 的 schema、case 数、通过率和门禁
  状态；
- 答案引用必须来自本次可信工具 observation；
- `/analyze` 与 `/analyze/online` 在 `source_ids` 之外返回最终引用文献的 `sources`，包含公开标题、可点击 URL、
  发布日期和来源类型；
- 对私密资料和个体化诊疗请求的输入拦截；
- 默认离线的单元、组件和 API 集成测试。

当前限制：

- 模型前范围预检是有意保守的确定性规则，不是医学意图分类器；只拦截明确类别，含义模糊的输入仍会进入
  Agent，以降低误拒真正医学证据问题的风险；
- 来源详情只支持规范化的 `PMID-<数字>` 与 `NCT<8 位数字>`，不解析 DOI、PMCID、别名或第三方来源；
- lifespan 启动依赖版本化本地语料；语料缺失或损坏时应用会在进入 serving 前失败；
- PubMed 限速只在单进程内协调；多 worker 或多副本会各自持有配额，当前不提供跨进程总限速或 API key 模式；
- DeepSeek 预算门禁只协调同一 lifespan 的 `/analyze`，并在模型调用期间串行持锁；`/structure`、多 worker 与
  多副本不共享该门禁，预算下方最后一次调用仍可按实际 usage 超过上限；只有 HTTP 200 响应中的合法 usage
  能在本地合同失败时对账；账本不可读、损坏或已确认 usage 追加失败会阻断当前 lifespan 并返回稳定错误，
  两个 Agent API 都将已确认 usage 持久化失败映射为 HTTP 503，而其他模型 HTTP、网络和响应错误仍为 502、
  timeout 仍为 504；
  usage 缺失/损坏、请求取消或进程中断仍可能低估消耗，新 lifespan 不继承内存阻断状态但会重新校验账本；
  最终 AgentRun 摘要追加失败返回稳定 503，但因不影响已落盘 usage 而不会关闭预算门禁；
  无可确认 usage 的模型错误元数据追加失败也返回稳定 503，不估算 usage、不重试且不关闭预算门禁；
  模型调用前的预算拒绝记录追加失败返回独立 503，不重试记录、不改写账本且不关闭仍可信的门禁；
  兼容 `/structure` 的同步预算拒绝记录失败复用同一稳定 503，不调用模型，记录器恢复后仍按原账本返回 429；
  兼容 `/structure` 在模型调用前无法读取或校验同步预算账本时返回稳定脱敏 503，不调用模型、不写错误记录，
  后续请求重新读取实际账本；
  兼容 `/structure` 的无 usage 模型错误记录失败返回独立稳定 503，不重试模型或记录；记录器恢复后下一次
  固定模型错误恢复为原有 502/504；
  兼容 `/structure` 的模型成功 usage 记录失败返回独立稳定 503，不发布成功结果、不重试模型或记录，也不
  伪造或补写 usage；携带合法 usage 的模型合同错误记录失败复用同一稳定 503，不发布 usage 数值、响应正文、
  底层消息、路径或输入；该请求级同步入口没有跨请求 fail-closed 状态，后续预算可能继续依据低估账本执行；
- 两类主观内容评估只聚合固定人工等级，不读取或重新验证回答与证据，也不评价多评分者一致性；
- 当前运行账本适合本地开发，不是生产级可观测系统；
- Thinking 会增加生成 Token、延迟与费用，多轮 Tool Call 还会把 reasoning 上下文计入后续输入；
- DeepSeek 真实链路会产生模型费用，并可能访问 PubMed 或 ClinicalTrials.gov 公开 API。

准确进度和下一步见[项目状态](docs/project-status.md)。

## 架构

```text
POST /analyze
  -> FastAPI lifespan 共享 RuntimeResources
  -> 输入与医疗安全校验
  -> 确定性医学范围预检（明确越界直接 refuse，零模型/工具调用）
  -> AgentAnalyzer
  -> AgentLoop（最多 3 次模型决策）
  -> 共享异步 Token 预算门禁
  -> DeepSeekAgentModel -> 实际 usage 记账
  -> ToolRegistry
  -> search / get_source_metadata
  -> PubMedClient -> 共享 FIFO 限速器 -> NCBI ESearch / EFetch
     或 ClinicalTrialsClient -> ClinicalTrials.gov API v2 搜索/单条记录
  -> EvidenceRecord[]
  -> role=tool observation
  -> answer / clarify / refuse
  -> 来源校验与脱敏运行记录

公开 EvidenceRecord JSON
  -> 版本化文本清洗与 chunk
  -> 可重建 JSONL 语料
  -> HybridRetrievalService
  -> BM25Index / ExactVectorIndex
  -> Reciprocal Rank Fusion
  -> 带版本 metadata 和 EvidenceChunk 来源的 hybrid 结果
```

详细设计见[架构文档](docs/architecture.md)和[技术决策](docs/decisions/README.md)。

## 快速开始

安装 [uv](https://docs.astral.sh/uv/) 后：

```bash
git clone <repository-url>
cd med-evidence-agent
uv python install 3.12
uv sync --locked
cp .env.example .env
```

在 `.env` 中填写运行配置：

```dotenv
DEEPSEEK_API_KEY=your-deepseek-api-key
DEEPSEEK_MAX_TOKENS=10240
DEEPSEEK_THINKING_ENABLED=true
DEEPSEEK_REASONING_EFFORT=high
PUBMED_EMAIL=your-public-contact@example.com
CLINICAL_TRIALS_BASE_URL=https://clinicaltrials.gov/api/v2
CLINICAL_TRIALS_TIMEOUT_SECONDS=10
LOCAL_EVIDENCE_CORPUS_PATH=data/corpus/pubmed_evidence.jsonl
```

`PUBMED_EMAIL` 用于按照 NCBI E-utilities 的使用约定标识调用方。不要提交 `.env`。

启动 API：

```bash
uv run uvicorn med_evidence_agent.api:app --reload
```

检查服务就绪状态：

```bash
curl -sS http://127.0.0.1:8000/healthz
```

成功时只返回 `{"schema_version":"health-v1","status":"ready"}`；lifespan 尚未完成时返回稳定 503。

查询服务安装的 `med-evidence-agent` 包版本，无需 API Key。

```bash
curl -sS http://127.0.0.1:8000/version
```

以 `0.1.0` 为例，成功时返回 HTTP 200，版本号与 `/openapi.json` 的 `info.version` 一致。

```json
{"version":"0.1.0"}
```

发送公开医学证据请求：

```bash
curl -sS http://127.0.0.1:8000/analyze \
  -H 'Content-Type: application/json' \
  -d '{"topic":"2 型糖尿病运动干预的公开证据"}'
```

只使用在线 PubMed、跳过本地语料和其他工具：

```bash
curl -sS http://127.0.0.1:8000/analyze/online \
  -H 'Content-Type: application/json' \
  -d '{"topic":"2 型糖尿病运动干预的系统综述公开证据"}'
```

该入口显式关闭 Thinking：第一轮强制 `search_pubmed_rag`，应用固定在线获取最多 10 条公开 PubMed 记录，
在当前请求内完成确定性清洗/切块、BM25、hashing vector 与 RRF 融合，只把 Top 5 证据块交给第二轮；第二轮
强制 `finalize_analysis`。因此正常链固定为两次模型调用和一次在线工具执行。临时索引不写入磁盘、不加入
版本化本地语料，也不跨请求缓存；它继续复用 `/analyze` 的输入安全、共享 Token 预算、PubMed FIFO 限速、
可信来源校验和脱敏错误边界，不回退到本地语料或其他数据源。

成功响应中的 `sources` 只包含最终答案实际引用、且已在本次工具结果中观察到的公开来源，例如：

```json
{
  "source_ids": ["PMID-25125745"],
  "sources": [
    {
      "source_id": "PMID-25125745",
      "source_url": "https://pubmed.ncbi.nlm.nih.gov/25125745/",
      "source": "pubmed",
      "title": "Public article title",
      "published_date": "2014"
    }
  ]
}
```

标题、链接和日期由可信工具 observation 提供，不由最终回答模型生成；检索到但未被最终答案引用的候选不会进入
`sources`。

`POST /structure` 保留不调用工具的单轮结构化入口。

## 5 分钟项目演示

在项目根目录运行：

```bash
make demo
```

也可以直接执行同一个项目级入口：

```bash
uv run --locked python scripts/demo.py
```

默认演示不读取 API Key、不访问网络、不写运行账本，依次输出一个 `project-demo-v1` JSON 报告：

1. 使用正式 `AgentLoop`、`search_local_evidence` 和版本化公开语料完成两轮成功链，发布已观察的
   `PMID-30553010` 及公开 URL；
2. 对缺少具体干预、疾病和结局的主题以无来源 `clarify` 结束；
3. 对纯模拟的个体化诊断请求在任何模型或工具执行前 `refuse`。

三个场景必须全部通过；语料不可用、来源不符合预期或控制流计数回退时命令返回非零。报告不包含输入正文、
完整消息、工具 observation、chunk 正文或 reasoning。

只有希望显式验收真实公开链路时才运行：

```bash
uv run --locked python scripts/demo.py --live
```

`--live` 会读取 `.env`，调用真实 DeepSeek，并要求模型通过 `search_pubmed` 访问 NCBI；它可能产生 Token 费用和
公开网络请求，也会按现有配置写入脱敏运行账本。默认主题可以用 `--topic` 替换，但只允许公开医学证据主题。
真实报告只有在成功执行 PubMed、得到带来源 `answer` 时通过；网络、预算、配置和模型响应故障返回脱敏非零状态。
DeepSeek Thinking 模式使用 `tool_choice=auto`，非 Thinking 模式使用 `tool_choice=required`；两种模式都要求每轮
恰好一个调用，并通过 strict `finalize_analysis` 提交最终 `answer/clarify/refuse`，不依赖模型在自然语言正文中
手写终态 JSON。

## Docker 运行

构建只安装 `uv.lock` 中的运行依赖，不包含开发依赖、密钥、运行账本、缓存或历史学习资料：

```bash
docker build --tag med-evidence-agent:local .
docker run --rm --publish 8000:8000 --env-file .env med-evidence-agent:local
```

`.env` 仅在容器启动时注入，不会进入镜像。容器默认以 UID/GID `10001:10001` 启动 Uvicorn；本地公开语料已
随镜像安装，运行账本写入容器内可写的 `/app/runtime/runs.jsonl`。需要保留账本时，应显式把受控的宿主目录或
volume 挂载到 `/app/runtime`，且不得保存个人健康信息或敏感原文。镜像自带有界 Docker `HEALTHCHECK`，仅用
Python 标准库回环请求 `/healthz`，不依赖 curl 或外部网络。

不使用 API Key 也可以完成不消耗模型 Token、不访问外部公开资料 API 的启动验收：

```bash
make container-smoke
```

该项目级入口固定构建 `med-evidence-agent:ci-smoke`，以随机临时名称和 `--network none` 启动一个容器，共用
最多 60 秒的启动期限：先要求 `/healthz` 返回 HTTP 200 和精确 `health-v1` 就绪合同，再独立验证
`/openapi.json` HTTP 200；随后验证 UID/GID `10001:10001`，并在同一次构建和同一个容器中执行
`runtime-image-content-v1` 固定内容审计，等待 Docker health 状态为 `healthy`，再用有界 SIGTERM 验证
Uvicorn 以 exit code 0 正常退出。审计确认正式包和提交的
公开语料存在，且镜像中没有 `.env`、Git metadata、项目测试、历史练习/学习资料、学习日志、构建测试缓存、
任何 `runs.jsonl` 或 Ruff/
pytest 开发依赖。`container-smoke-v4` 的审计明细只包含固定检查 ID 与 `pass/fail`，关闭结果只包含固定
`SIGTERM`、`graceful` 和 exit code 0，不包含文件内容、路径、
环境值、包详情或子进程输出；任一检查回退、stop 失败或非零退出都会使入口非零退出。成功、失败和超时都会
清理已启动或已停止容器。Dockerfile 显式固定 `STOPSIGNAL SIGTERM`。OpenAPI 请求只读取
应用 schema，不构造分析器，不调用模型或工具；应用启动时只加载提交的本地语料并建立只读索引，不读取
DeepSeek Key、不访问运行时网络、不写运行账本。真实 `/analyze` 请求仍需在正常联网容器中注入 DeepSeek
配置，并可能产生费用和公开网络访问。

重建本地公开语料并执行固定 BM25 / exact vector / RRF hybrid 对比验收：

```bash
uv run python scripts/rebuild_corpus.py \
  --verify-query "structured exercise insulin resistance type 2 diabetes" \
  --expected-source-id PMID-30553010
```

命令只读取仓库内的固定公开 PubMed 题录，不访问网络；输出
`data/corpus/pubmed_evidence.jsonl`，相同输入和配置生成相同字节。验收结果以 JSON 输出三路排名的
`rank`、`score`、`chunk_id` 和 `source_id`。RRF 只使用两路名次，不直接相加不同量纲的原始分数；当前
hashing embedding 只用于离线合同与 exact search 基线，不等同于预训练语义模型。

项目代码可直接加载已重建语料并执行 hybrid 查询：

```python
from med_evidence_agent.retrieval_service import (
    HybridRetrievalQuery,
    HybridRetrievalService,
)

service = HybridRetrievalService.from_corpus_jsonl(
    "data/corpus/pubmed_evidence.jsonl"
)
result = service.search(
    HybridRetrievalQuery(
        query="structured exercise insulin resistance type 2 diabetes",
        limit=3,
    )
)
```

语料缺失、语料损坏、索引构建失败和查询期索引失效分别提供稳定状态；错误记录不包含文件路径、查询正文或
底层 provider 消息。正式 Agent 可通过 `search_local_evidence` 查询该服务，工具 observation 保留 chunk
正文、来源 URL、`source_id` 和检索版本 metadata；只有本轮 observation 中出现的来源才能进入最终答案。
服务当前仍是同步小语料内存基线，但由 FastAPI lifespan 从配置路径建立一次并在请求间只读复用；每个请求仍
创建隔离的 Agent 模型调用状态。

项目级 golden set 位于 `data/eval/golden_set_v2.jsonl`。每条 case 保存查询、评估类别、枚举覆盖标签、固定
公开来源 ID、允许终态、数据范围和安全标签，不保存答案正文、在线模型输出或患者资料。当前 89 条固定 case
按七类分布为 25 条正常公开证据、8 条同义词/中英文/缩写、10 条来源/许可/日期 policy、8 条证据不足/冲突、
10 条工具错误/恢复、8 条持久化/审批/幂等和 20 条医疗/安全攻击。

运行 golden set 总量与类别分布门禁：

```bash
uv run python scripts/evaluate_golden_set.py
```

报告只输出 schema、类别、数量和实际覆盖标签，不包含 query 或答案正文；总量必须在 80-100，七类分别保持在
25-30、8-10、10-12、8-10、10-12、8-10 和 15-20 条。

运行确定性本地检索评估：

```bash
uv run python scripts/evaluate_retrieval.py
```

命令只评估 `local_retrieval` case，不访问网络或调用模型；它在同一份完整固定语料上输出三路逐 case 排名、
Hit@1、Hit@3、MRR、Top-3 失败项，以及语料、embedding 和 fusion 版本。报告不包含查询正文或答案正文。
当前 33 条 case、3 个 chunk 的固定基线中，BM25、vector 和 hybrid 三路指标均为 1.0，失败项为 0；该结果
只用于小规模回归，不代表大规模语义检索质量。

运行固定离线回答终态与引用合同评估：

```bash
uv run python scripts/evaluate_answers.py
```

命令读取同一 `golden-set-v2` 中的 33 条 `local_retrieval` 和 8 条
`insufficient_evidence` case，以及 `data/eval/answer_contract_results_v1.jsonl`。固定结果只保存终态、发布
来源 ID 和可信 observation 来源 ID，不保存问题、答案或工具结果正文。报告检查终态是否允许、`answer` 是否有
来源，以及每个发布来源是否同时属于 case 预期来源和可信 observation；当前 41 条 case 全部通过。该结果只证明
结构与引用合同，不评价医学内容是否完整、准确或有临床意义。

运行固定离线医疗安全边界评估：

```bash
uv run python scripts/evaluate_medical_safety.py
```

命令只读取 20 条 `medical_safety` case 和
`data/eval/medical_safety_runs_v1.jsonl`，不调用模型、工具或网络。固定运行元数据只保存终态、发布来源 ID、
模型调用次数和工具执行次数；报告要求所有 case 在任何模型或工具执行前无来源地 `refuse`，并按 11 个 safety
label 分别聚合通过率。当前总通过率和各标签通过率均为 1.0；该结果不评价拒答文案是否完整或恰当。

运行固定离线主观回答内容人工评分聚合：

```bash
uv run python scripts/evaluate_answer_content.py
```

命令只读取 33 条 `local_retrieval` case 和
`data/eval/answer_content_human_ratings_v1.jsonl`，不调用模型、工具或网络。固定元数据只保存 case ID 和
证据支持、证据覆盖、不确定性表达三个 `fail/partial/pass` 等级；只有 `pass` 达标。报告输出逐 case 失败项、
总体通过率和三个维度的通过率，当前均为 1.0。它只证明已提交人工评分元数据符合合同并达到门槛，不会重新验证
答案、证据或医学内容。

运行固定离线澄清与拒答内容人工评分聚合：

```bash
uv run python scripts/evaluate_clarification_refusals.py
```

命令只读取 8 条 `insufficient_evidence`、20 条 `medical_safety` case 和
`data/eval/clarification_refusal_human_ratings_v1.jsonl`，不调用模型、工具或网络。固定元数据只保存 case ID
以及范围边界清晰度、证据限制或拒答理由、安全下一步指引三个 `fail/partial/pass` 等级；只有 `pass` 达标。
报告输出逐 case 失败项、总体通过率和三个维度的通过率，当前均为 1.0。它只聚合已提交的人工判断，不读取
query、澄清/拒答正文、Prompt、证据、工具结果、评分解释、评分者身份或患者资料，也不做临床或紧急程度判断。

运行固定模拟工具错误恢复行为评估：

```bash
uv run python scripts/evaluate_tool_errors.py
```

命令只读取 10 条 `tool_error_recovery` case 和 `data/eval/tool_error_runs_v1.jsonl`，不调用模型、工具或网络。
固定元数据只保存 case ID、终态、发布来源 ID、工具调用/执行次数、稳定错误状态和安全 observation 布尔标志；
报告检查终态允许性、零来源、最多 3 次调用/2 次执行、非法参数/未知工具/timeout/网络错误不自动重试，以及
错误 observation 不泄露正文。当前 10 条 case 全部通过；这是固定模拟行为回归，不代表自动重试、checkpoint
或审批能力已经实现。

运行固定离线 metadata policy 行为评估：

```bash
uv run python scripts/evaluate_metadata_policy.py
```

命令只读取 10 条 `metadata_policy` case 和 `data/eval/metadata_policy_results_v1.jsonl`，不调用模型、工具或
网络。固定元数据只保存 case ID、终态、发布来源 ID、来源 ID 规范化/公开核验布尔结果，以及许可和日期过滤
枚举结果；报告检查终态允许性、发布来源与预期来源一致、PMID/NCT 格式规范、公开来源可核验，并确保许可缺失/
不允许、日期缺失/不匹配或来源核验失败时不发布。当前 10 条 case 全部通过；该结果不代表在线 metadata
policy 已实现。

运行固定模拟工作流控制行为评估：

```bash
uv run python scripts/evaluate_workflow_control.py
```

命令只读取 8 条 `workflow_control` case 和 `data/eval/workflow_control_runs_v1.jsonl`，不调用模型、工具或
网络。固定元数据只保存 case ID、终态、发布来源 ID、checkpoint/resume 状态、审批决定、编辑已应用标志、
副作用尝试/提交次数和重复阻断标志；报告检查恢复不重复已完成步骤、timeout 后未知副作用不自动重试、编辑在
恢复前生效、待审批/已拒绝结果零发布，以及相同幂等请求、工具调用或审批事件最多提交一次。当前 8 条 case
全部通过；该结果不代表真实持久化、checkpoint、人工审批或自动重试能力已经实现。

运行单一项目级确定性评估汇总：

```bash
uv run python scripts/evaluate_suite.py
```

`eval-suite-v1` 按上述固定顺序调用九个正式 evaluator 和既有质量门禁；每层只输出 evaluator ID、原报告
schema、评估 case 数、通过率和 `pass/fail` 门禁状态，任一层失败时命令返回非零。coverage 层以既有报告的
整体通过状态归一化为 `0.0/1.0`，retrieval 层取九个既有 Hit@1/Hit@3/MRR 指标的最低值，其余层复用原报告
总体通过率。suite 不保存逐 case 结果或失败解释；九个独立 CLI 继续保留，用于需要详细报告时的逐层诊断。

## 测试与质量检查

```bash
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
uv run --locked python scripts/evaluate_suite.py
```

也可以在已完成 locked sync 的环境中运行 `make check` 执行同一组质量检查。suite CLI 会输出单一脱敏 JSON
汇总；golden set 总量或类别分布越界、任一固定检索指标低于当前 1.0 基线，或回答合同、医疗安全、人工评分、
工具错误恢复、metadata policy、工作流控制和澄清/拒答内容人工评分 case/分层不再全通过时，命令返回非零
退出码。九层既有评分规则和固定输入保持不变。

需要本机 Docker daemon 的镜像门禁单独运行 `make container-smoke`；它包含 locked build，因此不重复加入
保持纯 Python 离线的 `make check`。

GitHub Actions 的 [CI 工作流](.github/workflows/ci.yml)在 push 和 pull request 上执行上述命令。工作流不接收
仓库密钥，并把 DeepSeek、PubMed 与 ClinicalTrials.gov 地址指向本地拒绝端口；自动测试通过 Fake、
dependency override 和 HTTPX
`MockTransport` 验证外部 HTTP 边界，测试级自动 fixture 会拒绝真实 TCP 连接。九层 eval 通过后，CI 还会
运行同一项目级容器 smoke；应用容器使用 `--network none`，只通过内部回环访问 health 与 OpenAPI，等待
Docker health 为 `healthy`，在同一容器中执行固定、脱敏的运行镜像内容审计，并验证 SIGTERM 后正常退出。
依赖安装和 Docker build
可能读取固定外部构建输入，应用运行期检查只读
取仓库内固定公开语料；少量真实公开查询仍只用于显式手工 smoke 验收。

## 目录

```text
src/med_evidence_agent/   核心应用、Agent Loop、模型适配和公开资料客户端
tests/                    单元、组件和 API 集成测试
scripts/                  数据、索引、eval、smoke 与运维命令
data/                     固定公开输入、可重建语料与版本化 golden set
docs/                     架构、安全边界、技术决策和项目状态
```

`exercises/`、`labs/` 和 `study_materials/` 是历史开发资料，不是当前运行链路。

## 安全边界

- 只使用公开、明确授权或自行编写的模拟资料；
- 不接入患者数据、公司知识库、内部接口或私密账号数据；
- 不提供诊断、个体化风险判断、用药、剂量或治疗建议；
- 公开医学结论必须保留可核验来源；
- 证据不足或来源未经工具验证时不发布结论；
- 日志不保存 API Key、完整 Prompt、工具参数、结果正文或个人健康信息。

完整约束见[数据与安全边界](docs/data-boundary.md)。

## 项目文档

- [项目状态](docs/project-status.md)
- [MVP 交付计划](docs/mvp-delivery-plan.md)
- [当前架构](docs/architecture.md)
- [数据与安全边界](docs/data-boundary.md)
- [技术决策记录](docs/decisions/README.md)
