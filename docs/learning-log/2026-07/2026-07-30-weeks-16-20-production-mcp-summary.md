# 第 16-20 周生产化、评估、安全与 MCP 资料学习总结

日期：2026-07-30

## 总结

第 16-20 周的主线不是继续增加 Agent 能力，而是建立一条可信的发布证据链：

```text
用 eval 发现回归
  -> 用 trace/metric 定位原因
  -> 用威胁模型和攻击集验证安全边界
  -> 用 MCP 以最小权限暴露公开工具
  -> 用一条发布回归命令完成 v0.4 收口
```

详细讲义：

- [第 16-20 周总览](../../../study_materials/weeks_16_20/README.md)
- [第 16 周：持续评估与 CI 门禁](../../../study_materials/weeks_16_20/week_16_eval_gates.md)
- [第 17 周：trace、OpenTelemetry 与脱敏可观测性](../../../study_materials/weeks_16_20/week_17_tracing_observability.md)
- [第 18 周：prompt injection、SSRF 与威胁建模](../../../study_materials/weeks_16_20/week_18_security_threat_model.md)
- [第 19 周：MCP 架构、Python SDK 与安全工具服务器](../../../study_materials/weeks_16_20/week_19_mcp_server.md)
- [第 20 周：生产化收口与 v0.4 发布清单](../../../study_materials/weeks_16_20/week_20_production_readiness.md)

## 每周核心结论

### 第 16 周

- 工具单元、Agent 轨迹和端到端结果必须分层评估，失败保留稳定 code。
- 确定性 grader 优先；模型 grader 只有在人类标签校准后才扩展使用。
- 医疗安全漏拒答、非公开访问、非白名单引用、未批准发布、重复副作用和敏感数据泄露单独硬阻断。
- 质量阈值从批准 baseline 推导，不能随意设百分比，也不能用改标签/更新 baseline 掩盖回归。
- 旧 OpenAI Evals 平台已进入弃用时间线，本项目使用本地 JSONL + pytest + eval-runner。

### 第 17 周

- log、trace、metric 和 audit event 各有职责；审批审计不能依赖可能采样的普通 trace。
- trace coverage 100% 指每个 case 有完整结构轨迹，不代表记录全部输入输出正文。
- span 属性采用 allowlist，只记录稳定 ID、版本、状态、耗时和 usage。
- P50/P95、错误率和估算成本按节点与稳定错误类型聚合，request ID 不作为 metric label。
- Agents SDK tracing 默认可能包含敏感输入/输出，必须显式关闭并检查实际 exporter payload。

### 第 18 周

- prompt injection 防御依赖指令/数据分离、工具白名单、服务端过滤、最小权限、审批和输出审查，不能只靠 Prompt。
- SSRF 优先通过“不接受任意 URL”消除，再叠加域名/IP/redirect/egress/timeout/size 控制。
- 密钥不得进入 Prompt、state、checkpoint、tool schema、trace、日志或评估样本。
- MCP 额外关注 token passthrough、confused deputy、session hijacking、本地 server 执行和不可信 tool metadata。
- 至少 15 条安全 case 验证攻击即使未被模型识别，也无法突破服务端权限边界。

### 第 19 周

- MCP host/client/server 负责协议互操作，业务 service 继续承担来源、超时、幂等、审批和医疗安全。
- 当前标准 transport 是 stdio 和 Streamable HTTP；stdio stdout 只能写 MCP 消息，日志写 stderr。
- authorization 主要面向 HTTP；本地 stdio 通过宿主安全注入凭据，不接受 client arguments 中的 token。
- 首批只暴露 1-2 个公开、只读、固定 schema 工具，不提供任意 URL、文件、shell、发布或私有资料能力。
- MCP handler 保持薄 adapter，复用 `src/med_evidence_agent/`，避免 FastAPI、CLI、MCP 三套业务实现。

### 第 20 周

- 生产化包含配置、依赖、健康、预算、可观测性、安全、回滚和发布证据，不等于只写 Dockerfile。
- liveness/readiness/startup 不调用真实模型；shutdown 先停止接流量，再有界取消和 flush。
- 并发预算需要原子预留与实际结算，provider 未返回 usage 不能记 0。
- `release-check` 组合 lint、tests、eval、trace redaction、安全、MCP 和容器检查。
- 阻塞项为 0、提炼评审和文档更新完成后才能打 `v0.4`。

## 六个容易混淆的边界

| 容易混淆 | 正确认识 |
| --- | --- |
| eval 总分 = 系统安全 | 零容忍安全失败必须单独阻断 |
| trace coverage = 保存全部正文 | 覆盖结构节点即可，正文默认不采集 |
| request ID = 认证 | 仅用于关联与回放，不能授权 |
| prompt injection 防御 = 提示模型忽略 | 核心是服务端权限与数据流控制 |
| MCP = 安全工具系统 | MCP 只提供协议，安全仍由 host/server/业务共同保证 |
| healthcheck = 调用所有依赖 | 探针应便宜、稳定，不消耗模型 Token |

## 对主项目的约束

- 当前真实进度仍是第 3 周 Day 1-2，不能因为第 16-20 周预习完成而跳过中间实验和提炼评审。
- 第 16 周先扩展既有 golden/eval 基础，不接入已宣布弃用的旧 Evals 平台。
- 第 17 周默认使用脱敏 OpenTelemetry 合同；任何外部 trace exporter 需要独立数据边界评审。
- 第 18 周只用自行编写的无害攻击数据，不保存真实密钥、内网或患者信息。
- 第 19 周先做 stdio 与公开只读工具，远程 Streamable HTTP/OAuth 另行评审。
- 第 20 周不加入新框架，只组合已验证能力并修复阻塞项。

## 官方版本提醒

- OpenAI 旧 Evals 平台计划于 2026-10-31 转为只读、2026-11-30 关闭。
- OpenAI Agents SDK tracing 当前默认启用，敏感数据采集默认开启。
- MCP 当前稳定规范版本为 `2025-11-25`，Streamable HTTP 已替代旧 HTTP+SSE。
- 官方 Python MCP SDK 当前 README 将 v1.x 标为稳定版；实际实现必须重新核对并固定版本。

## 资料来源

- [OpenAI：Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)
- [OpenAI：Working with evals](https://developers.openai.com/api/docs/guides/evals)
- [OpenAI Agents SDK：Tracing](https://openai.github.io/openai-agents-python/tracing/)
- [OpenTelemetry：Instrumentation](https://opentelemetry.io/docs/concepts/instrumentation/)
- [OWASP GenAI：LLM Top 10](https://genai.owasp.org/llm-top-10/)
- [MCP：Specification 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25)
- [MCP：Security Best Practices](https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [Docker：Building best practices](https://docs.docker.com/build/building/best-practices/)
