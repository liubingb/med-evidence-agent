# ADR 0048：在默认 CI 运行无密钥隔离容器 smoke

## 状态

已接受，2026-08-27。

## 背景

项目已有固定 digest、锁定运行依赖和非 root 用户的 Dockerfile，也完成过手工 OpenAPI 验收；默认 CI 只检查
Python 代码与离线 eval，不能发现镜像构建、文件权限、lifespan 启动或运行用户回退。镜像 smoke 必须保持
公开医学证据项目的数据边界，不能读取密钥、发送分析请求或访问 DeepSeek、PubMed 和 ClinicalTrials.gov。

## 决策

- 本决策取代 ADR 0018 中“Docker 构建不属于默认 CI”的旧边界；真实 DeepSeek 和公开资料 API 仍不进入默认
  CI。
- 新增项目包 `container_smoke`，并由 `scripts/smoke_container.py` 提供可本地复用的薄入口；固定只构建
  `med-evidence-agent:ci-smoke`，不允许调用方替换标签或发布镜像。
- 构建最多等待 600 秒；容器使用随机临时名称和 `--network none`，显式清空 DeepSeek Key，并把所有运行时
  provider URL 指向容器回环拒绝端口。
- 不发布宿主端口；在容器内通过 Python 标准库有界轮询 `127.0.0.1:8000/openapi.json`，最多等待 60 秒，
  且只接受 HTTP 200。该探测不发送 `/analyze` 或其他业务请求。
- 启动前后分别确认 `/app/runtime/runs.jsonl` 不存在，并检查 UID/GID 为 `10001:10001`、提交的固定公开
  语料文件非空。报告只输出固定 schema、镜像标签、网络模式、HTTP 状态、身份和布尔验收结果。
- 容器启动命令一旦尝试，无论启动或后续检查成功、失败、超时或中断，都在 `finally` 中按本次随机名称尝试
  强制清理；只有已确认启动的容器清理失败才覆盖原错误并报告 `container_cleanup_failed`。
- Dockerfile 显式把语料及其父目录设置为非 root 可遍历、文件只读，避免构建宿主的权限位使 UID 10001 无法
  完成 lifespan 启动。
- 默认 GitHub Actions 在九层离线 suite 后运行该入口；`make container-smoke` 提供相同本地验收，而
  `make check` 继续保持不要求本机 Docker 的 Python 离线门禁。

## 后果

- push 和 pull request 现在会阻断镜像构建、OpenAPI 启动、运行身份、语料权限或账本副作用回退；本次真实
  验收已实际发现并修复语料继承 `0600 root:root` 后导致非 root 启动失败的问题。
- 应用运行期完全无容器外网络；Docker build 仍可能从镜像仓库和依赖源读取固定构建输入，CI runner 必须提供
  Docker daemon。构建和启动均有上限，但会增加默认 CI 时间。
- 本任务不发布镜像，不接入 registry，不生成 SBOM 或签名，也不增加 Compose、云部署、Kubernetes、MCP、
  编排系统或新的 Agent 框架。
