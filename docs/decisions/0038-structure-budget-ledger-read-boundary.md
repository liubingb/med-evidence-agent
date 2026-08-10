# 0038：收口兼容结构化入口的预算账本读取边界

- 状态：已接受
- 日期：2026-08-10

## 背景

兼容 `POST /structure` 在模型调用前通过同步 `DailyTokenBudget` 读取本地 JSONL 账本。文件 I/O 故障或严格
账本校验失败会分别抛出 `OSError` / `ValueError`；此前这些异常会越过稳定 API 边界形成通用 500。读取失败
不能被当作模型错误写入账本，也不能通过跳过或修改损坏记录继续调用模型。

## 决定

- `EvidenceAnalyzer` 将预算读取与模型调用的错误处理区间分开；预算读取抛出 `OSError` / `ValueError` 时，
  在模型调用前转换为现有 `TokenBudgetLedgerError`；
- `/structure` 将该错误明确映射为 `token_budget_ledger_unavailable` HTTP 503，只发布稳定状态和错误类型；
- 失败请求不调用模型、不追加错误记录，不跳过、修复、删除或重写账本，也不发布输入、账本行、底层 I/O
  消息或路径；
- 同步兼容入口不引入跨请求 fail-closed 状态；记录器恢复后的下一请求重新读取实际账本，并按读取结果继续
  正常预算拒绝或模型调用；
- 用临时损坏 JSONL 与可控 Fake recorder 覆盖文件原样、`OSError` / `ValueError`、零模型调用、零记录写入、
  API 脱敏映射和恢复后重新读取。

## 影响

- `/structure` 的预算账本读取故障不再泄露底层异常或形成通用 500；
- 同一 `TokenBudgetLedgerError` 在异步 `/analyze` 门禁中仍会关闭当前 lifespan，在同步 `/structure` 中只终止
  当前调用；两条路径共享稳定外部状态，但保持各自既有状态语义；
- 当前不覆盖模型成功后的 usage 记录故障、`/analyze` 共享门禁、历史 Tool Call CLI、自动修复、外部数据库
  或分布式协调。
