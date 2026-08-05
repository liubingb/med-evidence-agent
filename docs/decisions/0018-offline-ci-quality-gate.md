# ADR 0018：采用默认离线的确定性 CI 质量门禁

## 状态

已接受，2026-08-05。

## 背景

项目已有 locked Docker 运行入口、301 项离线测试和四类版本化评估，但这些检查仍依赖开发者手工逐项执行。
工程化阶段需要在每次 push 和 pull request 上自动阻断格式、合同、安全或固定质量基线回退，同时不能读取真实
密钥、调用 DeepSeek/PubMed，或把在线模型波动引入合并门禁。

## 决策

- 使用 GitHub Actions 的单个只读 quality job，在 Python 3.12 上安装固定 `0.11.28` 版本的 uv，并执行
  `uv sync --locked`；缓存只按 `uv.lock` 提速，不作为依赖正确性来源。
- 依次执行 Ruff、`ruff format --check`、全量 pytest 和四个确定性 eval CLI；不允许忽略任一步退出状态。
- 工作流不引用 GitHub secrets，显式清空 DeepSeek Key，并把 DeepSeek/PubMed URL 指向本地拒绝端口。测试的
  HTTP 边界继续使用 Fake、dependency override 和 `MockTransport`，全局自动 fixture 拒绝真实 TCP 连接，
  eval 只读取仓库内固定公开/模拟数据。
- 保持 eval 的 JSON 标准输出合同，同时新增进程级门禁：BM25、vector、hybrid 的 Hit@1、Hit@3、MRR 必须
  保持当前 1.0 基线；回答合同、医疗安全和人工评分必须全部 case 通过，标签/维度分层也必须全通过。
- 用静态工作流合同测试锁定触发器、权限、Python/uv/lockfile 配置、命令顺序、四个 eval 和禁止
  `continue-on-error` 的约束。

## 后果

- 固定数据、实现或依赖变化造成的质量回退会以非零退出码阻止 CI 通过，本地 `make check` 可运行同一组质量
  命令。
- 默认 CI 不验证真实 DeepSeek/PubMed 链路、Docker 构建或云环境；这些仍属于显式 smoke 或后续发布流程。
- 当前固定小数据集全部指标为 1.0，因此采用零容忍门槛。扩大语料、调整 case 或引入统计型 grader 前，必须
  另行版本化阈值和波动口径，不能静默放宽现有门禁。
