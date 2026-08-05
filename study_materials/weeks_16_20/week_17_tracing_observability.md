# 第 17 周：trace、OpenTelemetry 与脱敏可观测性

## 读到这里先懂这几个词

- **可观测性**：通过系统输出的信号推断内部发生了什么，主要用于回答“哪里慢、哪里错、影响多大”。
- **trace（轨迹）**：一次请求跨多个步骤的完整路径；**span** 是路径中一个有开始、结束和耗时的操作。
- **OpenTelemetry**：生成、关联和导出 trace、metric 等信号的开放标准与工具集，不是日志存储平台。
- **脱敏 / redaction**：在信号离开业务步骤前删除或替换 Prompt、工具正文、密钥等不应记录的内容。
- **P50 / P95**：50% / 95% 请求不超过的延迟分位数，比只看平均值更能暴露慢请求。

## 本周目标

给一个两步工具流程增加 OpenTelemetry trace，输出 P50/P95、Token/估算成本和错误率，并验证：

- 每个 eval case 都能通过 `request_id` 关联到完整结构化轨迹；
- 模型、Prompt、workflow、tool schema、语料和索引版本可追踪；
- 日志、span attribute 和 exporter payload 都不含敏感正文；
- 可观测性故障不会制造重复业务副作用。

## 一、四类信号不能混淆

| 信号 | 回答的问题 | 示例 |
| --- | --- | --- |
| log | 某一时刻发生了什么？ | `tool_timeout`、request ID |
| trace | 一次请求经过了哪些步骤，父子关系和耗时如何？ | validate → retrieve → synthesize |
| metric | 一段时间内系统趋势如何？ | P95、错误率、Token |
| audit event | 谁在何时批准或触发了高风险动作？ | approval ID、action version |

trace 不是日志拼接；metric 不保存每条请求细节；audit event 需要更强的完整性和留存策略，不能依赖可能采样的普通 trace。

## 二、trace 与 span

- **trace**：一次端到端工作流；
- **span**：有明确开始和结束时间的操作；
- **parent/child**：表示调用嵌套；
- **link**：表示不是父子关系但存在因果联系；
- **context propagation**：让异步任务、HTTP 或队列中的子操作加入正确 trace。

建议的最小 span 树：

```text
med_evidence.analyze
├── input.validate
├── source.retrieve
│   ├── tool.search_pubmed
│   └── source.filter
├── evidence.synthesize
├── safety.review
└── response.render
```

span 名称描述低基数操作类型，不把 `case_id`、工具参数或问题正文拼进名称。

## 三、属性 allowlist

可以记录：

- `request.id`、`run.id`、`case.id`；
- `workflow.name`、`workflow.version`、`node.name`；
- `model.provider`、`model.name`、`model.config_version`；
- `prompt.version` 或内容 hash，不记录正文；
- `tool.name`、`tool.schema_version`、`tool.status`；
- `corpus.version`、`index.version`、`retrieval.strategy`；
- `input_tokens`、`output_tokens`、`estimated_cost`；
- `duration_ms`、`retry_count`、`status`、`error.type`；
- `approval.id`、`action.version`，不记录审批内容正文。

禁止记录：

- API Key、access/refresh token、cookie；
- 真实患者资料、公司资料、私密账号数据；
- 用户问题、完整 Prompt、消息历史；
- tool arguments、tool results、检索 chunk 正文；
- traceback 中未经清洗的 URL/query/header/body；
- 可能含敏感值的自由文本 exception message。

“公开医学问题”也不默认进入 trace，因为未来输入源可能变化，且数据最小化应由合同保证而非靠使用者自觉。

## 四、OpenTelemetry 接入边界

OpenTelemetry 将 API、SDK、processor 和 exporter 分开：

- 可复用库依赖 API，不强制选择后端；
- 应用启动层配置 SDK、资源、processor 和 exporter；
- 业务服务创建稳定 span 和属性；
- exporter 负责发送到本地或外部后端。

不要在每个模块重复初始化全局 `TracerProvider`。测试中使用内存 exporter，并断言 span 名称、父子关系和属性 allowlist。

异步任务需要验证 context 是否传播。手工 `create_task()`、线程池、子进程、队列和重启恢复都可能需要显式 link 或 context
注入，不能因为同步 Demo 正确就假设生产轨迹完整。

## 五、OpenAI Agents SDK tracing 的特殊风险

官方文档当前说明：

- tracing 默认启用；
- generation span 可能保存模型输入/输出；
- function span 可能保存工具输入/输出；
- `trace_include_sensitive_data` 默认是 `True`；
- 可全局、单次运行禁用 tracing，或使用自定义 processor；
- OpenAI Zero Data Retention 组织不能使用该 tracing。

因此若第 14 周实验最终保留 Agents SDK，第 17 周至少显式设置：

```text
trace_include_sensitive_data = false
```

并检查实际 exporter payload。环境变量或配置声明不是验收证据；必须用测试确认没有模型/工具正文外发。

若本项目最终使用 OpenTelemetry 作为统一 trace，应决定：

- 关闭 Agents SDK 内建 exporter，只通过自定义 processor 转换必要事件；
- 或保留两套 exporter，但明确去重、采样和数据边界。

不能无意中把同一次调用发送到两个后端。

## 六、trace 覆盖率 100% 的定义

这里的 100% 是：

