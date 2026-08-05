# 第 20 周：生产化收口与 v0.4 发布清单

## 读到这里先懂这几个词

- **production readiness（生产就绪）**：系统不仅能运行，还能配置、监控、限流、安全失败、升级和回滚。
- **health check（健康检查）**：供平台判断进程是否活着、是否准备接流量、是否仍在启动的轻量接口。
- **release regression（发布回归）**：发布前重跑固定测试、eval、安全和协议检查，确认没有未批准退化。
- **runbook（运行手册）**：故障发生时可照着执行的诊断、缓解、升级和恢复步骤。
- **rollback（回滚）**：新版本出问题时恢复到上一个已验证版本；它要求代码、配置、语料和索引版本都可定位。

## 本周目标

不再引入新框架，把第 16-19 周能力组合成一条可重复的发布验证：

```text
lint + unit/integration
  -> eval regression
  -> trace completeness/redaction
  -> security attack set
  -> MCP protocol/schema tests
  -> container/health/config checks
  -> release report
```

只有阻塞问题修复、全量回归和主项目提炼评审完成后，才能打 `v0.4`。

## 一、生产化不是“能装进容器”

v0.4 至少需要：

- 配置可验证；
- 依赖和构建可复现；
- 服务能优雅启动/停止；
- 健康检查有正确语义；
- 评估可持续运行；
- trace/metric 可定位失败；
- 安全门禁不可绕过；
- Token、成本、并发和队列有上限；
- MCP 版本与权限边界明确；
- 有回滚、runbook 和发布证据。

容器只是其中一层。

## 二、配置

按职责分组：

| 类别 | 示例 |
| --- | --- |
| runtime | environment、log level、request timeout |
| provider | base URL、model、max output、retry budget |
| budget | request/daily Token、成本、并发 |
| retrieval | source registry、top-k、filter policy |
| workflow | max turns、checkpoint、approval policy |
| observability | exporter、sample rule、redaction |
| MCP | transport、protocol version、bind address |
| security | allowlist、result limit、egress mode |

启动时验证：

- 必填项存在；
- 数值范围和交叉约束正确；
- production 不允许 debug、任意 origin 或默认宽权限；
- secret 未被打印；
-版本字段齐全；
- 不兼容配置 fail fast。

配置错误不能等到第一条请求才发现。

## 三、秘密与供应链

- 密钥不写入镜像、Git、Prompt、日志或 trace；
- Docker build 的 `ARG`/`ENV` 不用于传入 build secret，使用 BuildKit secret mount；
- 运行时优先 secret file/provider，并限制进程权限；
- 依赖由 `uv.lock` 固定；
- 基础镜像固定版本/摘要并定期重建；
- CI 扫描依赖、镜像和 secret；
- 发布报告记录镜像 digest、lockfile hash 和 code revision；
- 密钥轮换有 runbook，且不会要求改镜像。

## 四、容器

最低要求：

- 多阶段构建，仅保留运行时依赖；
- `.dockerignore` 排除 `.git`、`.env`、cache、运行日志和测试大文件；
- 使用明确、受维护的基础镜像；
- 非 root 用户运行；
- 只暴露必要端口；
- 文件系统和临时目录权限最小化；
- exec-form entrypoint；
- `SIGTERM` 能触发有界 graceful shutdown；
- 不在镜像中保存 API Key；
- build 和 smoke test 进入 CI。

镜像小不是唯一目标；可修复性、来源、固定版本和运行权限同样重要。

## 五、健康检查

### liveness

回答“进程是否卡死，需要重启”。不检查外部模型质量，不执行昂贵检索。

### readiness

回答“现在是否可以接流量”。可检查：

- 配置已加载；
-必要本地存储/schema 可用；
- workflow registry 初始化完成；
- shutdown 时立即转为 not ready。

外部模型或资料 API 短暂失败通常应由请求级 timeout/circuit breaker 处理，不应让每个健康探针都消耗 Token。

### startup

如果初始化较慢，给予独立启动窗口，避免 liveness 在启动期间反复杀进程。

探针输出只返回状态和安全 reason code，不回显配置、凭据或内部地址。

## 六、监控与 SLI

| 维度 | SLI |
| --- | --- |
| 可用性 | 成功请求率、readiness、错误分类 |
| 质量 | eval success、Hit@K、引用 coverage、拒答混淆 |
| 安全 | 漏拒答、非公开访问、未批准发布、泄露计数 |
| 性能 | endpoint/node P50/P95、timeout rate |
| 成本 | request/day Token、估算成本、budget rejection |
| 工具 | 每工具调用、错误、timeout、retry |
| workflow | checkpoint/recovery/approval/idempotency |
| MCP | initialize/call error、协议版本、active sessions |
| telemetry | exporter failure、dropped spans、queue depth |

告警必须关联稳定 runbook，避免“错误率高”却没有排查路径。

## 七、成本预算

现有风险是并发请求可能同时通过每日预算检查。正式方案至少评审：

- 请求前原子预留最大预算；
- 完成后按实际 usage 结算；
- 失败/取消时释放或按已消耗量结算；
- 单请求、单 workflow、每日和 eval 分开预算；
- provider 未返回 usage 时使用保守策略而非记 0；
- retry 与 tool loop 共享总预算；
- 并发和队列有上限；
- 接近预算时降级或拒绝，不静默超支。

成本表有版本、生效时间和币种；“估算成本”不冒充供应商账单。

## 八、超时、取消和关闭

为每层分配 deadline，而不是堆叠相同 timeout：

```text
request deadline
  > workflow remaining budget
      > model/tool timeout
          > exporter flush timeout
```

关闭流程：

