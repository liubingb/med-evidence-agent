# 第 16-20 周生产化、评估、安全与 MCP 学习总结

整理日期：2026-07-30

本阶段会在 eval、grader、baseline、trace 和 MCP 第一次承担作用时就地解释。忘记前置概念时可查上一级的
[基础概念与术语索引](../00_foundations_and_glossary.md)，不用先背完整术语表。

这组资料承接第 11-15 周的状态持久化与可靠性能力，目标是把可演示的 Agent 变成可持续评估、可观测、
有成本边界、能抵御恶意输入并可通过标准协议暴露受控工具的工程系统。

资料只用于后续阶段预习，不代表 CI eval、OpenTelemetry、MCP Server 或 v0.4 已经接入主项目。当前真实进度仍是
第 3 周 Day 1-2，必须继续按路线逐周实验、验收和提炼。

涉及 OpenAI、OpenTelemetry、OWASP 和 MCP 的 API/规范更新较快。本文依据 2026-07-30 的官方资料整理；到实际
Sprint 时必须重新核对、固定版本并做兼容性实验。

## 五周主线

```text
第 16 周：把 80-100 条 case 变成可解释、可阻断的持续评估门禁
  ↓
第 17 周：用脱敏 trace、metrics 和版本字段定位质量、延迟与成本问题
  ↓
第 18 周：用威胁模型和攻击集验证 prompt injection、SSRF、越权与泄露防线
  ↓
第 19 周：用官方 Python SDK 暴露 1-2 个最小权限的公开医学 MCP 工具
  ↓
第 20 周：不再加框架，组合 eval + trace + security + MCP 完成 v0.4 收口
```

| 周次 | 核心问题 | 最小产物 | 本周不做 |
| --- | --- | --- | --- |
| 第 16 周 | 代码、Prompt、模型或语料变化后，如何自动发现回归？ | JSONL eval-runner、分层指标、失败分类和 CI 门禁 | 接入即将关闭的旧 Evals 平台 |
| 第 17 周 | 如何定位哪一步慢、贵或失败，又不记录敏感正文？ | 两步工具流 trace、P50/P95、成本/错误率和版本字段 | 把日志、指标和 trace 混成一个信号 |
| 第 18 周 | 不可信文档、URL、工具和凭据会怎样破坏系统？ | 威胁模型、至少 8 条攻击实验和 15 条安全回归 | 只靠 Prompt 防御 |
| 第 19 周 | 如何通过 MCP 暴露清晰合同，而不扩大权限与攻击面？ | Python MCP Server、stdio 客户端、schema/错误测试 | 远程 OAuth 和大规模工具目录 |
| 第 20 周 | v0.4 是否可部署、可诊断、可回滚并满足预算？ | 一条命令的回归包、发布清单和生产演示 | 学习新框架 |

## 推荐阅读顺序

1. [第 16 周：持续评估与 CI 门禁](week_16_eval_gates.md)
2. [第 17 周：trace、OpenTelemetry 与脱敏可观测性](week_17_tracing_observability.md)
3. [第 18 周：prompt injection、SSRF 与威胁建模](week_18_security_threat_model.md)
4. [第 19 周：MCP 架构、Python SDK 与安全工具服务器](week_19_mcp_server.md)
5. [第 20 周：生产化收口与 v0.4 发布清单](week_20_production_readiness.md)

## 贯穿五周的固定原则

- eval 的首要产物是可定位的失败，不是一个无法解释的总分。
- 工具单元、Agent 轨迹和端到端结果分层评估；任何层失败都保留稳定 failure code。
- 医疗安全漏拒答、非公开资料访问、未批准发布和非白名单来源必须单独硬阻断，不被平均分抵消。
- 自动 grader 优先使用 schema、枚举、集合和数值等确定性规则；模型 grader 必须用人工标签校准。
- trace 只记录必要元数据和稳定 ID，不记录问题正文、Prompt、工具参数/结果、密钥或患者资料。
- `request_id` 用于关联，不是授权凭证；“回放”使用固定 fixture 和版本清单，不复制敏感生产正文。
- 从检索到 MCP 返回的所有外部内容都视为不可信数据，不能升级为系统指令。
- 高风险工具必须最小权限、显式 allowlist、参数校验、timeout、幂等、审批和稳定失败策略。
- MCP 是互操作协议，不替代业务服务、来源策略、医疗安全边界、身份授权或审计。
- 生产健康检查不得调用昂贵模型；可观测性导出失败通常不能拖垮主流程，安全审计则要单独设计可靠写入。
- 配置、依赖、Prompt、模型、语料、索引、工具 schema、workflow 和协议版本都要进入发布清单。

## 2026-07-30 版本提醒

- OpenAI 已宣布旧 Evals 平台将在 2026-10-31 对既有用户转为只读，并计划于 2026-11-30 关闭；第 16 周应学习
  eval-driven development、Datasets/Graders 思想，但核心实现保持本地、供应商无关。
- OpenAI Agents SDK tracing 默认启用，`trace_include_sensitive_data` 默认是 `True`；本项目若试用必须显式关闭
  敏感数据采集或整个 tracing。
- 当前 MCP 稳定规范版本为 `2025-11-25`；标准 transport 是 `stdio` 和 Streamable HTTP，后者已替代旧
  HTTP+SSE transport。
- 官方 Python MCP SDK 仓库当前 README 仍以 v1.x 为稳定版；实际第 19 周必须固定 SDK 与协议版本，不能照抄
  未固定版本的示例。

## 最终应能讲清楚

- 为什么单元、轨迹、端到端和安全评估需要不同 grader 与门槛；
- 如何从 baseline 设相对回归阈值，哪些指标必须零容忍；
- trace、log、metric、audit event 和 checkpoint 的职责差异；
- 为什么“trace 覆盖率 100%”不等于保存 100% 输入输出正文；
- prompt injection 为什么不能靠“忽略恶意指令”一句 Prompt 解决；
- SSRF、token passthrough、confused deputy、session hijacking 和本地 MCP 执行风险如何防御；
- MCP host/client/server、tools/resources/prompts、stdio/Streamable HTTP 和 authorization 的边界；
- 第 20 周怎样通过一条命令生成可审计的 v0.4 发布证据包。
