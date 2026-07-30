> 返回 [2026 年 7 月学习记录索引](README.md)。

# 2026-07-16｜最小 FastAPI `/analyze`

> 2026-07-30：第 3 周将 `/analyze` 升级为异步 Agent Loop；本文记录的单轮结构化能力现保留在
> `/structure`，当时的验收结论仍作为历史记录。

状态：第 1 周最小接口、离线测试和 5 个公开医学主题的真实解析验收均已完成。

## 本次实现

- `AnalyzeRequest` 只接受 `topic`，使用 Pydantic 限制长度、清理空白并拒绝额外字段。
- `POST /analyze` 复用 `EvidenceAnalyzer`，没有复制 CLI 的预算、调用或日志逻辑。
- 成功响应复用 `EvidenceQueryResult`，包含结构化查询、request ID、模型、延迟和 Token usage。
- 本地预算耗尽返回 HTTP 429，DeepSeek 超时返回 504，其他客户端或上游错误返回 502。
- API 错误响应只暴露稳定错误元数据，不回显上游消息、Prompt 或 API Key。
- 请求模型在调用分析服务前拒绝明显的真实患者资料、公司内部资料和个体化诊疗请求。

## 验证

- 使用 HTTPX `ASGITransport` 在进程内测试接口，不启动端口、不访问真实 DeepSeek。
- 已覆盖正常结构化响应、非法或敏感输入 422 和预算耗尽 429。
- 当前接口是一次模型调用的 HTTP 包装，不包含第 2 周工具注册、Tool Calling 或 Agent Loop。

## 真实主题验收

- 使用 `validate_public_topics.py` 通过本机 HTTP `POST /analyze` 验证 5 个固定公开医学主题。
- 主题覆盖公开临床指南、系统综述、随机对照研究、临床试验登记和依从性研究。
- 5/5 响应成功并通过 `EvidenceQueryResult` 校验，共消耗 3060 Token。
- 验收脚本保留在 Sprint 实验目录，作为可重复学习样例，不迁入主项目业务包。
