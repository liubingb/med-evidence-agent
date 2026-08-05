# 0022：用 FastAPI lifespan 管理共享只读运行资源

- 状态：已接受
- 日期：2026-08-05

## 背景

`POST /analyze` 之前会在每个请求中重新读取固定语料、构建 BM25/vector/RRF 索引，并由公开资料客户端在每次
工具调用时临时创建 HTTP client。固定小语料仍可运行，但重复构建增加同步开销，也缺少明确的应用级资源关闭
合同。

## 决定

- FastAPI lifespan 启动时从 `LOCAL_EVIDENCE_CORPUS_PATH` 构建一次 `HybridRetrievalService`，并创建
  PubMed 与 ClinicalTrials.gov 各自的共享 `httpx.AsyncClient`；
- 用上述对象构造一个共享只读 `ToolRegistry`，所有 `/analyze` 请求复用同一索引、注册表和公开 clients；
- 每个请求仍新建 `RunRecorder`、`DailyTokenBudget`、`RecordedDecisionModel` 和 `AgentAnalyzer`，防止模型
  `calls`、usage、request ID 或 step 状态跨请求污染；
- lifespan 使用 `AsyncExitStack` 持有 HTTP clients，正常 shutdown 与初始化中途失败都会关闭已经创建的
  资源；显式 live demo 使用同一个资源上下文；
- 语料缺失、损坏或索引构建失败统一转换为不含路径的 `RuntimeStartupError`，应用不会进入 serving；未完成
  lifespan 的 `/analyze` 返回稳定 `runtime_not_ready` 503；
- OpenAPI smoke 允许启动期读取提交的公开语料并建索引，但不调用 `Settings.require_api_key`、不发送网络请求、
  不构造请求级 Analyzer 且不写运行账本；Docker 显式设置绝对语料路径并保持 Uvicorn lifespan 开启。

## 影响

- 本地索引构建从每个请求一次降为每个应用生命周期一次，公开 HTTP 连接池也可在请求之间复用；
- 固定语料现在是应用启动依赖，部署时缺失或损坏会 fail closed，而不是等本地工具首次执行后才暴露；
- 当前共享对象按只读合同使用，不引入持久化索引、外部缓存或跨进程协调；多 worker 仍会各自构建一份索引和
  clients；
- 本次不解决本地账本的并发预算竞态，也不增加 PubMed 跨请求限速；这些需要后续独立任务处理。
