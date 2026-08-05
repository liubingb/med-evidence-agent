# 第 5 周：Docker、CI 与 v0.1 工程化收口

## 读到这里先懂这几个词

- **Dockerfile**：描述“怎样构建运行环境”的文本说明；它不是正在运行的服务。
- **image（镜像）**：按 Dockerfile 构建出的只读模板；**container（容器）**是这个模板的一次运行实例。
- **CI（持续集成）**：每次代码变化时自动安装依赖并运行 lint、格式和测试，尽早发现回归。
- **可复现**：相同代码、锁定依赖和构建规则在新环境得到相同结果，不只是“在我的电脑上运行过”。

## 本周目标

第 5 周不学新 Agent 框架，只把第 1-4 周已有能力变成可复现、可检查、可演示的 v0.1：

- 新环境按 README 可以启动；
- Docker image 能构建并运行 FastAPI；
- CI 使用与本地相同的 lint 和 test 命令；
- 配置来自环境，密钥不进入 image、日志或 Git；
- 10 个正例和 5 个异常/安全用例全量回归；
- 5 分钟内讲清问题、架构、失败边界和测试证据。

## 一、三层可复现性

| 层次 | 解决的问题 | 本仓库载体 |
| --- | --- | --- |
| Python 依赖 | 安装哪一组 Python 包 | `pyproject.toml` + `uv.lock` |
| 运行环境 | 用什么 OS/Python/系统依赖运行 | `Dockerfile` + image |
| 自动验收 | 每次提交执行哪些检查 | CI workflow + `make check` |

三者不能互相替代。锁文件不能固定操作系统，Docker image 不会自动证明测试通过，CI 如果不用锁文件也可能每次安装
出不同依赖。

## 二、Docker 必须懂

### 1. image 与 container

- Dockerfile 是构建说明；
- image 是不可变的分层产物；
- container 是 image 的一次运行实例；
- registry 用于分发 image；
- volume 保存需要跨 container 生命周期存在的数据。

本项目的本地 `runs.jsonl` 只是学习期账本。容器化时要明确它是临时文件、挂载文件还是完全关闭，不能悄悄写入
image layer。

### 2. 最小 Dockerfile 的思路

到第 5 周实现时应包含：

1. 固定 Python 3.12 的小型基础镜像；
2. 固定版本的 `uv`；
3. 先复制 `pyproject.toml` 与 `uv.lock` 安装依赖，利用构建缓存；
4. 再复制 `src/` 和运行需要的文件；
5. 使用 `uv sync --locked`，锁文件不一致时直接失败；
6. 用 exec form `CMD [...]` 启动 Uvicorn；
7. 以非 root 用户运行；
8. 只暴露服务端口，不把密钥写入 `ENV` 或 `ARG`。

这周先理解分层和缓存，不追求极限小镜像，也不提前搭 Kubernetes。

### 3. `.dockerignore`

至少排除：

```text
.git
.venv
.env
__pycache__
.pytest_cache
.ruff_cache
labs/sprint_01/runs.jsonl
```

`.gitignore` 不会自动等于 `.dockerignore`。构建上下文中出现 `.env`，即使最后没有复制进运行层，也可能进入历史
layer 或远程 builder。

### 4. 构建与运行时配置

- image 内保存非敏感默认值；
- API Key 只在运行 container 时注入；
- `.env` 不进入 image；
- 日志写 stdout/stderr，交给运行环境收集；
- 健康检查只证明进程和最小依赖可用，不进行昂贵模型调用。

## 三、CI 必须懂

### 1. 最小流水线

```text
checkout
  -> 安装固定版本 uv
  -> uv sync --locked
  -> uv run ruff check .
  -> uv run ruff format --check .
  -> uv run pytest
  -> 可选：构建 Docker image 与 smoke test
```

CI 应调用仓库已有命令，不在 YAML 里另造一套规则。后续可以让本地和 CI 都调用 `make check`，但要保证 format
检查也被覆盖。

