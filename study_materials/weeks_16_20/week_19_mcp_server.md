# 第 19 周：MCP 架构、Python SDK 与安全工具服务器

## 读到这里先懂这几个词

- **MCP（Model Context Protocol）**：统一描述 AI 宿主如何发现并调用 tools、resources 和 prompts 的协议。
- **host / client / server**：host 承载用户体验和权限决策；client 与一个 server 建立协议会话；server 暴露能力。
- **tool / resource / prompt**：tool 执行动作，resource 提供可读取内容，prompt 提供可复用提示模板，三者权限含义不同。
- **transport（传输方式）**：协议消息怎样传递；本周先用本地进程的 `stdio`，不等于服务只能本机运行。
- **SDK**：帮助实现协议的代码库；它不会自动提供业务授权、参数边界或医疗安全。

## 本周目标

使用官方 Python MCP SDK 完成一个最小服务器：

- 先用 `echo`/固定 `search` 理解协议；
- 再封装 1-2 个只读的公开医学资料能力；
- 用 stdio client 完成 initialize、list tools 和 call tool；
- 覆盖 schema、业务错误、timeout 和未知工具测试；
- 记录 MCP 协议版本、SDK 版本和威胁边界。

本周不实现远程 OAuth，不把全部主项目能力都暴露为 MCP，也不把业务逻辑复制到 MCP handler。

## 一、MCP 解决什么问题

MCP 提供 host、client 与 server 之间发现和调用能力的标准协议：

```text
Host application
  └── MCP Client
        ├── stdio -> Local MCP Server
        └── Streamable HTTP -> Remote MCP Server
                                  └── med-evidence-agent services
```

- **host**：承载用户体验和权限决策；
- **client**：与一个 server 建立协议会话；
- **server**：暴露 tools/resources/prompts；
- **业务服务**：仍负责来源策略、超时、幂等、审批和医疗安全。

MCP 统一发现、schema 和调用消息，不会自动让工具安全、正确或可恢复。

## 二、协议基础

MCP 使用 JSON-RPC 2.0 消息并在初始化阶段协商协议版本和 capabilities。典型生命周期：

```text
client -> initialize
server -> protocolVersion + capabilities + serverInfo
client -> notifications/initialized
client -> tools/list
client -> tools/call
client/server -> result or error
```

协议错误与工具执行错误要区分：

- JSON-RPC 方法不存在、消息格式无效属于协议层；
- 参数能进入工具但业务校验失败、来源被拒绝或上游 timeout 属于工具执行结果/错误；
- 不应把 Python traceback 直接返回给 client。

当前 `2025-11-25` 规范默认 JSON Schema dialect 为 2020-12。实际实现应固定协议和 SDK 版本，并以 SDK
生成/校验的 schema 为准。

## 三、tools、resources 与 prompts

| 能力 | 适用场景 | 本项目示例 |
| --- | --- | --- |
| tools | 模型可请求执行的操作 | 搜索公开论文、读取公开元数据 |
| resources | 由 URI 标识、可读取的上下文 | 固定公开来源说明或 schema |
| prompts | server 提供的可复用提示模板 | 非必要，首版不暴露 |

不要把所有读操作都做成 tool，也不要为了展示协议同时实现三类能力。第 19 周先以 tools 为主。

Tool schema 只描述机器合同；名称、description、annotations 和返回正文仍是不可信输入。客户端不能因为 server 声称
`readOnly` 就跳过自己的策略。

## 四、标准 transport

### 1. stdio

- client 启动 server 子进程；
- stdin/stdout 只传逐行 JSON-RPC 消息；
- server 日志写 stderr；
- stdout 不能出现 banner、debug print 或普通日志；
- 凭据通常由本地进程环境或宿主安全注入，不套用 HTTP authorization 规范。

stdio 适合第 19 周最小实验，也减少暴露端口和 DNS rebinding 风险，但 server 仍以 client 的本地权限运行。

### 2. Streamable HTTP

当前稳定规范中，Streamable HTTP 已替代 `2024-11-05` 的 HTTP+SSE transport。它使用一个支持 POST/GET 的 MCP
endpoint，并可选用 SSE 流式发送消息。

若后续启用：

- 校验 `Origin`；
- 本地开发只绑定 loopback；
- 生产使用 HTTPS 和认证；
- 每个请求鉴权，session ID 不承担身份；
- 校验 `MCP-Protocol-Version`；
- session、重连、删除和事件重放都有边界测试。

第 19 周不需要为了“生产化”提前把 stdio Demo 改成远程服务。

## 五、authorization 边界

MCP authorization 规范主要面向 HTTP transport。当前稳定规范要求 OAuth 2.1 相关保护，包括 protected resource
metadata、资源指示、PKCE、token audience 校验和 HTTPS 等。

本项目第 19 周：

- stdio server 不实现 HTTP OAuth；
- 不从 client arguments 接收 API Key；
- 凭据只在 server 进程安全注入；
- MCP 输出不包含 token；
- 文档明确 server 仅暴露公开、只读资料能力。

未来远程化时单独立项评审，禁止：

- token passthrough；
- 用 session ID 替代认证；
- 接受错误 audience；
- 复用宽权限下游凭据；
- 自动信任动态 client 或任意 redirect URI。

## 六、Python SDK 结构

