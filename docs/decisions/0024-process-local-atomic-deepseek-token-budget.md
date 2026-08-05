# 0024：用共享异步门禁原子执行 DeepSeek 每日预算

- 状态：已接受
- 日期：2026-08-05

## 背景

`POST /analyze` 的每个请求此前各自创建 `DailyTokenBudget`，并在每轮模型决策前独立读取已完成调用账本。两个
并发请求可能同时看到预算仍有余额，随后同时发起 DeepSeek 请求；即使第一条响应的实际 usage 已使预算越界，
另一条在途调用也不会被阻止。

## 决定

- FastAPI lifespan 构造一个 `AsyncDailyTokenBudgetGate`，所有请求级 `RecordedDecisionModel` 共享该对象，
  继续为每个请求保留独立的 `calls`、usage、request ID 和 step 状态；
- 每次 Agent 模型决策在同一异步锁临界区内重新读取 UTC 当日成功 usage、检查预算、调用 DeepSeek，并在释放
  锁前把成功响应的实际 usage 追加到现有脱敏 JSONL 账本；
- 锁等待依赖 asyncio 的可取消语义；等待任务取消时不进入模型边界、不写 usage，持锁调用失败时写现有脱敏
  错误 metadata 并释放锁，后续等待者重新从账本计算；
- 保留既有单次超额合同：只要调用开始时 `tokens_used < token_budget` 就允许执行，不按 `max_tokens` 预留；
  最后一次调用可按实际 usage 越界，但记账后同进程后续调用会被阻止；
- 门禁只保存锁、账本路径和预算数值，不保存查询、Prompt、消息、reasoning、工具内容、来源或上游响应；
- 自动测试使用受事件控制的 Fake model 和临时 `RunRecorder`，确定性验证并发对账、等待取消、失败释放、单次
  超额与 lifespan 共享身份。

## 影响

- 同一 lifespan 的 `/analyze` 不再出现多个请求同时通过旧预算快照的竞态；成功调用的实际 usage 在下一次
  检查前可见；
- DeepSeek 模型调用在单个应用进程内被串行化，吞吐与排队延迟受最长单次模型调用影响；工具执行不持有该锁；
- 当前不改变每日预算数值，不增加预估预留、重试、外部数据库或分布式锁；`/structure`、历史 CLI、多 worker
  和多副本仍不共享门禁；
- HTTP 200 后本地解析失败、请求已发送后的取消、账本写入失败或进程中断仍可能造成实际 Token 与本地账本不
  一致，需要后续独立定义可确认 usage 的失败记账与 fail-closed 合同。
