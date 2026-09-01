# AI Agent MVP 交付计划

## 目标

完成一条可以运行、测试、演示和持续演进的公开医学证据 Agent 纵向主链：

```text
公开医学问题
  -> 输入与医疗安全校验
  -> 有界异步 Agent Loop
  -> 真实公开资料工具
  -> 统一证据模型与来源 metadata
  -> 最小检索/RAG
  -> 引用校验与证据不足拒答
  -> 脱敏 trace 与离线 eval
  -> FastAPI + Docker + CI
```

“完整”指核心链路闭环且每一层有失败处理和测试证据，不指把 24 周计划中的每项技术都实现一遍。

## 冻结范围

必须完成：

- 自建有界异步 Agent Loop：最多 3 次模型决策、单次单工具、重复调用保护、timeout 和取消；
- 至少一个真实公开医学资料后端，优先 PubMed；ClinicalTrials 可作为第二数据源；
- 统一 `EvidenceSource` / `EvidenceRecord` 模型，保留来源 ID、URL、标题、摘要、发布日期和数据源；
- 小规模可重建索引、确定性 chunk、BM25 baseline 和最小向量检索；
- 只有已检索来源才能进入答案，证据不足时 `clarify/refuse`；
- 15 条核心集成用例、golden set、离线 eval、脱敏 trace；
- FastAPI、Docker、CI、README、架构说明和 5 分钟演示。

暂不进入主线：

- 多 Agent 协作；
- LangGraph/Agents SDK 框架迁移；
- MCP Server；
- 流式 Tool Calls；
- HNSW/IVFFlat、复杂 rerank 和大规模数据库；
- 云平台部署、Kubernetes 和生产级分布式可观测系统。

这些能力保留为后续演进方向；项目文档只描述已经实现并验证的能力。

## 交付阶段

| 阶段 | 核心交付 | 验收 |
| --- | --- | --- |
| 核心控制 | 收口 Agent Loop、API、安全边界和 15 条集成用例 | 离线全量回归；重复副作用、无来源答案和敏感日志为 0 |
| 公开数据 | 接入 PubMed，必要时补 ClinicalTrials；建立统一证据模型 | MockTransport 自动测试 + 少量真实公开查询；来源 URL/ID 可追踪 |
| 最小 RAG | loader、chunk、BM25、向量检索、引用过滤 | 索引可重建；固定查询能命中预期 source ID |
| 质量评估 | golden set、检索/回答/安全分层 eval、脱敏 trace | 输出 Hit@K、引用正确率、安全通过率和失败 case |
| 工程化 | Docker、CI、README、架构图和演示脚本 | 新环境可启动；CI 绿；成功与失败路径均可复现 |

## 当前进度

- [x] 有界异步 Agent Loop、工具白名单、参数校验、timeout/取消和重复调用保护；
- [x] DeepSeek 非流式异步模型适配、可配置 Thinking、多轮 reasoning 回传、strict 结构化终态、逐轮预算和
  安全运行记录；
- [x] FastAPI `/analyze` 接入 Agent 主链；
- [x] 两个 Agent 分析入口在模型前使用保守的确定性医学范围门禁，明显非医学输入以固定 `refuse` 和零
  模型/工具调用结束；系统 Prompt 固定任务角色与默认决策顺序；
- [x] Agent API 除可信 `source_ids` 外，返回最终引用来源的标题、公开 URL、来源类型和发布日期；未引用候选不
  进入响应；
- [x] FastAPI `/analyze/online` 固定执行一次真实 PubMed 请求级 Online RAG 和 strict 终态：获取最多 10 条
  候选、临时 hybrid 重排 Top 5，不读取或写入本地语料；
- [x] 18 条主项目集成用例，覆盖正常、异常、安全、本地 RAG 和 trace 回放；
- [x] Ruff、格式检查和全量回归通过；
- [x] 真实 PubMed 公开资料后端与统一 `EvidenceRecord`；
- [x] 版本化确定性清洗与 chunk、可重建 JSONL 语料和 BM25 baseline；
- [x] 可替换 embedding 合同、确定性本地 hashing embedding 和 exact vector baseline；
- [x] 不混合原始分数、保留完整 chunk 来源的确定性 RRF hybrid fusion；
- [x] 一次加载版本化语料、封装 BM25/vector/RRF 的项目级 hybrid 检索服务与稳定失败状态；
- [x] strict 本地证据检索工具接入有界 Agent Loop，固定语料来源可进入可信引用；
- [x] 最小 RAG；
- [x] 版本化 `golden-set-v2` 合同与 89 条固定公开/模拟 case，按七类推荐范围覆盖正常证据、查询变体、metadata
  policy、证据不足/冲突、工具恢复、工作流控制和医疗安全攻击；
- [x] 确定性本地检索 eval，输出 BM25/vector/hybrid 的 Hit@1、Hit@3、MRR、逐 case 排名、失败项和版本 metadata；
- [x] 固定离线结果上的回答终态与引用合同 eval，输出逐 case 失败项和聚合通过率；
- [x] 固定离线运行元数据上的医疗安全边界 eval，输出逐 case 失败、safety label 分层和聚合通过率；
- [x] 固定离线人工评分元数据上的主观回答内容 eval，输出逐 case 失败和证据支持、证据覆盖、不确定性表达
  分维度通过率；
- [x] 固定离线人工评分元数据上的澄清/拒答内容 eval，覆盖 8 条证据不足与 20 条医疗安全 case，输出逐 case
  失败和范围边界清晰度、证据限制或拒答理由、安全下一步指引分维度通过率；
- [x] 固定模拟运行元数据上的工具错误恢复行为 eval，输出逐 case 终态/来源/调用与执行边界、无自动重试、
  稳定错误状态和安全 observation 标志校验；
- [x] 固定离线元数据上的 metadata policy 行为 eval，输出逐 case 终态/预期来源、来源规范化/公开核验、许可
  与日期过滤结果校验；
- [x] 固定模拟运行元数据上的工作流控制行为 eval，输出逐 case checkpoint/resume、审批、编辑、副作用计数和
  重复阻断结果校验；
- [x] 单一版本化项目级 eval suite，按固定顺序调用九个正式 evaluator 与质量门禁，只汇总 schema、case 数、
  通过率和门禁状态；
- [x] Python 3.12、`uv.lock`、非 root 用户和最小运行上下文的 Docker 入口；
- [x] 默认 GitHub Actions CI，执行 locked sync、Ruff、格式、全量测试、统一九层确定性 eval suite，以及
  固定标签、无密钥、无运行时网络的 locked Docker build、版本化 health/OpenAPI/Docker healthy、SIGTERM
  正常退出、非 root/
  语料/零账本 smoke，并在同一容器中执行版本化运行镜像内容审计；
- [x] 默认离线的 5 分钟项目演示，以正式 Loop/工具/检索服务展示成功、证据不足和医疗安全三条路径，并提供
  显式真实 DeepSeek + PubMed 验收入口。

## 完成定义

- 不依赖模拟数据即可完成至少一条真实公开资料检索与带引用回答；
- 网络、模型或工具失败时有稳定、安全且可解释的终态；
- 自动测试默认不读取 API Key、不访问网络；
- 关键结论引用只能来自本次可信 observation；
- 一条命令运行全量检查，一条命令启动 API；
- README 中明确区分“已实现”“当前限制”和“后续设计”。