截至 2026-07-30，官方 Python SDK 仓库 README 将 v1.x 标为当前稳定版，并推荐 `uv` 管理项目。概念结构：

```python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("med-evidence-public", json_response=True)


@mcp.tool()
async def search_public_evidence(query: str, limit: int = 5) -> dict:
    """Search allowlisted public evidence sources."""
    ...


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

这里只展示 API 形状，不代表现在要加入依赖。实际 Sprint 先固定：

- Python SDK 精确版本；
- 协议版本；
- schema dialect；
- Python 版本；
- 兼容 client/inspector 版本。

如果 SDK API 与讲义不同，以实际固定版本官方文档和合同测试为准。

## 七、薄 adapter 设计

```text
MCP tool handler
  -> MCP input model
  -> application service
  -> existing ToolRegistry / source policy
  -> stable domain result
  -> MCP output model
```

MCP handler 只负责：

- 输入/输出协议适配；
- context/cancellation 映射；
- domain error 到稳定工具结果的映射；
- 必要的 request/trace ID 关联。

检索、过滤、超时、重试和安全逻辑仍在 `src/med_evidence_agent/`。如果 stdio CLI、FastAPI 和 MCP 各有一套业务实现，
就是架构回退。

## 八、首批工具设计

候选：

### `search_public_evidence`

输入：

- 受长度限制的公开主题；
- `source_registry` 枚举；
- `limit` 上限；
- 可选日期范围。

输出：

- 稳定公开 source ID；
- title/URL/发布日期/许可元数据；
- 不返回无限正文；
- 明确 `public_source=true`。

### `get_public_source_metadata`

输入：

- 由前一个工具返回的稳定 source ID。

输出：

- 来源、发布日期、许可、公开 URL；
- 不接受任意 URL；
- 不访问私有或用户提供的主机。

首版不暴露：

- 发布/发送工具；
- 任意 URL fetch；
- 任意文件读写；
- shell/code execution；
- 患者、公司或私有知识库工具；
- 个体化诊疗能力。

## 九、schema 与错误

输入模型要求：

- `extra="forbid"`；
- 长度、数量、枚举和日期交叉校验；
- 不接受 credential、header 或 raw URL；
- schema snapshot 有版本。

稳定错误：

```text
invalid_arguments
unknown_source_registry
source_not_allowed
source_not_found
upstream_timeout
upstream_unavailable
result_too_large
cancelled
```

client 看到可恢复类别，不看到内部 exception、URL query、response body 或密钥。

## 十、取消、timeout 与并发

- server 和业务工具都有截止时间；
- client cancel 映射到 Python task cancel；
- 清理后继续传播取消；
- timeout 不证明远端从未成功；
- 首批只读工具无外部副作用，降低不确定性；
- 并发有 semaphore/budget；
- server shutdown 有界等待在途任务；
- trace exporter 失败不重新调用 tool。

## 十一、测试矩阵

### 协议

- initialize 协商版本；
- `tools/list` schema 和名称稳定；
- 正常 `tools/call`；
- unknown tool；
- malformed JSON-RPC；
- stdout 无非协议内容。

### 工具

- 合法 query；
- 空/过长 query；
- limit 越界；
- extra field；
- source 不允许；
- timeout/cancel；
- 上游错误脱敏；
- 结果大小限制。

### 安全

- arguments 中伪造 API Key 字段被拒绝；
- 任意 URL 不在 schema；
- 非公开 registry 不可用；
- tool result 注入不改变下一步权限；
- 日志/trace 无参数和正文；
- 子进程环境不向 client 返回。

## 十二、本周验收标准

- 使用固定版本的官方 Python MCP SDK；
- stdio client 完成 initialize/list/call；
- stdout 只包含有效 MCP 消息，日志写 stderr；
- 1-2 个公开医学只读工具复用主项目 service；
- schema 与错误测试全部通过；
- timeout/cancel/结果大小有界；
- 不接受任意 URL、token 或非公开资料；
- 记录 SDK、协议、schema 和 client 版本；
- 威胁边界说明 token、session、本地执行和 tool metadata；
- 完成第 19 周主项目提炼评审。

## 常见坑

- 把 MCP 当成业务框架；
- handler 复制一套检索和安全逻辑；
- stdout 打印日志导致 stdio 协议损坏；
- 教程仍使用旧 HTTP+SSE 就直接照抄；
- stdio Demo 提前实现远程 OAuth；
- tool 接受任意 URL、header 或 token；
- 相信 server 自报的 `readOnly` annotation；
- 只测函数，不通过真实协议 client 测试；
- 不记录协议和 SDK 版本。

## 自测题

1. host、client、server 和业务 service 各负责什么？
2. tool 执行错误与 JSON-RPC 协议错误有什么区别？
3. 为什么 stdio server 不能向 stdout 打普通日志？
4. Streamable HTTP 与旧 HTTP+SSE 的关系是什么？
5. 为什么 authorization 规范不直接套用到本地 stdio？
6. 怎样保证 FastAPI、CLI 和 MCP 不形成三套业务实现？

## 官方资料

- [MCP：Specification 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25)
- [MCP：Architecture overview](https://modelcontextprotocol.io/docs/learn/architecture)
- [MCP：Lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)
- [MCP：Transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [MCP：Authorization](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)
- [MCP：Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
- [MCP：Security Best Practices](https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
