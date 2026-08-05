# 第 21 周：公开项目 README 与 10 分钟复现

## 读到这里先懂这几个词

- **README**：项目首页说明，负责回答“解决什么问题、谁能用、怎么首次运行、边界在哪里”，不是宣传稿。
- **quickstart（快速开始）**：从安装到第一个可验证输出的最短路径；命令应能直接复制，且展示预期结果。
- **复现**：新环境按文档得到同一类结果，并能定位依赖、配置和代码版本。
- **smoke（冒烟检查）**：用最短真实路径确认关键入口能通；它覆盖很少，不能替代完整自动测试和 eval。
- **12-factor**：一组面向可部署应用的工程原则，本周只提取与配置、依赖、日志和进程有关的部分。

## 本周目标

阅读 3-5 个优秀开源项目 README 和 12-factor 资料，将主 README 重写为公开项目入口，并完成一次全新环境复现实验：

- 首屏说明问题、用户、价值和安全边界；
- quickstart 先离线、后可选真实调用；
- 展示架构、eval、trace、失败案例与限制；
- 从 clone 到首个成功输出不超过 10 分钟；
- 记录所有卡点并修复文档或自动化。

## 一、阅读 README 时学结构，不抄宣传语

推荐对照阅读：

| 项目 | 重点观察 |
| --- | --- |
| [FastAPI](https://github.com/fastapi/fastapi) | 首句定位、最小安装、可运行示例、结果反馈 |
| [Pydantic](https://github.com/pydantic/pydantic) | 问题定义、简洁代码示例、文档与生态导航 |
| [OpenAI Agents SDK](https://github.com/openai/openai-agents-python) | 核心抽象、quickstart、功能边界与文档分流 |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | 协议定位、版本说明、server/client 示例 |
| [LangGraph](https://github.com/langchain-ai/langgraph) | 使用场景、价值主张、示例与更多文档入口 |

每个 README 用同一张评分卡：

```text
1. 10 秒内能否说出它解决什么问题？
2. 谁应该使用，谁不应该使用？
3. 首个示例需要多少步骤？
4. 安装与运行命令是否可复制？
5. 示例输出是否明确？
6. 架构和关键抽象是否能快速定位？
7. 限制、兼容性、许可和安全入口是否可找到？
8. 深入文档是否分层，而非把全部内容塞在 README？
```

不要照抄 star 数、营销语言或不适用于个人项目的组织流程。

## 二、README 首屏

首屏在第一次滚动前回答：

1. **项目是什么**：公开医学证据整理 Agent；
2. **解决什么问题**：从允许的公开来源检索、过滤、综合并给出可追溯引用；
3. **不是什么**：不是诊断、用药、剂量或治疗建议系统；
4. **最短运行方式**：一条离线命令；
5. **当前状态**：实际里程碑、测试和版本；
6. **证据入口**：架构图、eval 报告、演示。

可使用这种信息结构：

````markdown
# med-evidence-agent

一句话定位。

> 安全边界：只整理公开证据；不处理患者资料，不提供诊断或治疗建议。

当前可验证能力：
- ...

快速体验：
```bash
uv sync --locked
uv run ...
```
````

示例里的能力和命令必须在第 21 周实际核验后填写，不能从路线图复制“未来完成项”。

## 三、README 推荐目录

1. 项目问题与目标用户；
2. 安全和数据边界；
3. 30 秒架构图；
4. Quickstart；
5. 一个成功示例、一个证据不足示例、一个安全拒答示例；
6. 核心能力；
7. Eval 与量化结果；
8. Trace/可观测性；
9. 失败案例与工程取舍；
10. 配置与真实 API；
11. 测试与发布验证；
12. 项目结构；
13. 已知限制与 roadmap；
14. 许可证与来源声明。

README 是索引，不是全部设计文档。详细架构、数据边界、ADR、学习记录和 runbook 保持独立链接。

## 四、架构图要表达决策

架构图至少展示：

```text
API / CLI / MCP adapter
  -> input & safety validation
  -> workflow / Agent Loop
  -> public-source tools
  -> source filtering & evidence extraction
  -> synthesis & safety review
  -> cited answer / evidence-insufficient / refusal

cross-cutting:
  config + budget + checkpoint + eval + trace + audit
```

图中区分：

- 已实现与规划；
- 同步调用与持久化；
- 外部系统与内部模块；
- 不可信输入与信任边界；
- 主业务路径与可观测性。

不要画一个只有框架 Logo 的“技术栈图”。

## 五、Quickstart 分层

### 1. 离线默认路径

必须：

- 不需要 API Key；
- 不访问网络；
- 使用固定模拟输入；
- 产生稳定输出；
- 能在支持平台执行；
- 运行 smoke test。

概念流程：

```bash
git clone <repository>
cd <repository>
uv python install 3.12
uv sync --locked
uv run <offline-demo>
uv run pytest <smoke-test>
```

实际 README 使用项目最终存在的命令，不能保留占位符。

### 2. 可选真实 provider

单独说明：

- 需要复制 `.env.example`；
- 哪些变量必填；
- 会访问哪个外部 API；
- 会产生 Token/成本；
- 输入只能是公开医学主题；
- 如何设置预算；
- 如何停止和删除本地运行记录。

### 3. 容器路径

只有在 Week 24 已验证后加入。说明镜像来源、端口、healthcheck、secret 注入和无密钥 smoke，不把开发模式命令当生产启动。

## 六、10 分钟空环境复现实验

“全新环境”至少满足：

- 新临时目录；
- 没有项目 `.venv`；
- 不复制作者 `.env`；
- 使用已记录的 OS/架构；
- 依赖来自 `uv.lock`；
- 不依赖未声明的系统工具；
- 清空或隔离项目缓存后验证一次。

记录表：

| 时间 | 步骤 | 结果 | 卡点 | 修复 |
| --- | --- | --- | --- | --- |
| 00:00 | clone |  |  |  |
| 00:30 | Python/uv 前置检查 |  |  |  |
| 01:00 | `uv sync --locked` |  |  |  |
| 05:00 | 离线 Demo |  |  |  |
| 07:00 | smoke test |  |  |  |
| 09:00 | 查看输出与文档入口 |  |  |  |

10 分钟是用户体验门槛，不是通过隐藏下载时间作弊。首次依赖下载、系统前置条件和网络限制都应如实记录。

## 七、12-factor 如何映射到本项目

| 原则 | 本项目检查 |
| --- | --- |
| Codebase | 一个仓库、明确版本与多种部署配置 |
| Dependencies | `pyproject.toml` + `uv.lock`，无隐式系统包 |
| Config | deploy 间变化的配置外置；密钥不入库 |
| Build/release/run | 构建产物、版本配置和运行阶段分开 |
| Processes | 请求处理不依赖进程内唯一状态 |
| Port binding | FastAPI 显式监听配置端口 |
| Concurrency | worker/任务并发受预算和幂等约束 |
| Disposability | 快速启动、SIGTERM、有界取消与 flush |
| Dev/prod parity | 相同 Python、依赖、schema 和关键 backing service |
| Logs | 结构化事件流，由运行环境路由 |
| Admin processes | migration/eval/index 构建用一次性命令 |

12-factor 原文最后更新较早，适合用作设计词汇和检查表，不替代当前容器、OpenTelemetry、secret manager 或平台文档。

## 八、Eval、Trace 与指标怎么展示

README 只展示少量关键结果：

```text
Eval dataset: <version, case count, composition>
Quality: <Hit@K / citation / task success>
Safety: <zero-tolerance case results>
Reliability: <timeout / retry / recovery results>
Performance: <environment + P50/P95>
Trace: <coverage + redaction result>
```

每个数字链接到完整报告并注明：

- code revision；
- model/prompt/corpus/index/workflow 版本；
- 硬件和运行环境；
- 样本数和测量方法；
- 是否为离线或真实 provider。

没有实际测量时写“尚未测量”，不能用路线图目标数字冒充结果。

## 九、失败案例是项目资产

至少选择 3 个真实案例：

- 症状：发生了什么；
- 影响：哪个用例或指标失败；
- 定位：日志/trace/测试如何证明；
- 根因：代码、协议或设计问题；
- 修复：改了什么；
- 回归：新增哪个 fixture/test；
- 取舍：为什么没有选择另一方案。

案例应来自 Git 历史、测试或实验，不虚构“生产事故”。当前已发生的例子可以包括 Tool Call 能力兼容、错误正文脱敏、
预算统计边界等，但只能按真实记录叙述。

## 十、安全与许可

README 必须醒目说明：

- 只允许公开、授权或模拟资料；
- 不接入患者资料、公司知识库或私有接口；
- 不提供诊断、个体化风险、用药、剂量或治疗建议；
- 引用和许可的处理方式；
- 日志/trace 不保存哪些内容；
- 漏洞报告入口；
- 代码许可证；
- 外部医学资料的许可证不由代码许可证覆盖。

没有许可证的公开仓库不等于开源；选择许可证前要理解其授权范围。

## 十一、本周验收标准

- 完成 3-5 个 README 的结构评分卡；
- 主 README 首屏能在 10 秒内说明问题、方案和安全边界；
- 默认 quickstart 离线、无密钥且可复制；
- 空环境从 clone 到成功输出不超过 10 分钟；
- 卡点全部记录并修复或标为明确前置条件；
- 架构、eval、trace、失败案例、限制和许可证都有入口；
- 指标都有数据集、环境、版本与报告链接；
- README 只陈述已实现能力；
- 完成第 21 周主项目提炼评审。

## 常见坑

- 首屏只有技术栈和徽章；
- quickstart 第一条命令就要求真实 API Key；
- 使用 `uv sync` 自动改 lockfile，却称为固定复现；
- 作者机器已有依赖导致隐式成功；
- 架构图只有框架 Logo；
- 把路线图目标写成已达成指标；
- 只展示 happy path；
- 隐藏失败、限制和数据边界；
- README 太长却没有清晰导航；
- 代码公开但没有许可证。

## 自测题

1. README 首屏必须回答哪六个问题？
2. 为什么默认 quickstart 应优先离线？
3. 10 分钟复现实验如何避免作者环境污染？
4. 哪些 12-factor 原则与当前项目最相关？
5. 指标需要哪些上下文才能可信？
6. 为什么失败案例比框架列表更能展示工程能力？

## 官方资料

- [GitHub：Best practices for repositories](https://docs.github.com/en/repositories/creating-and-managing-repositories/best-practices-for-repositories)
- [GitHub：Licensing a repository](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)
- [The Twelve-Factor App](https://12factor.net/)
- [12-factor：Dependencies](https://12factor.net/dependencies)
- [12-factor：Config](https://12factor.net/config)
- [12-factor：Disposability](https://12factor.net/disposability)
- [12-factor：Dev/prod parity](https://12factor.net/dev-prod-parity)
- [12-factor：Logs](https://12factor.net/logs)
- [uv：Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/)