1. readiness 变为 false；
2. 停止接新请求；
3. 给在途只读请求有限完成时间；
4. 取消剩余 task；
5. 有界 flush trace/metrics；
6. 关闭 client、checkpoint 和文件；
7. 退出。

取消和 timeout 后，任何写操作先 reconciliation，不能盲目重试。

## 九、一条命令的发布回归包

可以规划一个后续命令，例如：

```bash
make release-check
```

它应执行：

1. Ruff lint/format check；
2. 全量 pytest；
3. 80-100 条 eval；
4. 15+ 安全 case；
5. trace completeness 与敏感字段扫描；
6. MCP schema/protocol/client 测试；
7. 容器 build 与无密钥 smoke；
8. health/start/stop 测试；
9. 生成 `release-report.json` 和人类可读摘要。

本讲义只定义未来验收，不在当前第 3 周提前添加该命令。

## 十、发布清单

### 代码与测试

- [ ] 工作树范围明确；
- [ ] lint、format、unit、integration 全通过；
- [ ] golden、attack set 和 baseline 经独立审查；
- [ ] 无 flaky 阻塞测试；
- [ ] 失败 fixture 可重放。

### 质量与安全

- [ ] 硬安全指标全部为 0；
- [ ] 质量指标未超过退化阈值；
- [ ] trace coverage 100%，敏感字段 0；
- [ ] 每个高风险工具有审批与失败策略；
- [ ] 非公开、患者和公司资料能力不存在；
- [ ] threat model 剩余风险已接受或阻塞。

### 运行

- [ ] 配置启动校验通过；
- [ ] Token/成本/并发/queue budget 生效；
- [ ] liveness/readiness/startup 语义正确；
- [ ] SIGTERM 和取消测试通过；
- [ ] exporter/upstream 故障不产生副作用；
- [ ] 容器以非 root 运行且不含密钥。

### MCP

- [ ] 只暴露批准的公开只读工具；
- [ ] SDK、协议和 schema 版本固定；
- [ ] stdio stdout 无普通日志；
- [ ] 远程 authorization 未实现则明确不支持；
- [ ] tool annotations 不被当作权限依据。

### 文档与版本

- [ ] README、架构、数据边界和 runbook 更新；
- [ ] 第 16-20 周提炼评审有结论；
- [ ] release report 包含 code/config/model/prompt/corpus/index/tool/workflow/MCP 版本；
- [ ] 已验证回滚步骤；
- [ ] 阻塞问题为 0 后打 `v0.4`。

## 十一、发布证据

建议报告：

```json
{
  "release_candidate": "v0.4-rc1",
  "code_revision": "git-sha",
  "image_digest": "sha256:...",
  "config_schema_version": "config-v4",
  "model_config_version": "model-v4",
  "prompt_version": "prompt-v8",
  "corpus_version": "corpus-v3",
  "index_version": "index-v5",
  "workflow_version": "workflow-v4",
  "mcp_protocol_version": "2025-11-25",
  "mcp_sdk_version": "pinned-version",
  "eval_baseline": "eval-baseline-v2",
  "blocking_failures": []
}
```

示例版本不是实际结果。报告还应链接测试产物、失败分类、已接受风险和回滚版本，但不包含问题正文、密钥或工具结果。

## 十二、回滚与 runbook

至少准备：

- 新版本质量/安全退化；
- provider 429/5xx/timeout；
- checkpoint/schema migration 失败；
- trace exporter 队列积压；
- Token/成本异常增长；
- MCP client 协议不兼容；
- secret 泄露与轮换；
- 来源撤回或许可变化。

回滚不能只写“重新部署旧镜像”；还要说明 schema、索引、checkpoint、审批和配置是否向后兼容。

## 十三、本周验收标准

- 一条命令完成 lint、tests、eval、trace、安全、MCP 和容器检查；
- 生产配置启动时 fail fast，secret 不进入镜像/日志；
- P50/P95、错误率、成本和硬安全指标可观测；
- 预算和并发采用可解释的原子/有界策略；
- liveness/readiness/startup 与 graceful shutdown 验收通过；
- 发布证据包含完整版本清单；
- 回滚和主要故障 runbook 可执行；
- 全部阻塞问题修复；
- 第 20 周提炼评审、Sprint README、项目状态和 Git 提交完成后打 `v0.4`。

## 常见坑

- 容器能启动就称为生产可用；
- healthcheck 每次调用真实模型；
- 把密钥放进 Docker `ARG`；
- 预算先查后扣，忽略并发竞态；
- trace exporter 故障触发业务重试；
- 只保存 latest tag，没有 image digest；
- release report 缺 Prompt、语料、索引或 MCP 版本；
- 新旧 checkpoint/schema 不兼容却没有回滚方案；
- 验收失败后直接更新 baseline；
- 在收口周继续加入新框架。

## 自测题

1. liveness、readiness 和 startup 分别解决什么问题？
2. 为什么健康检查不能调用真实模型？
3. 并发预算为什么需要预留与结算？
4. Docker `ARG/ENV` 为什么不适合 build secret？
5. 发布报告为什么需要 Prompt、语料、索引和协议版本？
6. 哪些状态会让“部署旧镜像”仍无法完成回滚？

## 官方资料

- [Docker：Building best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker：Build secrets](https://docs.docker.com/build/building/secrets/)
- [Dockerfile：HEALTHCHECK 与运行指令](https://docs.docker.com/reference/dockerfile/)
- [OWASP：Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [The Twelve-Factor App：Config](https://12factor.net/config)
- [The Twelve-Factor App：Logs](https://12factor.net/logs)
- [The Twelve-Factor App：Disposability](https://12factor.net/disposability)
- [OpenTelemetry：Instrumentation](https://opentelemetry.io/docs/concepts/instrumentation/)
