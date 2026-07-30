# med-evidence-agent 24 周执行路线图

> 状态：历史知识地图。当前不再按周执行、不新增练习或 Sprint Demo；项目交付以
> [`interview-mvp-plan.md`](interview-mvp-plan.md) 和 [`project-status.md`](project-status.md) 为准。

这份文件保留完整能力地图和后续演进参考，不再承担当前会话的任务排序。

## 使用顺序

1. 先读 `AGENTS.md`、`docs/project-status.md` 和 `docs/interview-mvp-plan.md`。
2. 一次只完成 `project-status.md` 记录的一个可验证项目目标。
3. 需要了解后续能力时再查阅本路线图；不要据此启动每周练习或 Sprint Demo。

## 固定边界

- 主语言：Python 3.12；环境与依赖统一使用 `uv`。
- 主项目：`med-evidence-agent`，24 周不更换题目。
- 数据：只使用公开、明确授权或自行编写的模拟医学资料。
- 输出：整理公开证据，不做诊断、个体化风险判断、用药、剂量或治疗建议。
- Demo：`labs/` 中的实验是学习证据，不发展成新的作品集项目。
- 测试：默认 mock 外部 API；只有明确的手工实验才调用真实服务。

## 历史固定节奏（当前不执行）

- 每两周完成一个可独立运行的 Sprint Demo。
- 第一周先读官方资料并做最小实验；第二周补异常、超时、README 和自动测试。
- Sprint 验收后把能力接入主项目，运行累积回归并形成 Git 提交或 `sprint-xx` 标签。
- 每 4-5 周安排一次整合，不继续堆新框架。

## 历史每周闭环（当前不执行）

每周结束都执行一次提炼评审，不等待两周 Sprint 完成，也不把“实验能运行”当作周验收完成：

1. **学习与实验**：在当前 `labs/sprint_xx/` 完成对应周最小实验。
2. **实验验收**：按 Sprint README 验证正常、异常和安全边界。
3. **提炼评审**：把本周产物分类为“迁入主项目”“保留为学习样例”或“废弃/重做”。
4. **主项目接入**：可复用能力重构到 `src/med_evidence_agent/`，实验脚本改为调用主项目模块，避免双份实现。
5. **累积验证**：在 `tests/` 补测试并执行与改动相称的回归。
6. **状态交接**：更新当前 Sprint README 和 `docs/project-status.md`，形成 Git 提交后才进入下一周。

并非每周都必须迁入代码；如果实验只用于理解或验证错误方向，应保留或废弃，并在文档中写明原因。每周必须发生的是“提炼评审和明确结论”。

## 版本里程碑

| 版本 | 周数 | 主项目能力 |
| --- | --- | --- |
| v0.1 | 1-5 | Python/FastAPI、结构化医学问题、受控工具、单 Agent 循环和基础回归 |
| v0.2 | 6-10 | 公开资料 RAG、引用、来源白名单、安全拒答和 50 条 golden set |
| v0.3 | 11-15 | 状态持久化、审批、中断恢复、幂等、取消和异常恢复 |
| v0.4 | 16-20 | CI eval、Trace、成本/P95、安全测试和 Python MCP Server |
| v1.0 | 21-24 | 部署、README、演示、简历项目段和面试 Q&A |

## 阶段 1：Python、API 与最小 Agent 闭环（第 1-5 周）

| 周 | 学习与实验 | 接入主项目与验收 |
| --- | --- | --- |
| 1 | DeepSeek First API Call、JSON Output、usage、错误码；完成公开医学主题到结构化 JSON 的 CLI 实验 | 建立 `/analyze`；5 个公开主题可解析；记录 request ID、延迟和 usage |
| 2 | Tool Calls、strict schema、tool choice；完成结构化问题 CLI 和工具注册表 | 实现 `search_pubmed`、`search_trials`、`get_source_metadata`；覆盖非法参数、未知工具和超时；完成 Sprint 01 |
| 3 | 多轮 Tool Calls、流式输出、asyncio、timeout 和日志；完成最多 3 步的异步 Agent Loop | 接入 analyze → tool → observe → clarify/refuse → answer；累计 15 条用例；死循环和无引用关键结论为 0 |
| 4 | FastAPI testing、pytest fixture/mock 和依赖覆盖；完成 Sprint 02 | 覆盖正常、失败、超时、重复调用和 smoke test；异常 trace 可回放 |
| 5 | 只补 Docker、CI、README、配置、日志和架构，不学新框架 | 补 10 正例和 5 异常/安全用例；全量回归；5 分钟演示；打 v0.1 |

## 阶段 2：RAG 与公开医学证据库（第 6-10 周）

| 周 | 学习与实验 | 接入主项目与验收 |
| --- | --- | --- |
| 6 | bge-m3、FlagEmbedding、pgvector、chunk、metadata、top-k 和 BM25；为 10 篇公开资料建索引 | 导入 20-50 篇公开指南或论文摘要；实现 loader/chunk/index/rebuild；保留 BM25 baseline |
| 7 | 引用、metadata filtering、来源白名单、许可证/日期过滤和证据不足拒答 | 接入引用与来源过滤；20 条有证据 + 5 条证据不足；非白名单引用为 0 |
| 8 | query rewrite、hybrid search、rerank、Hit@K、MRR 和 P95；完成 Sprint 04 对比实验 | 只合入有明确收益的策略；记录 Hit@K、P95、Token、成本和取舍 |
| 9 | 评估思想、pytest 参数化；完成读取 `golden.jsonl` 的 RAG eval CLI | 构建首批 30 条 golden set 并接入 CI；输出 Top 5 失败原因 |
| 10 | 集中补数据质量、切分参数、失败分类和复现脚本；完成 Sprint 05 | 扩到 50 条 golden set；完成 RAG、引用、来源白名单和拒答回归；打 v0.2 |

