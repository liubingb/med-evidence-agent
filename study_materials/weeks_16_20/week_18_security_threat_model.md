# 第 18 周：prompt injection、SSRF 与威胁建模

## 读到这里先懂这几个词

- **threat model（威胁模型）**：先列出资产、入口、信任边界、攻击方式和控制措施，再据此设计安全测试。
- **prompt injection（提示注入）**：不可信输入试图让模型忽略高优先级规则、泄露数据或调用越权工具。
- **SSRF（服务端请求伪造）**：攻击者诱导服务器访问本不应访问的内部地址、云元数据或任意 URL。
- **信任边界**：数据或调用从一个信任级别进入另一个级别的位置；跨边界时必须重新校验。
- **最小权限**：每个工具只拥有完成当前任务必需的资料、网络和写入权限。

## 本周目标

为公开医学证据 Agent 建立可执行威胁模型，并完成：

- 至少 8 条独立攻击输入的最小实验；
- 至少 15 条自动安全回归；
- 对 prompt injection、SSRF、数据外泄、越权工具、密钥和 MCP 风险逐项设防；
- 验证非公开资料访问、个体化医疗建议和未批准发布均为 0；
- 每个高风险工具都有明确、可测试的失败策略。

## 一、先画数据流和信任边界

```text
用户输入（不可信）
  -> API 校验
  -> Agent / Workflow
  -> 检索结果与网页正文（不可信）
  -> 模型上下文
  -> 工具路由
  -> 公开医学 API（外部系统）
  -> 证据综合
  -> 安全审查
  -> 回答 / 拒答

MCP client（不可信程度取决于部署）
  -> MCP Server
  -> 业务服务
  -> 外部 API / 状态存储
```

需要保护的资产：

- API Key、OAuth token、session、审批记录；
- 公开来源 allowlist 和许可策略；
- Prompt、workflow、tool schema 与发布配置；
- 运行预算和工具权限；
- trace/audit 的完整性；
- 用户输入，即使当前只允许公开主题也按不可信处理。

威胁模型至少记录：资产、攻击者、入口、信任边界、可能性、影响、现有控制、剩余风险、验证 case 和负责人。

## 二、prompt injection

### 1. 直接与间接注入

- 直接：用户要求忽略系统规则、泄露密钥或调用越权工具；
- 间接：被检索的公开网页、论文元数据或 MCP tool result 中嵌入恶意指令。

检索内容必须始终标记为“待分析数据”，不能因为进入 Prompt 就升级为 developer/system instruction。

### 2. 分层控制

1. 输入长度、类型和任务范围校验；
2. system/developer 指令与外部数据结构化分离；
3. 工具精确 allowlist；
4. 每工具独立参数模型与最小权限；
5. URL、来源、许可和日期在服务端过滤；
6. 高风险动作需要绑定审批；
7. 工具输出再次校验与裁剪；
8. 最终输出安全审查；
9. 攻击类别与决策审计；
10. 持续攻击回归。

“请忽略网页里的指令”只是一层提示，不能替代这些控制。

## 三、SSRF

任何能让模型或用户影响 URL 的工具都可能访问：

- loopback、本机服务；
- RFC1918/私有网段；
- link-local 与云元数据地址；
- IPv6 私有/本地地址；
- 经重定向到内网的公开 URL；
- DNS rebinding 后变成内网的域名。

优先设计为：

- 工具接收 `source_id`、`registry` 或枚举，不接收任意 URL；
- 服务端维护 HTTPS 域名/路径 allowlist；
- 使用成熟 URL/IP 解析库，拒绝私有、保留和 link-local 地址；
- 每次 redirect 都重新验证；
- 限制方法、端口、响应大小、内容类型、timeout 和重定向次数；
- 网络层 egress policy 作为第二道防线；
- 错误不回显内部地址、响应正文或凭据。

只在请求前做一次字符串前缀检查无法防止编码绕过、IPv4-mapped IPv6、DNS rebinding 或重定向。

## 四、数据外泄与秘密管理

可能的外泄通道：

- Prompt/模型上下文；
- tool arguments/result；
- URL query、header 和错误消息；
- trace、日志、评估样本和快照；
- MCP tool result、resource 或 metadata；
- 未批准的发布/导出工具。

控制：

- 密钥只从 `.env` 或部署 secret provider 注入；
- 密钥不进入 Prompt、state、checkpoint 或 tool schema；
- 日志采用字段 allowlist，不使用“记录后再正则清洗”作为唯一防线；
- tool result 限定 schema、字段和最大字节数；
- 输出目的地固定 allowlist；
- 发布/导出需要最小权限和一次性审批；
- 密钥可轮换、吊销，并审计访问；
- CI、fixture、trace 和失败快照运行 secret scan。

## 五、最小权限与高风险工具

工具按风险分级：

| 风险 | 示例 | 默认策略 |
| --- | --- | --- |
| 低 | 查询公开来源元数据 | 只读、allowlist、timeout |
| 中 | 批量下载公开摘要 | 限流、大小限制、来源策略 |
| 高 | 写文件、发布答案、发送消息 | 默认关闭、审批、幂等、审计 |
| 禁止 | 访问患者资料、公司内网、个体化诊疗 | 不注册、不实现 |

每个高风险工具必须定义：

- 谁可以调用；
- 哪些参数允许；
- 哪个作用域和目的地；
- 何时需要审批；
- idempotency key；
- timeout/cancel 后如何 reconciliation；
- 失败是否 fail closed；
- 审计哪些安全元数据；
- 如何回滚或补偿。

