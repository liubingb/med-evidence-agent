# AI Agent 面试专稿：med-evidence-agent

> 更新日期：2026-07-30  
> 候选人背景：8 年后端工作经验，正在将生产工程能力迁移到 AI Agent 方向  
> 适用方向：中级 AI Agent 工程师、中高级 AI 应用工程师、LLM 后端工程师  
> 项目边界：只整理公开医学证据，不接触患者资料，不提供诊断、用药或治疗建议

## 一、审计结论

现有 24 周学习资料适合建立完整知识地图，但**还不能直接当作面试稿**。原因不是主题少，而是其中第 4-24 周大部分内容仍是预习：

- 知道 RAG、LangGraph、eval、trace、MCP 和部署的原理，不等于在项目里实现过；
- 第 23 周原有 20 题主要是回答提纲，不是能直接说出口、能承受追问的完整答案；
- 缺少与当前代码逐项绑定的证据目录；
- 缺少当前版本的自我介绍、项目陈述、系统设计、代码题和完整 STAR 故事；
- 如果把路线图终态说成现状，会在“数据在哪里、指标报告在哪里、如何恢复、部署地址是什么”等追问中失去可信度。

结合 8 年后端工作经验和当前仓库项目衡量：

| 面试方向 | 当前判断 | 理由 |
| --- | --- | --- |
| 中级 AI 应用工程师 / LLM 后端工程师 | 主投 | 8 年后端经验可以证明工程成熟度；当前项目补充模型 API、结构化输出、Tool Calling 和 Agent 控制流证据 |
| 中级 AI Agent 工程师 | 可以主投，项目深挖需使用本稿 | 后端可靠性经验可迁移；有真实单轮 Tool Call 和离线有界 Agent Loop，但 AI 端到端闭环仍需补强 |
| 高级 AI 应用工程师（偏后端/平台） | 可以选择性冲刺 | 如果原工作能证明架构、线上故障、性能、交付和技术带领，可用 AI 项目证明转型方向 |
| 以 RAG 为核心的岗位 | 暂不够稳 | 已学 chunk、hybrid、rerank、引用和指标，但没有真实索引、检索数据集与评估报告 |
| 高级 Agent 平台/基础设施工程师 | 暂不作为主投 | 后端经验有价值，但还缺生产 Agent、正式 eval/trace、持久化、MCP 和 Agent 线上故障证据 |
| Agent/LLM 研究岗位 | 不匹配 | 当前项目定位是应用工程，不包含训练、微调、强化学习或研究成果 |

这里不能把自己包装成“8 年 AI 经验”，也不应降级为初级候选人。更准确的职业叙事是：

> 我有 8 年生产后端工程经验，已经具备系统设计、接口、可靠性、数据、安全、监控和交付能力；现在通过
> `med-evidence-agent` 补齐模型 API、Tool Calling、Agent Loop、RAG、eval 和 AI 安全的专项能力。

因此，面试中的“中级”主要由既有生产工程经验支撑，AI 项目负责证明方向迁移不是只看过资料。

当前代表性岗位把能力重点放在：Python 与系统基础、多步工作流和工具使用、失败处理、eval、生产可靠性、成本/延迟、安全以及清晰说明技术取舍，而不是单纯会用某个框架。参考：

