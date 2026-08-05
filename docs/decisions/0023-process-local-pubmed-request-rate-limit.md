# 0023：用进程内异步滑动窗口限制 PubMed 请求

- 状态：已接受
- 日期：2026-08-05

## 背景

FastAPI lifespan 已在请求之间共享 PubMed `AsyncClient` 和工具注册表，但并发 `/analyze` 会让 ESearch、
EFetch 和 PMID 详情请求同时进入 NCBI。项目当前不支持 NCBI API key，需要把无 key 时每秒最多 3 次请求的
边界落实到共享运行路径，并明确排队、取消和已有 timeout 的关系。

## 决定

- 新增可注入单调时钟的 `AsyncSlidingWindowRateLimiter`，正式 PubMed 路径固定使用 1 秒窗口、最多 3 次许可；
- lifespan 为每个应用进程构造一个限速器，并把它注入共享 `PubMedClient`；ESearch、搜索后的 EFetch 和按
  PMID 详情 EFetch 每次实际 HTTP 请求都从同一对象取得许可；
- 等待者严格按进入顺序组成 FIFO，只有队首等待窗口到期；排队任务取消时移出队列，未取得的许可不写入窗口，
  后续等待者立即继承队首位置；
- 许可在进入 HTTP 边界前记入滑动窗口；取得许可后的取消仍保留配额，因为请求可能已经发送；
- PubMed client timeout 只传给取得许可后的单次 `httpx` 请求；工具 handler 总 timeout 继续覆盖限速等待与
  完整工具执行，超时通过任务取消清理队列；
- 自动测试注入手动时钟和 `MockTransport`，确定性验证并发窗口、FIFO、取消不占配额、三类 E-utilities 路径
  共用许可，以及排队不提前启动 HTTP timeout。

## 影响

- 单进程 FastAPI 运行时的全部 PubMed 请求现在共享无 API key 的 3 次/秒边界，不再因并发请求绕过限制；
- 限速器只保存单调时间戳和匿名等待对象，不记录 query、PMID、来源正文或网络错误；
- 高并发时工具总 timeout 可能在取得 HTTP 许可前结束，此时返回现有稳定 `tool_timeout`，不会新增重试或发送
  被取消的请求；
- 这是单进程合同，多 worker、多容器或多副本会各自持有配额；当前不引入外部状态、分布式限速、自动重试或
  API key 模式。
