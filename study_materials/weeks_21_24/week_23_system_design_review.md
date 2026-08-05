# 第 23 周：系统设计、20 题 Q&A 与项目复盘

## 读到这里先懂这几个词

- **系统设计**：说明组件职责、数据流、失败路径、安全边界和取舍，不是只画一张方框图。
- **Q&A 复盘**：用问题检查自己能否从需求讲到实现证据，而不是背框架定义。
- **ADR（Architecture Decision Record）**：记录重要架构选择的背景、备选方案、结论和后果。
- **证据等级**：区分已经实现、做过实验、测量过、只设计过或只阅读过，防止夸大项目能力。
- **知识卡**：围绕一个主题保存定义、项目位置、取舍、失败案例和证据入口的短记录。

## 本周目标

把 24 周代码、架构决策、失败记录和指标整理为可验证的项目复盘材料：

- 按 RAG、Agent、状态、MCP、安全、eval 和成本建立知识卡；
- 完成 20 题项目 Q&A；
- 进行一次 45 分钟系统设计走查并录音；
- 每题至少引用真实代码、测试、ADR、trace 或指标之一；
- 形成一段不夸大的项目能力摘要。

## 一、先建立证据目录

每个说法标注证据等级：

| 等级 | 含义 | 可以怎样表达 |
| --- | --- | --- |
| Implemented | 已进入主项目并有测试 | “实现了……，由……测试验证” |
| Experimented | 在 lab 中做过固定实验 | “在离线实验中比较/验证了……” |
| Measured | 有版本化报告和环境 | “在……环境、……case 上测得……” |
| Designed | 有 ADR/设计稿，尚未实现 | “设计方案是……，尚未接入” |
| Read | 只学习过资料 | “了解……概念”，不能称项目经验 |

项目说明禁止把 `Designed`、`Read` 提升成 `Implemented`。

证据索引可记录：

```text
claim_id
topic
claim
evidence_level
files
tests
trace_or_report
failure_case
tradeoff
version
```

## 二、知识卡模板

每张卡只回答七件事：

1. 它解决什么问题；
2. 项目在什么阶段需要它；
3. 本项目怎样实现或实验；
4. 输入输出与安全边界；
5. 如何测试和观测；
6. 发生过什么失败；
7. 还有什么限制与替代方案。

主题分组：

- RAG：chunk、metadata、dense/BM25、hybrid、rerank、引用；
- Agent：Tool Calls、有界 Loop、stream、guardrail；
- 状态：graph、checkpoint、interrupt、审批、幂等、取消；
- MCP：host/client/server、tools、transport、authorization；
- 安全：医疗边界、prompt injection、SSRF、秘密、最小权限；
- Eval：golden set、grader、轨迹、门禁、失败分类；
- 可观测性与成本：trace、P50/P95、usage、预算、采样。

## 三、45 分钟系统设计走查

题目：

> 设计一个只使用公开资料、能给出可追溯引用、不会提供个体化诊疗建议的医学证据整理 Agent。

时间分配：

| 时间 | 内容 |
| ---: | --- |
| 0-5 分钟 | 澄清用户、范围、安全边界和成功标准 |
| 5-10 分钟 | 估算流量、语料、延迟、成本与可用性目标 |
| 10-20 分钟 | API、工作流、检索、证据综合和数据模型 |
| 20-30 分钟 | 状态、幂等、审批、失败恢复与 MCP |
| 30-38 分钟 | eval、trace、监控、预算和安全威胁 |
| 38-43 分钟 | trade-off、容量演进和已知限制 |
| 43-45 分钟 | 总结与确认需求 |

### 开场边界

- 用户需要公开医学证据摘要，不是诊断；
- 输入不包含患者资料；
- 只访问允许来源；
- 关键结论必须有引用；
- 证据不足和个体化医疗请求安全拒答；
- 写操作默认不存在，发布需人工批准。

### 核心架构

```text
API / CLI / MCP
  -> question validation & safety gate
  -> workflow state
  -> query plan
  -> public source retrieval
  -> server-side metadata filtering
  -> evidence extraction / rerank
  -> synthesis
  -> citation & safety review
  -> answer / insufficient / refusal

side planes:
  checkpoint + idempotency + approval
  eval + trace + metrics + cost budget
```

