# 第 5 周原理课：Docker 与可复现构建

## 1. “在我机器上能跑”为什么不够

一个 Python 项目运行结果受多层环境影响：

```text
源代码
  + Python 包版本
  + Python 解释器版本
  + 系统动态库
  + 操作系统
  + 环境变量
  + 启动命令
```

`uv.lock` 主要固定 Python 依赖解析，Docker image 固定操作系统和运行层，CI 固定验收步骤。可复现不是任何一个文件
单独完成的，而是三者组成的链。

## 2. Docker 的核心对象

### Dockerfile

声明如何构建 image。每条 `FROM`、`COPY`、`RUN` 等指令可能产生 layer。

### Build context

执行 `docker build .` 时，`.` 是发送给 builder 的文件集合。`.dockerignore` 决定哪些文件根本不进入构建上下文。
这就是为什么 `.env` 必须被排除：安全目标不是“最后没运行它”，而是“builder 从未收到它”。

### Image

只读分层模板。相同 layer 可复用缓存。image 应包含运行应用所需内容，不包含本地虚拟环境、Git 历史、测试缓存或密钥。

### Container

image 的运行实例。container 自己的可写层通常是临时的；删除 container 后数据可能消失。

### Volume / bind mount

将持久数据或开发源码放到 container 可访问位置。生产应用日志优先写 stdout/stderr；本项目学习期 JSONL 账本如果
确实需要保留，应显式挂载，而不是偶然写在 container 内部。

## 3. layer 与缓存

Docker 从上到下执行指令。当某一层输入变化时，该层及其后续层通常需要重建。

低效顺序：

```dockerfile
COPY . /app
RUN uv sync --locked
```

任何源码改动都会使 `COPY .` 变化，依赖安装层失效。

更合理的思路：

```dockerfile
COPY pyproject.toml uv.lock /app/
RUN uv sync --locked --no-install-project
COPY src /app/src
RUN uv sync --locked
```

依赖文件不变时，修改业务源码可以复用较昂贵的依赖层。

缓存只影响速度，不影响正确性。清空缓存后仍必须能从 Dockerfile 和锁文件完整构建。

## 4. 基础镜像选择

### `python:3.12-slim`

优点：

- 体积相对小；
- 保留 Debian 用户空间，调试和安装系统库方便；
- 对 Python 原生扩展兼容性通常比极简镜像省心。

代价：

- 仍需及时更新；
- 安装编译依赖时要注意清理；
- tag 可能移动，严格复现应固定 digest。

学习期先用 slim，理解完整过程；不要为了少几十 MB 直接跳到 distroless，导致无法排错。

## 5. uv 在容器中的两种方式

### 方式 A：把官方 uv 二进制复制到 Python image

```dockerfile
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /uvx /bin/
```

优点是运行环境仍以标准 Python image 为主。版本号应在实施当天对照 uv 官方文档更新并固定。

### 方式 B：使用包含 uv 的派生 image

更简单，但要明确基础操作系统、Python 来源和最终运行层。无论哪种方式，都不使用浮动 `latest` 作为长期可复现依据。

## 6. `uv sync --locked`

`--locked` 表示：

- 读取现有 lockfile；
- 如果 lockfile 与项目声明不一致就失败；
- 不在构建时偷偷重新解析和改锁。

这对 CI 和 Docker 很重要。构建环境应该验证仓库已提交的依赖决策，而不是替开发者做新的依赖决策。

生产 image 通常不需要 dev dependency，可考虑 `--no-dev`。但如果同一个 build stage 要运行测试，需要清楚测试依赖
在哪个 stage 安装。

## 7. multi-stage build

多阶段构建把“构建需要的工具”和“运行需要的产物”分开：

```text
builder stage
  Python + uv + 编译器 + headers
  -> 安装依赖 / 构建 wheel

runtime stage
  Python + 虚拟环境或 wheel
  -> 只运行应用
```

收益：

- 最终 image 更小；
- 编译工具不留在运行环境；
- 攻击面更小。

代价：

- 文件路径和动态库复制更复杂；
- builder 与 runtime OS 不兼容时会出错；
- 学习期容易为了“漂亮”过度设计。

第 5 周可先做单阶段正确版本，再用多阶段作为优化，不把优化当验收前置条件。

## 8. 非 root 用户

container 默认可能以 root 运行。即使 container 有隔离，应用进程也不需要 root 权限。

概念示例：

```dockerfile
RUN useradd --create-home --uid 10001 appuser
USER appuser
```

切换用户前要准备好目录权限。常见错误是先 `USER appuser`，后续 `uv sync` 或写账本时报 permission denied。

## 9. PID 1 与 exec-form CMD

推荐：

```dockerfile
CMD ["uv", "run", "uvicorn", "med_evidence_agent.api:app", "--host", "0.0.0.0"]
```

而不是：

```dockerfile
CMD uv run uvicorn ...
```

JSON 数组是 exec form，应用进程能更直接收到停止信号。shell form 会多一层 shell，信号和退出处理更容易出问题。

## 10. 配置与秘密

### Build-time

用来决定构建结果，例如基础版本。Dockerfile、build args 和 image history 都不适合存 API Key。

### Run-time

container 启动时注入环境变量。真实 `.env` 只留本地，被 `.gitignore` 和 `.dockerignore` 排除。

错误做法：

```dockerfile
ARG DEEPSEEK_API_KEY
ENV DEEPSEEK_API_KEY=$DEEPSEEK_API_KEY
```

即使后续 unset，也可能留在构建历史或缓存中。

## 11. 健康检查

健康检查应快速、确定、便宜：

```text
进程可响应
  + 路由可用
  + 必要本地资源已初始化
```

不要每隔几秒调用真实模型或 PubMed：

- 消耗额度；
- 外部故障会让本地服务被误判；
- 健康检查本身形成流量；
- 可能触发预算和限流。

可设计 `/health` 返回版本和本地状态，但这是第 5 周实现任务，不在预习时提前接入。

## 12. 停下来想一想

1. 为什么 `.env` 已被 `.gitignore` 忽略，仍必须写入 `.dockerignore`？
2. 修改 `src/api.py` 后，理想情况下哪几层需要重建？
3. `uv sync --locked` 失败为什么是好事？
4. image 中运行正常，为什么仍不等于 CI 应通过？
5. 本地 JSONL 账本放在 container 可写层有什么生命周期风险？

## 本课掌握标准

能从 build context 开始解释一份 Dockerfile 的每一层、缓存失效点、密钥边界、运行用户和停止信号；能说明 lockfile、
image、container 与 CI 各自解决什么问题。

