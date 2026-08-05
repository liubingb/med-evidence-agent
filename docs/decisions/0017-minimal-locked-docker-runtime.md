# ADR 0017：采用最小锁定依赖的非 root Docker 运行入口

## 状态

已接受，2026-08-05。

## 背景

项目已有本地 `uv` 开发入口和 FastAPI 服务，但新环境仍依赖宿主机 Python、依赖安装状态和工作目录。工程化
阶段需要一个可重复构建、默认安全且不把密钥或历史资料带入镜像的最小运行边界，同时不能提前引入 CI、云部署
或编排系统。

## 决策

- 使用固定 digest 的 Python 3.12 slim 基础镜像，并从固定 `0.11.28` 标签与 digest 的官方 uv 镜像复制工具；
  禁止在构建时使用宿主虚拟环境。
- 第一层只复制 `pyproject.toml`、`uv.lock` 和构建所需 README，以
  `uv sync --frozen --no-dev --no-install-project` 安装锁定运行依赖；复制 `src/` 后再以
  `uv sync --locked --no-dev --no-editable` 校验锁文件并安装正式包。
- 镜像只包含正式包和提交的本地公开语料，默认以 UID/GID `10001:10001` 和 exec-form Uvicorn 命令运行。
- 运行账本写到非 root 用户可写的 `/app/runtime/runs.jsonl`；密钥仅允许在 `docker run` 时通过环境注入。
- `.dockerignore` 排除 Git metadata、`.env*`、虚拟环境、缓存、日志、运行账本、测试和冻结的历史学习资料。
- 本地启动验收请求 `/openapi.json`，只证明 ASGI 应用可导入和 HTTP 服务可达，不调用模型、工具或网络数据源。

## 后果

- 新环境可以由一条 locked build 命令生成运行镜像，并验证 Python 3.12、非 root 身份、正式语料和默认 FastAPI
  入口；开发依赖和宿主状态不会进入运行环境。
- Python、uv 镜像和 Python 依赖均已固定；上游安全更新不会自动进入构建，必须显式更新 digest、重新构建并
  验收。当前仍未生成 SBOM 或签名，不能声称达到完整的软件供应链发布要求。
- 容器内账本默认是临时状态；需要保留时必须显式挂载受控 volume。当前不提供 Compose、CI、云部署、自动
  迁移或生产级健康检查。