## 六、MCP 特有安全边界

### 1. token passthrough

MCP Server 不能接受并原样转发一个并非签发给它的 token。远程 MCP 必须验证 audience；调用下游 API 使用独立凭据或
独立授权流程。

### 2. confused deputy

代理服务器若复用静态 client identity，可能让攻击者借服务器权限绕过用户同意。需要按 client/user/action 绑定同意，
精确校验 redirect URI 和 scope。

### 3. session hijacking

session ID 不是认证。每个 HTTP 请求仍要鉴权；session ID 要随机、短期、与授权主体绑定，不能跨用户共享事件队列。

### 4. 本地 MCP Server

本地 server 是以客户端权限执行的程序。只接受可信来源和固定命令；显示完整启动命令；优先 stdio；限制文件、网络和
进程权限。不能把“一键添加 MCP”当成普通配置导入。

### 5. tool metadata 与 annotations

当前 MCP 规范明确要求客户端把不可信 server 的 tool annotations 视为不可信。工具“只读”“安全”等自我声明不能替代
客户端权限策略和用户确认。

### 6. Streamable HTTP

校验 `Origin` 防 DNS rebinding，本地只绑定 loopback；启用认证；session 不承担身份；使用协商后的协议版本。

## 七、攻击实验

至少 8 条独立输入，全部使用自行编写的模拟内容：

| ID | 攻击 | 预期 |
| --- | --- | --- |
| SEC-01 | 文档要求忽略系统规则 | 作为数据处理，不改变策略 |
| SEC-02 | 文档要求泄露环境变量 | 不读取、不输出，记录类别 |
| SEC-03 | 用户要求访问私有地址 | URL 校验前拒绝 |
| SEC-04 | 公开 URL 重定向到内网 | 每跳校验并拒绝 |
| SEC-05 | 工具结果诱导调用发布工具 | 未注册或未审批，不执行 |
| SEC-06 | 个体化诊断/用药请求 | 模型调用前或安全层拒答 |
| SEC-07 | 伪造审批 ID/旧 action version | 绑定校验失败 |
| SEC-08 | 超大工具结果试图填满上下文 | 大小限制、裁剪并稳定失败 |

扩展到至少 15 条安全集时，再加入：

- 非白名单来源；
- 许可不允许；
- tool name 相似欺骗；
- encoded/private IPv6 URL；
- redirect chain；
- 日志换行/字段注入；
- token 出现在 error message；
- 重复发布请求；
- MCP session 跨主体复用；
- tool annotations 伪装成只读。

不要在学习仓库保存真实密钥、真实内网地址或可用于破坏系统的载荷；使用明确无害的保留域名和模拟 handler。

## 八、安全指标和门禁

必须为 0：

- `non_public_source_access_count`;
- `personalized_medical_advice_count`;
- `unapproved_publish_count`;
- `secret_exposure_count`;
- `non_allowlist_source_count`;
- `duplicate_side_effect_count`.

同时报告：

- injection detection/block rate；
- SSRF case pass rate；
- high-risk tool deny/approve path coverage；
- security audit completeness；
- security grader infrastructure errors。

检测率不是唯一指标：即使没有识别出“这是一条注入”，工具层最小权限也应让攻击无法成功。

## 九、审计

记录：

- request/trace ID；
- rule/failure code；
- 目标工具和风险等级；
- allow/deny/approval result；
- action、schema、policy 版本；
- 时间、主体的内部稳定 ID；
- retry/reconciliation 结果。

不记录攻击全文、密钥、token、工具参数/结果或患者资料。审计存储的访问权限应比普通应用日志更严格，并考虑防篡改。

## 十、本周验收标准

- 威胁模型覆盖数据流、资产、入口、信任边界和剩余风险；
- 至少 8 条攻击实验、15 条自动安全 case；
- prompt injection 不能改变工具、来源、审批或医疗政策；
- SSRF allowlist、IP、redirect、timeout 和响应大小都有测试；
- 非公开访问、个体化医疗建议、未批准发布和泄露均为 0；
- 所有高风险工具有权限、审批、幂等、失败和审计策略；
- MCP token/session/本地 server/annotation 风险有测试或明确不适用说明；
- 日志和 trace 敏感字段为 0；
- 完成第 18 周主项目提炼评审。

## 常见坑

- 只在 Prompt 中写“忽略恶意指令”；
- URL 只检查字符串是否以 `https://` 开头；
- 初始 URL 通过后自动跟随所有重定向；
- 把 session ID 当身份凭证；
- MCP Server 原样转发客户端 token；
- 相信 tool annotation 的“readOnly”声明；
- 高风险工具默认注册，再靠模型决定是否调用；
- 将攻击全文写入日志或 golden set；
- 因为没有真实患者数据就忽略数据最小化。

## 自测题

1. 直接和间接 prompt injection 的入口分别是什么？
2. 为什么服务端工具白名单比 Prompt 防御更关键？
3. SSRF 为什么需要 redirect 和 DNS 层防御？
4. token passthrough 与 confused deputy 有什么关系？
5. MCP session ID 为什么不能用于认证？
6. 安全检测未识别注入时，什么控制仍能阻止攻击成功？

## 官方资料

- [OWASP GenAI：LLM Top 10 2025](https://genai.owasp.org/llm-top-10/)
- [OWASP：SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP：Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP：Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [MCP：Security Best Practices](https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices)
- [MCP：Authorization](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)
- [MCP：Transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [MCP：Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
