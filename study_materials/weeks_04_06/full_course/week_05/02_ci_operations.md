# 第 5 周原理课：CI、配置、日志与 README

## 1. CI 的本质

CI 不是“云端跑 pytest”，而是对每次变更执行同一组可重复质量门槛：

```text
代码提交
  -> 干净环境 checkout
  -> 锁定依赖安装
  -> 静态检查
  -> 格式检查
  -> 自动测试
  -> 可选构建与 smoke
  -> 给出可追踪结果
```

CI 的重要特性是从干净环境开始。它会暴露本机缓存、未提交文件和隐式环境变量带来的假成功。

## 2. 本地与 CI 只有一套命令

当前仓库已有：

```make
check:
	uv run ruff check .
	uv run pytest
```

第 5 周要评审是否加入：

```text
uv run ruff format --check .
```

原则：

- 本地开发者能运行与 CI 相同的入口；
- CI YAML 负责编排，不复制业务规则；
- 单项命令仍可单独执行，方便定位失败。

## 3. 工作流触发

学习期常见：

```yaml
on:
  push:
  pull_request:
```

如果每次 push 都执行真实模型调用，会产生费用、限流和不稳定。所以：

- 离线 lint/test 是默认阻断检查；
- Docker build 可以默认执行；
- 真实 API 验收使用手工触发、预算限制和明确审批；
- 发布 image/tag 是独立权限更高的 job。

## 4. 权限最小化

测试 job 一般只读源码：

```yaml
permissions:
  contents: read
```

不要为了将来可能发布，直接给整个 workflow `contents: write`、packages write 或云凭证。权限按 job 和动作最小化。

## 5. 固定 Action

Action 也是供应链依赖。

两种固定方式：

- 版本 tag：可读性好，但 tag 理论上可移动；
- commit SHA：更严格，可确定到一个提交。

官方 uv 文档给出了 `setup-uv` 固定 SHA 的示例。教材示例可以用清晰版本说明概念，正式实现应在当天查官方文档并
固定已审核版本或 SHA，同时由依赖更新工具定期升级。

## 6. CI cache

缓存键通常与 lockfile 相关：

```text
OS + Python version + uv.lock hash
```

缓存命中只减少下载时间。正确性仍来自：

- 干净 checkout；
- 固定工具版本；
- `uv sync --locked`；
- 测试本身。

判断 cache 设计是否健康：关闭或清空 cache 后，任务只是更慢，不应行为不同。

## 7. Job 和 Step

### 单 job

适合当前小项目：

```text
quality job
  -> install
  -> lint
  -> format
  -> test
```

简单、启动开销小。

### 多 job

例如 quality 与 docker-build 并行：

```text
quality ─────┐
             ├─> release
docker-build ┘
```

只有需要独立环境、并行或权限隔离时拆分。不要为了 YAML 看起来专业而制造十几个 job。

## 8. 测试产物

pytest 失败输出通常足够。需要长期分析时可上传：

- JUnit XML；
- coverage XML/HTML；
- 脱敏后的失败 case ID；
- image digest；
- 构建日志。

绝不上传：

- `.env`；
- `runs.jsonl` 原始账本；
- Prompt/arguments/tool result；
- 真实患者或公司内部资料。

## 9. 配置管理

配置分三类：

| 类型 | 示例 | 存放 |
| --- | --- | --- |
| 安全非敏感默认值 | timeout、model name | 代码默认或配置文件 |
| 环境差异 | base URL、预算、日志路径 | 环境变量 |
| 秘密 | API Key | 本地 `.env` 或 secret manager |

`.env.example` 只放变量名和安全示例：

```dotenv
DEEPSEEK_API_KEY=
DEEPSEEK_DAILY_TOKEN_BUDGET=50000
```

不要放真实值，也不要放看起来像真实凭证的测试字符串。

## 10. 日志设计

日志的目的不是保存所有上下文，而是回答：

- 哪次请求失败？
- 失败在哪一步？
- 稳定错误类型是什么？
- 延迟和 Token 用量多少？
- 使用哪个代码/模型/配置版本？

推荐结构化字段：

```json
{
  "request_id": "req-...",
  "event": "tool_finished",
  "tool_name": "search_pubmed",
  "status": "tool_timeout",
  "latency_ms": 1200,
  "model": "configured-model",
  "app_version": "0.1.0"
}
```

不记录 arguments、Prompt、工具结果正文和上游错误消息。

### stdout 而不是容器内日志文件

容器环境通常收集 stdout/stderr。应用不应该必须登录 container 才能找到日志，也不应依赖 container 可写层持久化。
学习期 `runs.jsonl` 是明确的临时设计，README 要写清限制。

## 11. README 是可执行合同

一个好 README 让陌生人回答：

1. 这个项目做什么、不做什么？
2. 需要哪些前置条件？
3. 怎样从 clone 到第一次成功运行？
4. 怎样运行测试？
5. 怎样使用 Docker？
6. 哪些功能是真实，哪些是模拟？
7. 当前指标和限制是什么？

命令必须可复制，且与仓库真实结构一致。README 写了“真实 PubMed 检索”，代码却返回 `PMID-DEMO-*`，属于能力
夸大，不是文案小问题。

## 12. 版本与 tag

形成 `v0.1` 前：

- 第 1-5 周门槛全部关闭；
- 主项目提炼评审完成；
- 工作区状态明确；
- CI 绿色；
- README 演示可复现；
- 架构文档与代码一致；
- tag 指向一个可追踪提交。

tag 是里程碑证据，不是“差不多了”的标记。

## 13. 停下来想一想

1. 为什么 CI 调用本地脚本/Make target 比在 YAML 复制命令更好？
2. 为什么真实模型测试应该与离线阻断测试分开？
3. workflow cache 与 lockfile 的职责差异是什么？
4. Docker 健康检查失败日志应该包含什么，不包含什么？
5. README 如何诚实展示模拟工具，同时仍体现工程能力？

## 本课掌握标准

能设计一个最小权限、锁定依赖、默认离线、可从本地复现的 CI；能给出配置分类、结构化日志允许字段和 README
交付清单。