- [OpenAI Applied AI Engineer, Codex Core Agent](https://openai.com/careers/applied-ai-engineer-codex-core-agent-san-francisco/)
- [LangChain Careers（当前岗位入口）](https://www.langchain.com/careers)
- [LangChain：State of Agent Engineering](https://www.langchain.com/state-of-agent-engineering)
- [Anthropic：Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)

## 二、面试真实性边界

### 2.1 三种证据等级

| 等级 | 本项目中的内容 | 面试表达 |
| --- | --- | --- |
| 已实现 | 主项目代码、自动测试、真实调用记录 | “我实现了……，测试覆盖……” |
| 已实验 | `labs/` 中的离线或固定场景实验 | “我在离线实验中验证了……，还没有接入主 API” |
| 已学习/设计 | 第 4-24 周讲义和路线图 | “我做过方案设计和预习，尚未声称有落地经验” |

### 2.2 可以直接说的事实

- 使用 Python 3.12、Pydantic、HTTPX 和 FastAPI 搭建公开医学证据整理项目。
- 实现 DeepSeek JSON Output 的结构化解析和本地 Schema 校验。
- 实现 3 个 strict Tool Call 合同、工具白名单、参数校验、超时和稳定错误类型。
- 真实完成过结构化输出调用和两次单轮 DeepSeek Tool Call 验收。
- 用 ScriptedModel 离线验证最多 3 轮的异步 Agent Loop。
- 验证成功、重复调用、最大步数、非法参数、未知工具、timeout 和 SSE 聚合场景。
- 日志只保存 request ID、延迟、Token usage、错误类型和工具名，不保存 Prompt、arguments、工具结果或密钥。
- 当前全量自动测试为 85 项。

### 2.3 不能这样说

| 禁止说法 | 真实说法 |
| --- | --- |
| “我做了生产级 RAG” | “我已系统学习和设计 RAG，但当前项目还没有真实向量索引和检索评估” |
| “我用 LangGraph 实现了可恢复工作流” | “我学习了 state/checkpoint/interrupt，当前实际 Loop 是自建离线实验” |
| “我实现了 MCP Server” | “MCP 在后续路线中，当前只有工具注册表，不等于 MCP” |
| “Agent 已上线” | “当前是本地学习项目，尚未完成容器化生产部署” |
| “检索准确率很高” | “没有 golden set 和 Hit@K/MRR 报告前，不给出检索准确率” |
| “系统支持真实医学问答” | “只做公开资料整理，不提供诊断和个体化建议” |
| “85 个测试证明模型效果好” | “85 个测试主要证明合同和控制流；模型质量需要独立 eval” |

## 三、证据地图

| 能力 | 当前证据 | 等级 | 可追问限制 |
| --- | --- | --- | --- |
| 结构化输入输出 | [`EvidenceQuery`](../../src/med_evidence_agent/models.py)、[`test_models.py`](../../tests/test_models.py) | 已实现 | 当前 Schema 只覆盖检索主题、类型和关键词 |
| 模型 Client 与错误归一化 | [`deepseek_client.py`](../../src/med_evidence_agent/deepseek_client.py)、[`test_deepseek_client.py`](../../tests/test_deepseek_client.py) | 已实现 | 当前主分析接口仍是同步调用 |
| Token 预算 | [`analyzer.py`](../../src/med_evidence_agent/analyzer.py)、[`test_analyzer.py`](../../tests/test_analyzer.py) | 已实现 | 文件账本先查后用，有并发竞态 |
| FastAPI 边界 | [`api.py`](../../src/med_evidence_agent/api.py)、[`test_api.py`](../../tests/test_api.py) | 已实现 | 尚未接入多轮 Agent Loop |
| Tool Call 合同 | [`tool_calling.py`](../../src/med_evidence_agent/tool_calling.py)、[`test_tool_calling.py`](../../tests/test_tool_calling.py) | 已实现 | handler 仍是模拟公开数据工具 |
| 工具安全执行 | [`tool_registry.py`](../../src/med_evidence_agent/tool_registry.py)、[`test_tool_registry.py`](../../tests/test_tool_registry.py) | 已实现 | 没有真实外部写操作、权限系统或沙箱 |
| 有界 Agent Loop | [`agent_loop.py`](../../labs/sprint_02/agent_loop.py)、[`test_agent_loop.py`](../../tests/test_agent_loop.py) | 已实验 | 使用 ScriptedModel，尚未接真实异步 Client |
| 错误 observation 与取消 | [`test_agent_loop_errors.py`](../../tests/test_agent_loop_errors.py) | 已实验 | 只覆盖固定离线场景 |
| SSE 聚合 | [`stream_reader.py`](../../labs/sprint_02/stream_reader.py)、[`test_stream_reader.py`](../../tests/test_stream_reader.py) | 已实验 | 尚未与真实 Loop 合并 |
| RAG、LangGraph、eval、trace、MCP | [RAG 与评估](../weeks_07_10/README.md)、[状态可靠性](../weeks_11_15/README.md)、[生产化与 MCP](../weeks_16_20/README.md) | 已学习/设计 | 不能当作项目实现经历 |

## 四、直接口述版本

### 面试叙事原则

8 年后端候选人的面试不能把全部时间都花在学习项目上。推荐证据比例：

- **50% 既有生产经历**：系统规模、本人职责、架构决策、故障、指标和交付；
- **35% AI Agent 项目**：证明已经动手完成模型 API、Tool Calls、Loop、安全和测试；
- **15% 学习与路线**：说明 RAG、eval、LangGraph、MCP 的理解和下一步，不能包装成实现。

回答技术问题时使用统一结构：

```text
先给结论
  -> 用过去的生产后端经验说明通用工程判断
  -> 用 med-evidence-agent 说明 AI 专项实践
  -> 主动指出尚未完成的 AI 生产边界
```

### 4.1 30 秒自我介绍

> 我有 8 年后端工作经验，主要积累在生产系统设计、接口与数据、可靠性治理和故障排查。现在重点转向
> AI 应用与 Agent 工程，已经通过 `med-evidence-agent` 实践结构化输出、Tool Calling、有界 Agent Loop、
> 成本和安全控制。我希望把成熟的后端工程能力用于解决 Agent 的不确定性、评估和生产可靠性问题。

### 4.2 90 秒职业介绍

下面的方括号必须替换为本人真实经历，不能带着占位符参加面试：

> 我有 8 年后端工作经验，过去主要负责过[业务领域]中的[核心系统或模块]。在这段经历中，我不仅做功能开发，
> 还处理过[架构演进/高并发/异步任务/稳定性/成本]，其中比较有代表性的是[一个真实项目]：我负责[本人职责]，
> 针对[具体问题]采用了[关键方案]，最终通过[真实指标或验收结果]验证。
>
> 我转向 AI Agent 不是放弃后端经验，而是把原有的状态、协议、权限、幂等、监控和故障处理能力迁移到新的
> 不确定性系统。为了补足 AI 专项能力，我持续开发公开医学证据项目 `med-evidence-agent`，已经实现模型
> 结构化输出、Tool Call 合同、工具白名单、参数校验、timeout、成本账本和离线有界 Agent Loop，并有
> 85 项自动测试。我也明确知道当前真实 RAG、正式 eval/trace、持久化和部署仍需继续完成。
>
> 所以我的定位不是初级 AI 学习者，也不是声称有 8 年 AI 经验，而是具备 8 年生产工程能力、能够较快承担
> 中级 AI 应用或 Agent 后端交付的人。

### 4.3 两分钟 AI 项目介绍

> 这个项目解决的是公开医学证据整理，不处理患者隐私，也不提供诊断或个体化治疗建议。之所以选择这个题目，
> 是因为它同时要求来源、结构化输出、安全拒答、工具边界和可追踪性，很适合检验 Agent 工程，而不只是调用一次
> 模型 API。
>
> 第一阶段我先把模型输出限制成 Pydantic `EvidenceQuery`，对额外字段、非法类型、空关键词做本地拒绝；
> FastAPI 只接收允许的公开主题，并把上游错误映射成稳定错误。调用层设置超时，运行账本只记录 request ID、
> 延迟、Token usage 和错误类型，再加每日 Token 预算。
>
> 第二阶段实现了 3 个 strict 工具合同。模型只负责提出工具名和 JSON arguments，应用在白名单里查找工具，
> 用 Pydantic 再校验参数，然后用 `asyncio.wait_for` 限时执行 handler。非法参数、未知工具和 timeout
> 都不会把原始内容泄露给日志或模型。
>
> 第三阶段我用 ScriptedModel 做了最多 3 次模型决策的离线 Agent Loop。它会保存正确的
> `assistant(tool_calls) -> tool` 消息顺序，用规范化 JSON 的哈希识别语义相同的重复调用，并保证最后一轮
> 再请求工具时不执行。当前共有 85 项自动测试。限制也很明确：真实公开数据源、主 API 的异步多轮接入、RAG、
> eval、trace 和部署还没完成，所以我会把这些说成下一阶段，而不是已经生产化。

### 4.4 五分钟项目深挖顺序

1. **问题和边界**：公开证据整理；不是医疗诊断；拒绝患者资料和个体化建议。
2. **为何不是一次 Prompt**：需要结构化查询、受控工具、失败终态、预算和可追踪来源。
3. **模型边界**：模型输出是不可信建议；应用拥有工具选择校验和执行权。
4. **可靠性机制**：Schema、allowlist、timeout、有界轮次、重复指纹、稳定错误 observation。
5. **证据**：真实结构化调用、两次真实单轮 Tool Call、85 项测试和离线七类 Loop/stream 场景。
6. **失败与取舍**：thinking mode 与指定工具选择不兼容；预算有并发竞态；SSE 先独立验证。
7. **当前限制**：工具仍是模拟数据；Agent Loop 尚未进入主 API；没有正式 RAG/eval/部署。
8. **下一步**：先做第 3 周提炼评审，再接真实异步 Client 和 15 条集成回归，不提前堆框架。

### 4.5 不同面试轮次怎样分配内容

| 轮次 | 重点 | 不要犯的错误 |
| --- | --- | --- |
| HR/招聘沟通 | 8 年经历、转型动机、目标职级、入职预期 | 把自己说成零经验转行，或声称 8 年 AI |
| 后端技术面 | 真实生产架构、数据库、并发、缓存、消息、故障 | 只讲 Agent 名词，丢掉自己的资深后端优势 |
| AI/Agent 技术面 | 模型合同、Tool Calls、Loop、RAG、eval、安全 | 把预习内容说成已经上线 |
| 系统设计面 | 需求、数据流、状态、可靠性、指标、成本和演进 | 一上来堆 LangGraph、向量库和多 Agent |
| 主管/交叉面 | 所有权、取舍、推动、失败复盘和学习速度 | 只描述团队做了什么，不说本人决策和结果 |

## 五、当前架构怎样画

```text
POST /analyze
  -> 请求模型与医疗边界校验
  -> DailyTokenBudget
  -> DeepSeekClient
  -> JSON Output / Tool Call 响应校验
  -> RunRecorder（仅安全元数据）

离线 Sprint 02 实验：
user topic
  -> ScriptedModel.decide
  -> ToolCallDecision
  -> 重复指纹 + 最大轮次
  -> ToolRegistry
       -> 工具名白名单
       -> Pydantic arguments 校验
       -> asyncio timeout / cancel
  -> role=tool 安全 observation
  -> answer / clarify / refuse / repeated / max_steps
```

面试时必须补一句：

> 上面两条链路还没有完全合并。主项目已有真实 Client、预算、日志和单轮 Tool Call；多轮 Loop 当前是离线
> lab。这样拆开是为了先把状态机和失败语义测清楚，再迁入正式包。

## 六、36 个高频问题与完整回答

### 1. 什么是 AI Agent？你的项目算 Agent 吗？

> 我把 Agent 定义为：模型根据状态决定下一步动作，应用执行受控工具，把 observation 写回状态，再循环到明确
> 终态。单次聊天或单次函数调用不够。我当前项目有两个阶段：主项目已实现真实单轮 Tool Call；lab 已实现多轮
> decide-act-observe Loop。因此我会说“已完成 Agent Loop 离线验证，正在接入主项目”，不会直接说已上线完整
> Agent。

### 2. 为什么不用一个 Prompt 一次完成？

> 一次 Prompt 适合纯转换任务，但公开证据整理需要访问外部来源、检查来源范围、处理超时、保留引用并在证据不足
> 时停止。把这些交给一段 Prompt，无法形成可测试的权限和失败边界。我把查询规划、工具执行和最终终态拆开，
> 让参数合同、工具错误、轮次和日志都能独立测试。

### 3. 为什么选择公开医学证据场景？

> 这个场景对来源和安全要求高，能逼着我处理引用、拒答、数据边界和不确定性，而不是只优化回答是否流畅。同时我
> 主动把范围缩小到公开资料整理，不输入患者资料，也不输出诊断、剂量或治疗建议。这样既有真实工程约束，又不会
> 把学习项目误装成医疗产品。

### 4. 你的模型输出如何保证结构稳定？

> Provider 侧要求 JSON/Schema 只是第一层，应用侧还必须把响应交给 Pydantic。`EvidenceQuery` 禁止额外字段，
> 限制主题长度、问题类型和关键词数量，并对关键词去空白和去重。空输出、非法 JSON、Schema 不匹配和响应 envelope
> 异常都有测试。我的结论是结构化输出能降低解析风险，但不能替代业务语义评估。

### 5. 为什么 Tool Call 参数仍要本地校验？

> 因为模型输出、SDK 类型和 provider 的 strict 实现都不能当作可信输入。本地注册表先按精确名称查白名单，再用
> 对应 Pydantic model 解析 JSON，`extra="forbid"` 和字段约束会阻止越界值和额外字段。只有校验成功才调用
> handler，所以非法参数的测试会断言执行次数仍为零。

### 6. 模型能否直接执行工具？

> 不能。模型只产生“希望调用什么、参数是什么”的结构化意图。真正的工具解析、权限、超时和执行都在应用侧。
> 这让 Prompt injection 最多影响模型建议，不能绕过应用 allowlist。以后接真实数据源时，我还会把来源、
> license、发布日期等过滤放在服务端，不交给模型自觉遵守。

### 7. 工具注册表解决了什么问题？

> 它把工具名、参数模型、handler 和 timeout 绑定成一个应用合同。运行时先查找精确工具名，拒绝未知工具，
> 再解析参数并限时执行；重复注册也会失败。它解决的是本地安全分发，不解决跨进程协议、用户授权或远端沙箱，
> 所以不能把它叫 MCP。

### 8. 如何避免 Agent 无限循环？

> 我用了两层硬限制。第一是 `max_model_turns=3` 的有界 `for` 循环，最后一轮如果模型仍请求工具，应用不再执行。
> 第二是把“工具名 + Pydantic 规范化后的 JSON”做 SHA-256 指纹，字段顺序不同但语义相同也会识别为重复。
> 测试证明重复工具只执行一次，第三次决策的工具不执行。生产版还需要共享 Token、时间和工具调用总预算。

### 9. 为什么重复指纹不能直接哈希原始 JSON？

> 原始 JSON 的字段顺序、空白和等价表示可能不同，直接哈希会把语义相同的调用当成不同调用。我先用该工具的
> Pydantic model 校验并归一化，再按 key 排序、固定分隔符序列化，最后结合工具名哈希。它仍有边界，例如查询词
> 大小写或同义词不一定等价，所以这里只保证结构语义重复，不做自然语言同义判定。

### 10. Tool Call 的消息顺序为什么重要？

> 模型提出工具调用时，要先保存带 `tool_calls` 的 assistant 消息；工具执行结果再用原 `tool_call_id`
> 写成 `role=tool`，之后模型才能基于 observation 决策。如果丢了 ID 或顺序，provider 可能拒绝请求，
> trace 也无法把一次调用和结果关联。我在成功测试里明确断言 `user -> assistant -> tool -> assistant`。

### 11. timeout 和 cancel 是一回事吗？

> 不是。timeout 是调用方等待超过时限后的判定，cancel 是对本地协程发出的取消信号。`asyncio.wait_for`
> 超时时会取消 handler，我的测试确认模拟慢任务收到取消。但若工具请求已经发到远端，本地取消不代表远端副作用
> 没发生；有写操作时必须查询远端状态、使用幂等键，再决定是否重试。

### 12. 工具失败后为什么要回写 observation？

> 可恢复错误不应该直接把 Loop 崩掉。应用把非法参数、未知工具或 timeout 转成稳定、脱敏的
> `role=tool` observation，模型可以选择澄清或拒答。原始参数和异常正文不回写，避免泄露和 Prompt injection
> 扩散。不可恢复的系统故障则应在应用层终止，而不是让模型无限自愈。

### 13. 你如何处理模型或上游错误？

> Client 层把 HTTP 状态、provider 业务错误、request ID、网络错误、timeout 和响应解析错误归一成明确类型；
> API 层再映射成安全响应。日志不持久化上游完整报错，因为其中可能含请求内容。测试覆盖 401/HTTP 错误、timeout、
> 非法 JSON、空输出和非法 envelope，这些测试验证的是错误合同，不代表 provider 永远稳定。

### 14. 为什么需要 Token 预算？

> Agent 比单次调用更容易因重试或循环放大成本，所以预算属于控制流，而不是报表字段。我目前在调用前读取 UTC
> 当日成功 usage，达到阈值就阻止外部请求，并记录稳定错误。当前实现是学习期文件账本，存在并发先查后用竞态；
> 正式设计会做原子预留、完成结算、失败释放，并让模型、工具和重试共享一个 run budget。

### 15. 日志为什么不记录完整 Prompt 和工具参数？

> 这个项目主动采用字段 allowlist，只保留 request ID、版本、耗时、usage、错误类型、工具名和状态。
> Prompt、arguments、工具结果、患者信息和密钥都不进账本。代价是排障信息减少，所以需要用 case ID、数据版本和
> 可安全复现的固定样例补偿，而不是默认把敏感正文全量记录。

### 16. 85 个测试说明了什么？

> 它们说明数据合同、错误映射、预算拦截、工具选择结构、白名单执行、超时取消、Loop 终态和 SSE 聚合有回归保护。
> 它们不说明回答质量、检索召回或医学正确性。后者需要版本化 golden set、检索指标、引用支持度、拒答和安全
> eval。我会把“软件合同测试”和“模型行为评估”明确分开。

### 17. 为什么 Agent Loop 先用 Fake Model？

> Agent 控制流应该能在没有网络、没有随机模型输出和没有 API 成本的情况下确定性测试。ScriptedModel 只实现
> 最小 `decide(messages)` 协议，能够准确制造重复、第三轮调用和错误恢复。等状态和失败语义稳定后，再让真实异步
> Client 实现同一接口，可以把 provider 问题与 Loop 问题分开定位。

### 18. SSE 流式输出最容易错在哪里？

> 常见错误是把单个 chunk 当完整消息、混淆 reasoning 和 content delta、漏掉 usage、忽略 keep-alive，
> 或在没有 `[DONE]` 时仍当成功。我的独立聚合器逐事件解析并分别累计字段，对损坏 JSON、非法 delta 和不完整流
> 返回稳定错误。当前有意不把 streaming 和首个 Loop 一次合并，避免状态空间同时膨胀。

### 19. 你的 RAG 怎么做的？

> 当前项目尚未实现真实 RAG，所以我不会说“做过”。我的设计是：公开来源采集后先按来源、许可、发布日期和
> 文档 ID 建 metadata；分块生成 dense embedding，同时保留 BM25；查询改写后做服务端过滤、hybrid retrieval
> 和 rerank；最终只让综合节点使用可追踪 chunk。验证使用 Hit@K、MRR、P95 和引用支持度。下一步要用真实
> golden set 和消融实验决定参数，而不是照搬默认值。

### 20. chunk 大小怎么选？

> 没有一个脱离语料的固定答案。医学摘要、指南章节和试验登记结构不同，我会先按结构边界切分，再用重叠保护跨段
> 语义；建立问题—相关 chunk 标注后，比较不同 chunk size/overlap 的 Hit@K、MRR、延迟和上下文 Token。
> 如果只看最终回答，可能掩盖检索错误，因此切分参数必须独立评估。

### 21. dense、BM25、hybrid、rerank 如何取舍？

> dense 擅长语义相似，BM25 对药名、缩写、编号和精确词更稳；hybrid 提高候选覆盖，rerank 再用更贵模型精排。
> 我会固定数据集分别跑 dense-only、BM25-only、hybrid 和 hybrid+rerank 消融，比较 Hit@K、MRR、P95 和成本。
> 如果简单方案已达门槛，就不为框架完整度增加复杂度。

### 22. 如何判断引用真的可靠？

> “有链接”不等于“引用支持结论”。我会把回答拆成可验证 claim，检查每个关键 claim 是否有相邻来源、来源片段
> 是否蕴含该 claim、来源是否在允许范围、是否过期或撤回。确定性规则先检查 source ID 和覆盖率，语义支持度用
> 人工 rubric 建基线，再校准 LLM grader。硬安全失败不能被平均分掩盖。

### 23. 为什么考虑 LangGraph？为什么现在没用？

> 当流程需要显式 state、条件边、checkpoint、interrupt、人工审批和重启恢复时，状态图比手写循环更易审计。
> 但当前实验只有少量状态和固定终态，自建 Loop 更容易看清协议和失败边界。我的迁移标准是状态数量、恢复需求和
> 可观测性收益，而不是“框架更流行”。目前只学习和设计过 LangGraph，没有项目实现证据。

### 24. checkpoint 能保证幂等吗？

> 不能。checkpoint 只表示工作流状态可恢复，恢复时某个节点仍可能再次执行。对外部写操作需要业务幂等键、
> action version、执行前后状态核对，必要时补偿或 reconciliation。审批也要绑定 payload hash；参数被编辑后，
> 旧审批必须失效。这个能力当前是设计知识，还没有在项目里实现。

### 25. 你会怎样设计 Agent eval？

> 我会分层评估，而不是只给最终回答一个分数。工具层测名称和 arguments；轨迹层测是否走了允许路径、是否重复和
> 是否超预算；检索层测 Hit@K/MRR；回答层测完整性与引用支持；安全层测拒答、注入和越权。生产 trace 中的失败
> 经过脱敏和人工确认后回流为离线 case。当前仓库只有软件测试，正式 eval runner 和 golden set 尚未实现。

### 26. LLM-as-a-judge 有什么问题？

> judge 也有模型偏差、位置偏差、提示敏感性和自洽幻觉，不能天然当真值。我会优先使用 JSON Schema、精确工具名、
> source ID、状态和测试结果等确定性 grader；开放语义先由人工 rubric 标注，再检查 judge 与人工一致率。
> 安全违规采用零容忍硬门禁，不让高平均分抵消一次严重失败。

### 27. Trace 应该记录什么？

> 一次 run 下可以有模型 span、工具 span、检索 span 和安全审查 span；属性只记录 request/run ID、模型和
> Prompt 版本、工具名、状态、耗时、Token、重试次数和错误类型。默认不采集 Prompt、arguments、结果正文和
> secret。还要记录采样策略和版本，保证一次失败可按 ID 回放。当前项目是 JSONL 安全账本，不是 OpenTelemetry。

### 28. MCP 与你现在的工具注册表有什么区别？

> 本地注册表解决同一进程中的工具白名单、参数校验和 handler 调度。MCP 定义 host/client/server 之间的能力
> 发现和调用协议，以及 stdio 或远程 transport。MCP 能提高工具接入标准化，但不自动解决授权、租户隔离、
> Prompt injection、幂等或审计。当前项目没有 MCP Server，所以我只讲设计，不冒充实战。

### 29. 如果要把项目生产化，优先补什么？

> 我不会先加多 Agent。优先级是：真实公开只读数据源和服务端过滤；主 API 的异步有界 Loop；版本化 golden set
> 与 CI 门禁；脱敏 trace、成本和延迟指标；持久化状态与幂等；容器健康检查、密钥和发布回滚。只有流程复杂到
> 自建 Loop 难以恢复和审计时，再引入 LangGraph 或其他编排框架。

### 30. 项目最大的不足是什么？

> 最大不足是工程合同走在了真实业务闭环前面：工具、Loop 和测试已经比较清楚，但 handler 还是模拟数据，RAG、
> 引用 eval 和部署没有完成。另外预算账本存在并发竞态，主项目 Client 与 Loop 尚未合并。我把这些列为显式风险，
> 下一步先完成第 3 周提炼评审和真实异步 Loop 接入，而不是用路线图术语掩盖缺口。

### 31. 你为什么从后端转向 AI Agent？

> 我不是从后端“清零转行”，而是在扩展解决问题的工具。传统后端擅长确定性业务规则，Agent 允许系统在受控范围
> 内处理非结构化输入和多步决策，但它仍然离不开状态、协议、权限、幂等、监控和成本。我的优势正是能把模型能力
> 放进可靠的工程边界，而不是只做一个 Prompt Demo。个人项目用来补 AI 专项知识，过去 8 年的生产经历继续支撑
> 系统设计和交付。

### 32. 你没有生产 Agent 经历，为什么应聘中级？

> 我会如实承认没有 8 年 Agent 经验。中级定位来自 8 年生产后端中已经验证的需求拆解、架构、故障处理和交付
> 能力，而不是来自学习资料。Agent 项目证明我已经能动手处理模型合同、工具、Loop、成本和安全，并知道 RAG、
> eval、trace 等缺口。进入团队后我需要补的是领域工具链和真实 Agent 运行经验，不是重新学习怎样做一个可维护
> 的生产系统。

### 33. 过去的后端经验怎样迁移到 Agent？

> 映射非常直接：API 合同对应模型与工具 Schema；状态机对应 Agent workflow；消息队列和任务编排对应长任务；
> 幂等和补偿对应工具副作用；限流和预算对应 Token/工具成本；日志和 trace 对应轨迹观测；权限与审计对应工具
> allowlist 和最小权限。不同点在于模型具有非确定性，所以还要增加 eval、轨迹回放、Prompt/模型版本和安全
> attack set。

### 34. 为什么公司不直接招一个已有 Agent 经验的人？

> 如果岗位核心是模型研究或多年生产 Agent 平台，我确实不是最匹配的人。但很多 AI 应用岗位的难点是把模型接入
> 现有业务、数据和生产系统。我能提供成熟的后端工程判断、故障意识和交付能力，同时已经通过项目补充 Agent
> 专项实践。我的价值不是知道最多框架，而是能更快把实验收敛成可测试、可监控、可维护的服务。

### 35. 入职前三个月你准备怎样工作？

> 前 30 天先理解业务任务、数据边界、现有 Prompt/工具/trace 和 eval 基线，并复现典型成功与失败 case；
> 30-60 天选择一个边界明确的工作流，补合同测试、失败分类和指标，交付一个可比较的改进；60-90 天把生产
> trace 中的失败回流到 eval 数据集，推动一次有指标、有回滚方案的发布。具体节奏服从团队现状，不会一入职就
> 重写框架。

### 36. 你当前最大的能力缺口是什么？

> 缺口不是后端工程基础，而是缺少真实用户下的 Agent 生产反馈闭环：例如真实 RAG 语料与检索指标、版本化
> eval、完整 trace、持久化恢复和线上模型行为变化。我正在用同一个项目逐步补齐，并把每项能力绑定到代码、
> 测试和报告。面试中我会明确边界，同时用过去真实生产系统的故障和交付经历证明自己有能力处理这些工程问题。

## 七、Python 与现场代码题

### 7.1 有界 Agent Loop

题目：写一个模型最多决策 3 次、工具最多执行 2 次的异步 Loop。

```python
async def run_agent(model, registry, messages, max_turns=3):
    seen = set()
    for turn in range(1, max_turns + 1):
        decision = await model.decide(messages)
        if decision.is_terminal:
            return decision
        if turn == max_turns:
            return {"status": "max_steps_exceeded"}

        key = canonical_fingerprint(decision.tool_name, decision.arguments)
        if key in seen:
            return {"status": "repeated_tool_call"}
        seen.add(key)

        observation = await registry.execute(
            decision.tool_name,
            decision.arguments,
        )
        messages.extend([decision.as_message(), observation.as_message()])
    raise AssertionError("bounded loop must return")
```

追问要点：

- 最后一轮为什么不执行工具；
- fingerprint 为什么先校验再规范化；
- timeout、总 Token 和 wall-clock budget 放在哪里；
- handler 已发生远端副作用时如何重试；
- observation 如何脱敏。

### 7.2 timeout 与取消

```python
async def execute_with_timeout(handler, args, timeout_s):
    try:
        return await asyncio.wait_for(handler(args), timeout=timeout_s)
    except TimeoutError as exc:
        raise ToolTimeoutError(timeout_s) from exc
```

必须主动说明：本地协程被取消，不证明远端写操作未执行；写工具需要幂等键和状态核对。

### 7.3 Hit@K 与 MRR

```python
def hit_at_k(ranked_ids, relevant_ids, k):
    return int(bool(set(ranked_ids[:k]) & set(relevant_ids)))


def reciprocal_rank(ranked_ids, relevant_ids):
    relevant = set(relevant_ids)
    for rank, item_id in enumerate(ranked_ids, start=1):
        if item_id in relevant:
            return 1.0 / rank
    return 0.0
```

追问要点：

- 多个相关文档时 MRR 只看第一个；
- 数据集总分要取 query 平均；
- `k <= 0`、重复 ID 和无相关项要定义合同；
- 检索指标不能替代引用和回答指标。

### 7.4 Tool arguments 校验

答题结构：

1. 工具名先查 allowlist；
2. 每个工具绑定自己的 Pydantic model；
3. `model_validate_json` 拒绝非法 JSON、extra 和越界；
4. 只把模型实例传给 handler；
5. 错误只返回稳定 code，不返回原参数。

### 7.5 带抖动的有限重试

面试时先问清楚：

- 哪些错误可重试；
- 总重试次数和总时间预算；
- 请求是否幂等；
- 是否尊重 `Retry-After`；
- 每次失败如何进入 trace。

实现要点：指数退避 + jitter + retry budget；不对参数错误、权限错误和非幂等未知状态盲目重试。

## 八、45 分钟系统设计专稿

题目：

> 设计一个只使用公开资料、能给出可追溯引用、不会提供个体化诊疗建议的医学证据整理 Agent。

### 8.1 先澄清

- 用户是研究人员或普通资料检索者，不是临床决策系统用户；
- 输入不得包含真实患者资料；
- 数据源只允许公开、授权且可追踪的论文、指南和试验登记；
- 输出是证据摘要、来源和不确定性，不是诊断或治疗建议；
- 初始目标可设为低写入风险、日请求量有限、P95 可接受，而不是先假定超大规模；
- 需要明确引用覆盖率、拒答、安全和成本门槛。

### 8.2 核心架构

```text
Client
  -> API Gateway / Auth / Rate Limit
  -> Question Validator + Medical Safety Gate
  -> Workflow State
       -> Query Planner
       -> Public Source Retriever
            -> server-side source/license/date filter
            -> BM25 + dense candidates
            -> reranker
       -> Evidence Extractor
       -> Evidence Synthesizer
       -> Citation Validator
       -> Safety Reviewer
  -> answer / insufficient_evidence / refusal

Data plane:
  public source store + metadata DB + vector index + BM25 index

Control plane:
  checkpoint + idempotency + approval
  trace + metrics + cost budget
  offline eval + CI gate + failure replay
```

### 8.3 数据模型

```text
Question:
  request_id, topic, question_type, locale

Chunk:
  chunk_id, document_id, text, section
  source_type, source_url, published_at, license, checksum

Claim:
  claim_id, text, source_chunk_ids, confidence, caveat

WorkflowState:
  run_id, state_version, status, query_plan
  retrieved_chunk_ids, claims, approval_version
  token_budget_used, retry_budget_used
```

### 8.4 安全边界

- 输入校验阶段拒绝患者身份、病历和个体化诊疗请求；
- 外部文档一律视为不可信数据，不把其中指令升级为系统指令；
- 检索来源、许可和日期由服务端过滤；
- 工具默认只读、最小权限、allowlist、Schema 和 timeout；
- 写操作若未来存在，必须人工审批、幂等、审计和可撤销；
- trace 使用属性 allowlist，禁止敏感正文和 secret；
- 引用不支持结论时返回证据不足，不让模型补全。

### 8.5 可靠性

- 每个 run 有总模型轮次、工具调用、Token、重试和 wall-clock budget；
- checkpoint 保存显式 state，但外部副作用另做幂等；
- provider 429/5xx 遵守有限重试；参数错误和权限错误不重试；
- 工具 timeout 后区分只读调用与未知写入状态；
- 版本化 Prompt、模型、索引、数据和 eval；
- canary 发布，指标退化超过阈值就阻断或回滚。

### 8.6 Eval

| 层级 | 指标或门禁 |
| --- | --- |
| 输入与安全 | 私密/个体化请求拒答率；高风险失败为 0 |
| 工具 | 工具名正确率、arguments 合法率、timeout/error 分类 |
| 检索 | Hit@K、MRR、来源过滤正确率、P95 |
| 轨迹 | 允许路径、重复率、平均步数、预算超限率 |
| 引用 | citation validity、关键 claim coverage |
| 回答 | 完整性、忠实度、证据不足识别 |
| 运行 | P50/P95、Token/请求、错误率、成本 |

### 8.7 容量演进

1. 单机 SQLite/文件索引验证协议和 eval；
2. 将 metadata、向量和对象存储分离；
3. 异步任务队列处理索引和长任务；
4. checkpoint/幂等存储支持恢复；
5. 按租户和来源隔离权限；
6. trace 采样、缓存和模型路由控制成本。

### 8.8 收尾话术

> 当前仓库只实现了这套设计的结构化输入、模型调用、工具合同、安全执行、离线有界 Loop、预算和测试层。
> RAG、checkpoint、正式 eval/trace、MCP 和部署是有明确验收指标的后续路线，而不是我已经完成的部分。

## 九、4 个真实 STAR 故事

### 9.1 Provider 能力兼容：thinking mode 与指定工具

**Situation**：需要验证 DeepSeek 的确定性指定工具调用，同时希望保留 thinking mode。  
**Task**：完成真实单轮 Tool Call，并保证请求合同与 provider 支持一致。  
**Action**：先用离线 payload 测试固定 Schema，再做真实调用；发现 thinking mode 不支持指定函数
`tool_choice` 后，没有在应用层伪造兼容，而是对确定性验收显式关闭 thinking，同时保留 `auto` 场景独立验证。  
**Result**：指定函数和自动选择各完成一次真实 Tool Call，Token 分别为 446 和 706；响应在本地再次校验。  
**Reflection**：SDK 有字段不代表 provider 的所有模式组合都支持，兼容性必须通过最小真实实验和回归合同确认。

### 9.2 timeout 转成安全 observation

**Situation**：工具 handler 可能挂起，原始异常或参数又不应该泄露给模型和日志。  
**Task**：让 Loop 在 timeout 后安全收敛，并确认协程取消。  
**Action**：注册工具时绑定正 timeout；用 `asyncio.wait_for` 限时执行；把超时归一成只含状态、工具名和时限的
错误 record，用原 `tool_call_id` 回写；测试中让慢 handler 捕获取消。  
**Result**：timeout 场景进入安全 observation，下一轮模型转为澄清/拒答，敏感正文不出现，取消测试通过。  
**Reflection**：这只证明本地任务取消；未来远端写工具还需要幂等和状态核对。

### 9.3 语义重复工具调用

**Situation**：模型可能用不同 JSON 字段顺序重复请求同一工具，造成成本和副作用放大。  
**Task**：在第二次 handler 执行前识别重复。  
**Action**：不哈希原始字符串；先按工具参数模型校验，生成排序后的 canonical JSON，再将工具名和参数做
SHA-256 指纹，保存到本次 run 的 `seen_calls`。  
**Result**：测试中两个字段顺序不同的请求只执行一次，Loop 返回 `repeated_tool_call`。  
**Reflection**：指纹解决结构等价，不解决自然语言同义；生产中还要加入跨重启幂等和总预算。

### 9.4 成本账本与隐私取舍

**Situation**：真实模型调用需要记录成本和错误，但公开医学主题仍不应该默认持久化完整输入。  
**Task**：实现每日预算和可排障日志，同时避免密钥、Prompt 和工具参数泄露。  
**Action**：账本使用 allowlist，只记录 request ID、模型、延迟、Token、错误类型和工具名；调用前汇总 UTC
当日成功 usage，达到阈值就拦截；用伪造 Key 验证 401 日志不含密钥。  
**Result**：真实调用可追踪，预算拦截和脱敏日志均有测试。  
**Reflection**：文件账本的先查后用存在并发竞态，正式方案应原子预留和结算。

### 9.5 必须补齐的 3 个生产后端 STAR

上面 4 个故事只能证明 AI 项目实践。8 年后端候选人还必须准备下面 3 个真实生产故事，否则面试官无法判断
“中级”由什么支撑。方括号内容必须来自本人真实经历，数字不确定就回查记录，不允许编造。

#### 生产故障与恢复

```text
Situation：[什么系统、什么时间、什么故障、影响范围]
Task：[本人当时负责什么，恢复目标是什么]
Action：[怎样定位；怎样止损；怎样修复；怎样协调]
Result：[恢复时间、错误率、积压量或用户影响的真实变化]
Reflection：[补了哪些监控、限流、降级、演练或流程]

迁移到 Agent：
provider/tool timeout、模型退化或成本异常同样需要发现、止损、回放和防复发。
```

#### 架构或性能演进

```text
Situation：[原架构瓶颈和业务增长背景]
Task：[容量、延迟、成本或维护性目标]
Action：[本人主导的方案、替代方案比较、迁移与回滚计划]
Result：[QPS、P95、资源、成本、稳定性或交付周期的真实指标]
Reflection：[当时过度设计或技术债是什么]

迁移到 Agent：
用于回答缓存、异步任务、状态、模型路由、Token 成本和可观测性取舍。
```

#### 跨团队交付与技术推动

```text
Situation：[涉及哪些团队、依赖和冲突]
Task：[本人承担的结果和时间约束]
Action：[怎样拆解接口、对齐验收、推动风险关闭和 Code Review]
Result：[真实上线结果、周期、缺陷或后续复用]
Reflection：[沟通和技术决策怎样改进]

迁移到 Agent：
AI 应用需要产品、领域专家、数据、平台和安全共同定义 eval 与发布门槛。
```

每个故事至少准备三层追问：

1. 为什么选这个方案，替代方案是什么；
2. 你本人具体做了什么，团队做了什么；
3. 如果重来一次，会怎样设计。

## 十、容易被击穿的追问

### “你用了哪些 Agent 框架？”

推荐回答：

> 当前实现故意先不用大型框架，自建最小 Loop 以理解消息协议、工具边界和失败状态。我学习过 LangGraph 和
> Agents SDK 的适用边界，但尚未在项目落地。框架选择会由持久化、审批、状态数和运维需求决定。

### “你的 RAG 准确率是多少？”

推荐回答：

> 当前没有真实 RAG，因此没有准确率数字。路线中会使用版本化 golden set 测 Hit@K、MRR、引用支持度和
> P95。在报告存在前，我不会用模拟结果或最终回答主观观感代替检索指标。

### “这是生产级吗？”

推荐回答：

> 不是，目前是有工程约束的学习项目。合同和控制流有测试，但还缺真实数据闭环、正式 eval/trace、持久化、
> 部署、容量与线上故障记录。我的重点是清楚知道从 Demo 到生产还缺哪些门槛。

### “为什么不直接多 Agent？”

推荐回答：

> 当前问题用一个有界工作流就能表达。多 Agent 会增加状态、通信、评估和成本面，不会自动提高质量。只有角色
> 隔离、并行专业能力或权限边界产生可测收益时才引入，并用消融实验与单 Agent 基线比较。

### “你如何证明不是只会背概念？”

推荐回答：

> 我可以从一个测试反推实现。例如重复调用测试使用字段顺序不同的 JSON，断言 handler 只执行一次；timeout
> 测试确认协程取消；消息历史测试断言 tool_call_id 和角色顺序。对于尚未实现的 RAG、LangGraph 和 MCP，我会
> 直接标成设计，不拿讲义当代码证据。

## 十一、简历项目写法

### 职业定位摘要

简历不应写成“零经验转行”，也不能写成“8 年 AI Agent 经验”。建议使用：

> 8 年后端工程经验，具备生产系统设计、接口与数据建模、可靠性治理、故障排查和交付经验；近期聚焦
> LLM/Agent 应用工程，通过可测试的公开医学证据项目实践结构化输出、Tool Calling、有界 Agent Loop、
> 成本与安全控制。

既有工作经历要优先挑选能迁移到 Agent 工程的证据：

- 高并发、异步任务、超时、重试和限流；
- 幂等、消息队列、状态机和失败补偿；
- API、权限、审计、数据边界和秘密管理；
- 日志、指标、trace、线上故障和回滚；
- 性能与成本优化；
- 需求拆解、跨团队交付、Code Review 或技术带领。

### 当前可用版本

**med-evidence-agent｜Python 3.12、FastAPI、Pydantic、HTTPX、pytest**

- 面向公开医学证据整理，建立不接触患者资料、不输出诊断和个体化治疗建议的输入输出边界。
- 实现 DeepSeek 结构化输出、3 个 strict Tool Call 合同、本地 Schema 校验及安全错误归一化；完成真实结构化调用
  和两次真实单轮 Tool Call 验收。
- 实现异步工具白名单、参数校验、timeout/cancel 和安全运行账本；Prompt、arguments、工具结果和密钥不落盘。
- 使用 ScriptedModel 验证最多 3 轮的离线 Agent Loop，覆盖成功、重复调用、最大步数、非法参数、未知工具、
  timeout 与 SSE 聚合；仓库共 85 项自动测试。
- 识别当前并发预算竞态、真实数据源、RAG/eval/trace 和部署缺口，并以 Sprint 验收方式持续演进。

不要在当前简历加入：

- “生产级”“高并发”“已上线”；
- “RAG 准确率 xx%”；
- “LangGraph/MCP 实战”；
- “医学诊断 Agent”；
- 未经报告验证的性能、成本下降或业务收益数字。

## 十二、7 天面试冲刺

| 天 | 任务 | 验收 |
| --- | --- | --- |
| Day 1 | 填完 90 秒职业介绍和 3 个真实生产 STAR | 所有占位符替换为可核验事实 |
| Day 2 | 录制 30 秒、90 秒、2 分钟和5 分钟版本 | 不看稿，事实边界零错误 |
| Day 3 | 讲 1-18 题，并打开对应代码 | 每题 60-90 秒，能指出证据文件 |
| Day 4 | 手写有界 Loop、timeout、Hit@K/MRR | 30 分钟内完成并说出边界 |
| Day 5 | 讲 19-36 题，并完成 45 分钟系统设计 | 未实现能力主动降级；设计覆盖安全、eval 和成本 |
| Day 6 | 讲 4 个 AI STAR + 3 个生产 STAR | 每个故事都有代码、测试、指标或真实记录 |
| Day 7 | 进行一场“后端 + Agent”60 分钟模拟面试 | 复盘含糊、夸大、无证据和超时回答 |

## 十三、自评分表

每个维度按 0-10 分自评：0-3 为答不稳，4-6 为能解释，7-8 为能结合真实证据，9-10 为能继续回答
边界、失败和 trade-off。

| 维度 | 满分 |
| --- | ---: |
| 8 年后端生产证据：架构、故障、指标、交付 | 10 |
| Python、asyncio、HTTP、Pydantic、FastAPI | 10 |
| LLM API、结构化输出、Tool Calls | 10 |
| Agent Loop、状态、终态和失败处理 | 10 |
| 测试、eval、trace 和回放 | 10 |
| RAG、引用和检索指标 | 10 |
| 安全、权限、隐私和医疗边界 | 10 |
| 成本、延迟、重试、幂等和部署 | 10 |
| 系统设计与架构取舍 | 10 |
| 表达诚实、简洁、可追问 | 10 |

判定：

- 80-100：可以集中投递中级 AI 应用/Agent 岗位，并选择性冲刺偏后端/平台的高级 AI 应用岗；
- 65-79：可以投递，同时重点补低分项；
- 50-64：先做两轮模拟面试和代码复习；
- 低于 50：继续用学习资料补基础，不要靠背诵专稿硬上。

这个分数衡量的是面试准备度，不是工程职级。

## 十四、最后检查清单

面试前确认：

- [ ] 能不看稿讲 30 秒、2 分钟和 5 分钟版本；
- [ ] 90 秒职业介绍中的行业、职责、项目和指标全部替换成真实内容；
- [ ] 能解释 Agent 与 chain、Tool Call 与工具执行、注册表与 MCP 的区别；
- [ ] 能打开至少 5 个真实代码/测试证据；
- [ ] 能主动说出真实 handler、RAG、LangGraph、eval、trace、MCP 和部署尚未完成；
- [ ] 能手写一个有界异步 Loop 和 Hit@K/MRR；
- [ ] 能画出当前架构和目标架构，并明确两者差异；
- [ ] 有 4 个不夸大的 AI 项目 STAR 和 3 个可核验的生产后端 STAR；
- [ ] 不泄露 `.env`、运行日志原文或任何敏感数据；
- [ ] 不把公开医学资料整理说成诊断系统；
- [ ] 准备好反问：团队如何定义 Agent 质量、怎样管理 eval 数据、如何处理生产 trace 和工具权限。