### 2. 触发与权限

学习期建议在 push 和 pull request 触发。工作流默认只需要读取仓库内容：

- 使用最小 `permissions`；
- 不给测试 job 写仓库或发布权限；
- 第三方 action 固定到明确版本，严格环境可固定 commit SHA；
- 测试默认不使用生产密钥；
- 真实 API 验收单独手工触发，并设置预算与审批。

### 3. cache 不是正确性的来源

缓存只用于提速。删除缓存后流水线仍应通过。`uv.lock` 才是依赖解析的依据，`uv sync --locked` 用来阻止 CI
静默更新锁文件。

## 四、README 与 5 分钟演示

README 的最低结构：

1. 这个项目解决什么问题；
2. 明确它只整理公开医学证据，不做诊断或治疗建议；
3. 一张当前架构图；
4. 5-10 分钟 quickstart；
5. 一个正常示例和一个安全拒绝/失败示例；
6. 如何运行 lint、test 和 Docker；
7. 当前限制：工具仍是模拟还是真实、哪些功能未实现；
8. 测试数量和关键安全门槛；
9. 配置表，只写变量名和用途，不写真实值。

5 分钟演示顺序：

```text
30 秒：问题与边界
60 秒：架构与调用链
90 秒：一个正常公开主题
60 秒：一个 timeout / 未知工具 / 安全拒绝
45 秒：测试和 CI 证据
15 秒：当前限制与下一阶段
```

## 五、v0.1 收口清单

### 功能与安全

- [ ] `analyze -> tool -> observe -> clarify/refuse -> answer` 已进入主项目；
- [ ] 关键结论要求来源 ID；
- [ ] 重复调用和最大步数不会产生额外副作用；
- [ ] 公开资料边界与医疗安全拒答不回退；
- [ ] 日志不保存 Prompt、工具参数、结果正文、密钥或个人健康信息。

### 测试

- [ ] 10 个正例；
- [ ] 5 个异常/安全用例；
- [ ] 全量 `uv run pytest`；
- [ ] `uv run ruff check .`；
- [ ] `uv run ruff format --check .`；
- [ ] Docker container smoke test。

### 交付

- [ ] README 从空环境可复现；
- [ ] 配置项与 `.env.example` 一致；
- [ ] 架构文档反映真实代码；
- [ ] CI 绿；
- [ ] 5 分钟演示完成；
- [ ] 第 5 周主项目提炼评审有结论；
- [ ] 形成提交后再打 `v0.1`。

## 常见坑

- Dockerfile 使用 `latest`，几个月后无法复现；
- 把 `.env` COPY 进 image；
- 本地用 `uv`，CI 改用未经锁定的 `pip install`；
- CI 只跑测试，不检查 lint/format；
- 把真实模型调用放进每次 push 的测试；
- 为“工程化”提前加入消息队列、Kubernetes 或云平台；
- README 宣称已有 RAG/真实 PubMed，而代码仍是模拟工具。

## 自测题

1. `uv.lock`、Docker image、CI 分别固定什么？
2. 为什么先复制 lockfile 再复制源码能改善构建缓存？
3. 为什么 `.env` 不应通过 Docker build argument 注入？
4. 为什么真实模型验收不适合作为每次提交的阻断检查？
5. 一个 smoke test 应证明什么，不应该证明什么？
6. v0.1 演示中如何诚实表达模拟工具与真实能力的边界？

## 官方资料

- [Docker：Python language-specific guide](https://docs.docker.com/guides/python/)
- [uv：Using uv in Docker](https://docs.astral.sh/uv/guides/integration/docker/)
- [uv：Using uv in GitHub Actions](https://docs.astral.sh/uv/guides/integration/github/)
- [GitHub Actions：Building and testing Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python)
- [FastAPI：FastAPI in Containers](https://fastapi.tiangolo.com/deployment/docker/)
- [The Twelve-Factor App：Config](https://12factor.net/config)
- [The Twelve-Factor App：Logs](https://12factor.net/logs)