### 深挖方向

- 来源新增或撤回如何处理；
- 检索命中但引用不支持结论怎么办；
- 模型 timeout 后远端状态不确定怎么办；
- 如何保证重启不重复发布；
- trace 如何脱敏；
- prompt injection 如何被工具边界阻断；
- MCP remote authorization 和 stdio 有何区别；
- 80-100 条 eval 如何进入 CI；
- daily budget 并发竞态如何修复；
- 如何从单机学习项目演进而不过度设计。

## 四、20 题项目 Q&A

每题回答结构：

```text
一句结论
  -> 项目中的具体实现
  -> 验证证据
  -> 失败或 trade-off
  -> 下一步
```

### 1. 为什么选择公开医学证据整理？

重点：问题有明确来源和安全边界，能同时练习结构化输出、工具、RAG、引用、拒答、eval 与可观测性；明确不是医疗诊断。

### 2. 为什么 24 周只做一个主项目？

重点：让能力沿相同协议累积，能观察架构演进、回归与迁移成本，而不是留下多个互不关联的 Demo。

### 3. 你的 Agent Loop 如何避免无限调用？

证据：最大模型轮次、重复调用指纹、工具 budget、稳定终态和测试；说明当前哪些已实现、哪些尚在 lab。

### 4. 模型为什么不能直接执行工具？

重点：模型只提出结构化意图；应用执行工具白名单、Pydantic 校验、timeout、权限和安全 observation。

### 5. Tool Call 参数为什么还要做本地校验？

重点：模型输出和 provider schema 支持都不可信；本地模型保证运行时合同并阻止 extra field、越界和非法 JSON。

### 6. RAG 为什么需要 metadata filtering？

重点：来源、许可、发布日期和公开性是授权边界，必须在服务端过滤，不能依赖 Prompt 或模型自律。

### 7. dense、BM25、hybrid 和 rerank 怎样取舍？

重点：语义、精确词/缩写和排序职责不同；用 Hit@K、MRR、P95 和消融实验选择，不用框架默认。

### 8. 如何验证引用真的支持结论？

重点：citation validity、claim coverage、人工 rubric、相邻 claim-source 关系；引用存在不等于支持。

### 9. 为什么需要显式 workflow state？

重点：让节点、路由、恢复、审批和终态可序列化与测试；简单短 Loop 仍可能不需要框架。

### 10. checkpoint 是否自动保证幂等？

结论：不能。恢复可能重新执行代码，外部副作用需业务幂等键、状态核对、reconciliation 或补偿。

### 11. timeout、cancel 和远端失败有什么区别？

重点：本地没等到结果不等于远端未执行；取消后先核对状态，再决定重试。

### 12. 人工审批如何防止被重复利用？

重点：审批绑定 action version、payload hash、审批人和有效期；编辑后旧审批失效。

### 13. 为什么比较自建 Loop、LangGraph 和 Agents SDK？

重点：比较状态数、恢复、失败定位、provider 兼容、trace、安全和维护成本，不用代码行数决定。

### 14. Eval 如何分层？

重点：工具单元、轨迹、检索、引用、回答、拒答和安全分别评分；硬安全失败单独阻断。

### 15. 为什么不用一个 LLM judge 总分？

重点：确定性规则更稳定；开放语义先人工 rubric；模型 grader 需要人工校准且会有偏差和 grader hacking。

### 16. Trace 如何避免泄露数据？

重点：属性 allowlist、只保存 ID/版本/状态/耗时/usage，禁止问题、Prompt、arguments/result 和 secret；检查 exporter payload。

### 17. 成本预算如何处理并发竞态？

重点：请求前原子预留、完成后结算、失败释放或保守记账；retry 与 Agent Loop 共享总 budget。

### 18. Prompt injection 为什么不能只靠 Prompt 防御？

重点：外部文档是数据；真正边界在工具 allowlist、服务端过滤、最小权限、审批、结果校验和安全回归。

### 19. MCP 给项目带来什么，又不解决什么？

重点：提供 host/client/server 的发现与调用协议；不替代业务安全、授权、幂等、来源策略或可观测性。

### 20. 项目最大的限制和下一步是什么？

必须基于当时真实状态回答：数据源覆盖、样本量、provider 不确定性、单机存储、并发预算、人工评审或部署限制。主动说限制
比泛称“生产级”更可信。

