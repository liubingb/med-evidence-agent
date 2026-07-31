# 第 5 周实验、答案与口述复盘

## Lab 1：画出构建上下文

列出仓库所有顶层目录，分成：

- runtime 必需；
- build 必需；
- test-only；
- 完全不应进入 context。

### 参考结论

- `src/`：runtime 必需；
- `pyproject.toml`、`uv.lock`：build 必需；
- `tests/`：测试 image/job 需要，纯 runtime 未必需要；
- `labs/`：正式 runtime 通常不需要；
- `.git`、`.venv`、`.env`、cache、runs log：不进入 context；
- README 是否进入取决于 Python build backend 是否读取它，当前 `pyproject.toml` 声明 `readme = "README.md"`，
  构建项目时通常需要。

## Lab 2：解释 Dockerfile 每层

不看讲义，从空白写出：

```text
FROM
COPY uv
ENV
WORKDIR
COPY dependency files
RUN sync dependencies
COPY source
RUN install project
USER
CMD
```

为每一步写：

- 输入发生变化时是否使缓存失效；
- 是否接触密钥；
- 以哪个用户执行；
- 失败时怎样定位。

## Lab 3：证明 image 不含密钥

### 设计

- 在本地 `.env` 放明显哨兵值但不使用真实 Key；
- 构建 image；
- 检查 image history、导出文件列表和 container 环境；
- 哨兵值不能出现；
- `.env.example` 可以存在，但值为空。

不要把真实凭证用于安全测试。

## Lab 4：container 生命周期

运行 container，写入临时文件，停止并删除，再启动新 container。

回答：

- 哪些文件消失？
- volume 中哪些保留？
- stdout 日志在哪里查看？
- `runs.jsonl` 应采用哪种策略，为什么？

### 参考

学习期可以显式 bind mount 账本目录；正式可观测性应写结构化 stdout 并由外部系统收集。不能把 container 可写层当可靠
持久化。

## Lab 5：CI 从零复现

在临时干净 clone 或 CI 环境执行：

```text
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

记录：

- 首次耗时；
- cache 命中后耗时；
- 删除 cache 后结果是否一致；
- 是否读取了本地未提交文件或 `.env`。

## Lab 6：故意制造 CI 失败

分别制造并恢复：

1. lint 错误；
2. format 错误；
3. 测试断言错误；
4. lockfile 不一致；
5. Docker build 缺文件。

目标不是破坏主分支，而是看懂每一类失败日志，能够在两分钟内定位到正确层。

## Lab 7：配置审计

扫描：

- `Settings` 字段；
- `.env.example`；
- README 配置说明；
- Docker runtime 参数；
- CI secrets。

建立表：

| 变量 | 是否敏感 | 默认值 | 缺少时行为 | 日志允许记录？ |
| --- | --- | --- | --- | --- |

API Key 的最后一列必须是否。

## Lab 8：日志哨兵测试

构造：

```text
API_KEY_SENTINEL
PROMPT_SENTINEL
ARGUMENT_SENTINEL
UPSTREAM_MESSAGE_SENTINEL
```

触发成功、timeout、HTTP 错误和响应解析失败。捕获日志后确认哨兵值均不存在，同时 request ID、错误类型、延迟和 usage
等允许字段仍存在。

## Lab 9：README 陌生人测试

找一台干净环境，或者把自己当作从未见过项目的人：

1. 只读 README；
2. 不打开源码；
3. 10 分钟内完成离线测试；
4. 记录每一个需要猜测的步骤；
5. 修 README，而不是靠口头补充。

## Lab 10：5 分钟演示录像

录一遍并计时：

- 30 秒问题与安全边界；
- 60 秒架构；
- 90 秒正常场景；
- 60 秒失败场景；
- 45 秒测试/CI；
- 15 秒限制。

回看时删掉：

- 不必要的代码滚动；
- 未解释的术语；
- 把模拟能力说成真实能力；
- 没有证据的性能或准确率宣称。

## 原理课答案

### 为什么 `.gitignore` 不够？

Git 和 Docker 是两套文件选择机制。文件未被 Git 跟踪，仍可能位于磁盘并被 Docker build context 发送给 builder。

### 修改源码后哪些层重建？

如果依赖文件先复制并安装，源码变更只应使源码 COPY 及其后续项目安装层失效，第三方依赖层应复用。

### `uv sync --locked` 失败为什么是好事？

它暴露 `pyproject.toml` 与 lockfile 不一致，阻止 CI 或 image 静默安装一套未评审依赖。

### image 运行为什么不等于 CI 通过？

image 只证明某个运行路径可启动，不证明 lint、全部测试、安全用例和文档合同都满足。

### JSONL 写 container 层的风险？

container 删除后数据消失；多副本各写各的；磁盘无限增长；文件权限和路径随 image 改变；难以统一检索。

## 技术复盘题

### 1. 你如何容器化 uv 管理的 Python 项目？

> 我固定 Python 和 uv 版本，先复制 `pyproject.toml` 与 `uv.lock`，用 `uv sync --locked` 建依赖层，再复制源码安装
> 项目，以便缓存依赖。`.dockerignore` 在 build context 前排除 `.env`、本机 venv、Git 和运行账本。应用以非 root
> 用户和 exec-form CMD 运行，密钥只在 container 启动时注入。

### 2. 怎样保证本地与 CI 一致？

> CI 调用与本地相同的 lint、format 和 test 入口；从干净 checkout 用 lockfile 安装；缓存仅提速，删除后结果不变。
> 默认回归完全离线，真实模型验收独立手工触发并受预算保护。

### 3. 如何避免秘密进入 image？

> 首先用 `.dockerignore` 阻止 `.env` 进入 build context；不使用 ARG/ENV 传构建秘密；运行时通过环境或 secret
> manager 注入；再用哨兵值检查 image history、文件系统和 container 环境，测试日志也做负断言。

### 4. liveness 和 readiness 有什么区别？

> liveness 判断进程是否需要重启，readiness 判断当前实例是否应接流量。两者都不应频繁调用昂贵外部模型。依赖故障
> 是否影响 readiness 要根据服务语义决定，但不能让外部短暂波动触发无意义重启。

### 5. 你会如何展示 v0.1？

> 我先声明只做公开医学证据整理及安全边界，再展示主调用链、一个正常场景和一个 timeout/拒绝场景，随后展示离线
> 测试与 CI 证据，最后明确模拟工具、真实 API 覆盖和下一阶段 RAG 等限制。

## 60 秒本周总结

> 第 5 周我不增加新 Agent 能力，而是把已有能力变成可交付版本。`uv.lock` 固定 Python 依赖，Docker 固定运行层，
> CI 从干净环境重复 lint、format、test 和 smoke。密钥不进入 build context、image 或日志；配置来自环境；容器
> 日志面向 stdout。README 和 5 分钟演示必须区分真实与模拟能力。满足全部门槛并形成提交后，才打 v0.1。