```text
每个 eval case 都有一个 root trace
AND 必需节点按该 case 的预期出现
AND 所有 span 都能关联 request_id / run_id
AND 终态和 error type 可解释
```

它不是：

- 100% 请求永久保存全部正文；
- 每个内部函数都创建 span；
- 生产流量全部无采样导出；
- 用 trace ID 当身份或授权凭证。

覆盖率 grader 可以比较 `required_trace_steps` 与实际 span 集合，并检查 orphan span、未结束 span 和重复副作用 span。

## 七、采样与审计

开发/测试可全量记录脱敏 trace；生产采样策略需根据量级设计：

- 正常成功请求按比例采样；
- 错误、timeout、安全拒答和恢复路径提高采样率；
- 高延迟或高成本请求可用 tail sampling；
- audit event 不依赖普通 trace 采样；
- 采样决策不能通过保存正文来完成。

采样率、规则和版本必须进入配置与发布清单。不要承诺“错误 100% 保留”却因 exporter 队列溢出实际丢失。

## 八、指标与基数

### 延迟

- P50：典型请求；
- P95：尾部慢请求；
- 分节点查看 validate/retrieval/model/tool/safety；
- 使用 histogram，不用平均值假装没有长尾。

### 错误

```text
error_rate = 失败请求数 / 可计量请求数
```

按稳定 `error.type` 聚合，不把异常消息作为 label。

### 成本

- 保存 provider 返回的 input/output/cached/reasoning token；
- 成本表必须有版本和生效日期；
- provider 不返回 usage 时标记 `usage_unknown`，不能填 0；
- 估算成本与账单分开。

### 基数控制

适合作为 metric label：环境、status、error type、tool name、固定版本。

不适合作为 metric label：request ID、case ID、URL、用户输入、任意 source ID。高基数值留在脱敏 trace 中按需检索。

## 九、request_id 回放

`request_id` 用于找到：

- code revision；
- config/prompt/model/workflow 版本；
- corpus/index 版本；
- 固定 case ID 或脱敏 fixture；
- 轨迹结构和稳定错误；
- usage、延迟与成本。

“回放”应重新运行相同 fixture 和版本配置，不要求保存生产问题、检索正文或模型完整回答。外部模型本身不确定，因此回放
目标是复现合同、路径和故障，不承诺字面输出完全相同。

## 十、可观测性失败策略

- exporter timeout 不应让只读证据整理请求失败；
- exporter 队列必须有界，不能耗尽内存；
- 失败计数和丢弃数量要有本地 metric；
- flush 有截止时间，进程退出不能无限等待；
- 同步 exporter 不放在主请求关键路径；
- audit event 若必须可靠，应使用独立持久化和告警；
- retry exporter 不能触发工具或模型业务重试。

## 十一、最小实验

固定离线场景：

```text
validate -> search_pubmed(mock) -> get_source_metadata(mock) -> answer/refuse
```

实验输出：

- trace/span 树；
- 每节点 duration；
- P50/P95（使用足够重复样本，并明确只是本机实验）；
- success/error/timeout 计数；
- Token 与成本字段形状；
- span attribute allowlist 检查；
- exporter 故障、取消和 flush 测试。

## 十二、本周验收标准

- 每个 eval case 有唯一 root trace 与 request ID；
- 两步工具流程父子 span 正确，异步 context 不串线；
- 必需节点 trace coverage 为 100%；
- 输出分节点 P50/P95、错误率、usage 和估算成本；
- 模型、Prompt、workflow、tool schema、corpus/index 版本齐全；
- span/log/export payload 敏感字段扫描为 0；
- Agents SDK 若存在，已显式关闭敏感 trace 并验证；
- exporter 故障不重复或阻断业务副作用；
- audit event 与普通 trace 分离；
- 完成第 17 周主项目提炼评审。

## 常见坑

- 把问题或 tool arguments 写进 span 名；
- 把 request ID 作为 metric label；
- 只看平均延迟；
- provider 不返回 usage 时记录 0；
- tracing 默认开启就认为默认安全；
- 用 trace 代替审批审计；
- exporter 失败触发整个 Agent 重试；
- 同时开启内建 tracing 和 OTel exporter 却不去重；
- 以“能在 UI 里看到”为唯一验收。

## 自测题

1. trace、log、metric 和 audit event 各自解决什么问题？
2. 为什么 trace coverage 100% 不等于记录全部输入输出？
3. 哪些字段适合 metric label，哪些会造成高基数？
4. Agents SDK tracing 的默认值为什么不符合本项目边界？
5. `request_id` 回放为什么不要求字面回答完全相同？
6. exporter 失败时主流程与审计分别应如何处理？

## 官方资料

- [OpenTelemetry：Instrumentation](https://opentelemetry.io/docs/concepts/instrumentation/)
- [OpenTelemetry Python：Manual instrumentation](https://opentelemetry.io/docs/languages/python/instrumentation/)
- [OpenTelemetry：Semantic conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/)
- [OpenTelemetry：Trace semantic conventions](https://opentelemetry.io/docs/specs/semconv/general/trace/)
- [OpenAI Agents SDK：Tracing 与 sensitive data](https://openai.github.io/openai-agents-python/tracing/)
- [OpenAI Agents SDK：Usage](https://openai.github.io/openai-agents-python/usage/)