## 五、每题如何绑定证据

举例：

| 回答 | 首选证据 |
| --- | --- |
| Loop 有界 | loop code + repeated/max-turn tests |
| 参数安全 | Pydantic model + invalid test |
| timeout 取消 | cancellation test + stable error |
| 引用质量 | golden case + citation report |
| checkpoint 恢复 | restart fixture + state version |
| 安全拒答 | attack set + zero-tolerance gate |
| P95/成本 | versioned eval/trace report |
| 框架选择 | ADR + fault injection matrix |

如果找不到证据，就把回答降级为设计或学习，不临时编造数字。

## 六、失败事件复盘

准备 3-4 个事件复盘：

```text
背景：明确实验或开发场景
目标：要满足的合同/验收
行动：定位、取舍和改动
结果：测试/指标/错误分类
反思：限制和下一步
```

候选应来自真实记录：

- provider Tool Call/strict/stream 能力不一致；
- timeout observation 泄露风险；
- 重复工具调用与最大轮次；
- tracing 默认采集敏感数据；
- 旧 Evals 平台弃用导致设计调整；
- 预算先查后扣的并发竞态；
- checkpoint 恢复和副作用边界；
- 来源许可或过滤导致召回下降。

其中只有真正实施过修复的才能作为完整事件复盘；预习阶段发现的风险只能作为设计判断。

## 七、项目能力摘要

结构：

```text
med-evidence-agent｜Python 3.12 / FastAPI / ...
- 为……场景设计……，明确……
- 实现……，通过……用例验证……
- 建立……评估，在……版本数据集上……
- 针对……失败，采用……，将……从……改为……
- 提供……部署/CLI/MCP 与……复现方式
```

数字填写规则：

- 使用最终实际测试数、case 数、P95 和成本；
- 注明离线/真实 provider；
- 不写未测吞吐；
- 不把 mock 结果称生产效果；
- 不把公开资料整理称“医疗 AI 诊断”；
- 不堆框架名，优先讲问题、决定和证据。

## 八、录音复盘

45 分钟录音后标记：

- 是否先澄清需求；
- 是否主动说安全边界；
- 架构是否从数据流而非框架开始；
- 每个 trade-off 是否有依据；
- 是否区分已实现与设计；
- 是否给出具体 failure mode；
- 是否过度使用术语；
- 是否在时间内收尾。

将卡住超过 30 秒的问题加入知识卡，第二次走查时重新回答。

## 九、本周验收标准

- 七类知识卡完成并链接真实证据；
- 20 题均有结论、实现、证据、取舍和限制；
- 完成一次 45 分钟系统设计走查并录音；
- 至少整理 3 个真实失败事件复盘；
- 项目能力摘要不包含无法验证的指标；
- 所有内容区分 Implemented/Experimented/Measured/Designed/Read；
- 不把 mock、预习或 roadmap 描述成生产经验；
- 完成第 23 周主项目提炼评审。

## 常见坑

- 背诵框架定义而不讲项目；
- 一上来画架构，不澄清用户与安全范围；
- 说“生产级”却没有部署、SLO 或故障证据；
- 引用 mock 指标当真实效果；
- 把计划中的 RAG/MCP 说成已实现；
- 只讲成功，不讲失败与 trade-off；
- 项目说明堆满工具名；
- 系统设计忽略成本、权限和数据许可；
- 每题回答过长，没有一句结论；
- 录音后不复盘卡点。

## 自测题

1. 五种证据等级如何影响措辞？
2. 45 分钟系统设计的时间怎样分配？
3. 为什么 Q&A 必须绑定代码、测试或报告？
4. checkpoint 和幂等题的关键误区是什么？
5. 什么样的失败才能写成完整事件复盘？
6. 项目指标怎样避免夸大？

## 参考资料

- [GitHub：Best practices for repositories](https://docs.github.com/en/repositories/creating-and-managing-repositories/best-practices-for-repositories)
- [项目架构](../../docs/architecture.md)
- [项目状态](../../docs/project-status.md)
- [数据与安全边界](../../docs/data-boundary.md)
- [技术决策目录](../../docs/decisions/)
- [第 16-20 周生产化、评估、安全与 MCP 总结](../weeks_16_20/README.md)