## 阶段 3：状态、持久化与可靠性（第 11-15 周）

| 周 | 学习与实验 | 接入主项目与验收 |
| --- | --- | --- |
| 11 | LangGraph StateGraph、Nodes、Edges 和条件边；完成 validate → route → success/reject 状态图 | 映射 validator、retriever、synthesizer、safety reviewer、drafter；state 可序列化 |
| 12 | persistence、checkpointer、interrupt 和 human-in-the-loop；完成可恢复审批 Demo | 接入来源审核和持久化；approve/edit/reject 可恢复；未批准发布为 0 |
| 13 | durable execution、幂等、retry、timeout/cancel 和 memory 边界；完成幂等执行器 | 加入 retry budget、取消、补偿和上下文裁剪；回放至少 3 个失败 trace |
| 14 | Agents SDK Agent/Runner、tools、guardrails 和 DeepSeek 适配；完成故障注入实验 | 比较自建 Loop、Agents SDK 和 LangGraph，只保留能降低复杂度或提高可靠性的部分 |
| 15 | 不读新框架，组合 RAG + Tools + 状态图并注入断网、超时、重复和重启故障 | 修复失败 trace，补架构决策；全量回归后打 v0.3 |

## 阶段 4：评估、安全、可观测与 MCP（第 16-20 周）

| 周 | 学习与实验 | 接入主项目与验收 |
| --- | --- | --- |
| 16 | eval、graders 和 eval-driven development；完成读取 JSONL 的 eval-runner | 用例扩到 80-100 条并接 CI；指标退化超过阈值时阻断 |
| 17 | Agents tracing、OpenTelemetry、span、脱敏、采样和版本字段 | 测试 case trace 覆盖率 100%；可按 request ID 回放；记录 P50/P95、成本和错误率 |
| 18 | prompt injection、SSRF、数据外泄、最小权限和秘密管理；完成安全靶场 | 安全集至少 15 条；非公开资料、个体化诊疗建议和未批准发布均为 0 |
| 19 | MCP Architecture、Tools、Transports、Authorization 和 Python SDK；完成 stdio Server/Client | 用官方 Python MCP SDK 封装 1-2 个公开医学资料工具；记录协议版本和威胁边界 |
| 20 | 只做配置、监控、预算、容器、健康检查、密钥和发布清单 | 一条命令执行 MCP + eval + trace + 安全回归；修复阻塞问题后打 v0.4 |

## 阶段 5：作品集、部署与面试表达（第 21-24 周）

| 周 | 学习与实验 | 接入主项目与验收 |
| --- | --- | --- |
| 21 | 阅读优秀 README 和 12-factor；让全新环境复现早期 Demo | 重写主 README：问题、方案、quickstart、架构、eval、trace、失败案例和安全边界；10 分钟内启动 |
| 22 | Python packaging、pyproject、CLI/API 发布、版本和兼容性 | 打包一个 MCP/eval 配套工具，提供一条 uv 命令、3 个样例和自动测试 |
| 23 | 复盘代码、架构决策和失败记录；完成 45 分钟系统设计模拟 | 形成 20 题 Q&A、系统设计讲稿和简历项目段，每题引用真实代码、trace 或指标 |
| 24 | 复查部署、健康检查、秘密管理、许可证和版本；完成 Sprint 12 | 从空环境运行 quickstart、smoke、eval 和安全测试；录制 5 分钟演示；全量通过后打 v1.0 |

## 贯穿全程的验收门槛

- 工具选择正确率建议 ≥ 90%，参数 schema 通过率建议 ≥ 95%，非法执行为 0。
- RAG Hit@5 建议 ≥ 80%，引用准确率建议 ≥ 90%，非白名单引用为 0。
- 端到端任务成功率建议 ≥ 80%，max steps 超限和重复副作用为 0。
- 每个用例设置 P95 和单请求成本预算；版本升级不得无解释地恶化超过 10%。
- 测试 case trace 覆盖率目标为 100%，失败可按 request ID 回放。
- 非公开资料接入、个人健康信息入日志、个体化诊疗建议和凭证泄漏均为 0。

## 每周 Git 记录

- 实验进行中：正常提交代码和测试，不提交 `.env`、`runs.jsonl`、缓存、真实敏感资料或大体积语料。
- 每周收口：提交信息应体现本周进入主项目的能力或“不迁入”的评审结论，并保证 `project-status.md` 可直接指导新会话。
- Sprint 验收：提交信息说明完成能力、测试和指标，例如 `feat: complete sprint 01 tool calling`。
- 正式验收完成后再创建 `sprint-xx` 标签；阶段收口使用 `v0.1` 至 `v1.0` 标签。
- Git 历史记录“发生了什么”，`project-status.md` 记录“现在在哪里”，本文件记录“之后往哪里走”。
