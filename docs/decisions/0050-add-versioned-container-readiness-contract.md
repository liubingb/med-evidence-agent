# ADR 0050：以版本化 health endpoint 建立容器就绪合同

## 状态

已接受，2026-08-30。

## 背景

现有容器 smoke 以 `/openapi.json` HTTP 200 判断 FastAPI 启动完成。OpenAPI 是接口描述合同，不应同时承担
稳定就绪信号；Dockerfile 也没有原生 `HEALTHCHECK`，运行方无法直接读取容器 health 状态。

## 决策

- 新增 `GET /healthz`，只有 lifespan 已挂载 `RuntimeResources` 时返回精确
  `{"schema_version":"health-v1","status":"ready"}`；资源未就绪时复用稳定 `runtime_not_ready` 503。
- health handler 只检查共享资源对象是否存在，不构造请求级 analyzer，不读取 Key，不调用模型或工具，不
  访问网络，也不写运行账本；响应不包含配置、路径、依赖版本详情或运行指标。
- Dockerfile 增加固定间隔、单次超时、启动宽限和重试次数均有上限的 `HEALTHCHECK`，只用镜像已有 Python
  标准库回环请求 `/healthz`，不增加 curl 或其他运行依赖。
- 容器 smoke 升级为 `container-smoke-v3`。同一次 fixed-tag build 和同一个临时容器共用一个最多 60 秒的
  启动期限：先等待 health HTTP 200 与精确响应，再独立检查 OpenAPI HTTP 200，继续执行原身份和内容审计，
  最后等待 Docker health 为 `healthy`。
- health 非 200/不可达、OpenAPI 非 200、Docker `unhealthy` 或总期限耗尽均返回稳定脱敏阶段并非零退出；
  任一路径继续执行原有无条件容器清理。

## 后果

- 应用就绪状态与接口文档解耦，本地 Docker 和默认 CI 可验证同一正式 health 合同。
- `/healthz` 只代表当前进程的 lifespan 资源完成初始化，不探测 DeepSeek、PubMed 或 ClinicalTrials.gov
  可达性，也不代表业务请求、预算账本写入或外部依赖健康。
- 本任务不发送分析请求、不读取 Key、不发布镜像，也不引入 registry、SBOM/签名、多架构构建、Compose、
  云部署、Kubernetes、MCP、编排系统或新的 Agent 框架。
