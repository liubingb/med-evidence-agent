# 项目状态

最后更新：2026-07-22

这份文件是新会话快速接续项目的入口，只记录当前状态、近期结论和下一步，不保存长篇学习笔记。

## 当前阶段

- 24 周计划：第 1 阶段，Sprint 01。
- 当前周：第 2 周（官方资料阅读和首个单工具离线实验已完成）。
- 主项目：`med-evidence-agent`。
- 当前目标：实现只注册 `search_pubmed` 的最小工具注册表，覆盖正确分发、非法参数和未知工具；暂不实现超时和其他工具。
- 实验状态：第 1 周已完成；第 2 周学习文档和 `search_pubmed` 离线请求结构实验已完成，工具注册表未开始。
- 主项目提炼评审：第 1 周已完成；第 2 周阶段性结论为请求结构和参数模型迁入 `src/med_evidence_agent/tool_calling.py`，薄 CLI 保留为学习样例；本周最终评审尚未完成。
- 本周验收：首个离线实验 18 个新增测试通过，全量 43 passed；整个第 2 周尚未验收。

## 第 1 周收口结果

- [x] 阅读 DeepSeek First API Call、JSON Output、Token usage 和错误码。
- [x] 完成一次真实 API 调用并记录 request ID、延迟和 usage。
- [x] 完成预算保护和错误 Key 人工验收。
- [x] 建立复用主项目能力的最小 FastAPI `POST /analyze` 接口。
- [x] 验证 5 个公开医学主题都能通过结构化解析。
- [x] 对本周当前产物完成“迁入主项目 / 保留样例 / 废弃重做”分类。
- [x] 将配置、Client、数据模型、错误类型和运行记录能力提炼到 `src/med_evidence_agent/`。
- [x] 让实验脚本调用主项目模块，并完成相应主项目测试。
- [x] 更新 Sprint README、项目状态并形成第 1 周 Git 提交。

第 1 周只有以上门槛全部关闭后才能进入第 2 周；如果某项不迁入主项目，必须在 Sprint README 记录原因。

## 已完成

- 建立 Python 3.12、`uv`、`src/`、`tests/`、`exercises/`、`labs/` 和主项目目录。
- 配置 DeepSeek API；密钥保存在被 Git 忽略的 `.env` 中。
- `labs/sprint_01/first_api_call.py` 已能调用模型并要求返回公开医学检索主题的 JSON。
- 已使用 Pydantic `EvidenceQuery` 校验 DeepSeek 输出，并生成可重复构建的 JSON Schema。
- 已将 HTTP 状态码、DeepSeek 业务错误码、本地响应错误码和超时秒数统一为安全日志字段。
- 已增加离线 Schema Demo 和错误处理 Demo，不调用真实 API 即可练习 429、超时和非法 JSON。
- 配置、Client、模型、错误和记录器已提炼到主项目，真实实验不再重复核心实现。
- 新增应用服务统一执行预算检查、DeepSeek 调用与安全记录；UTC 当日成功 Token 达到预算时不发起外部请求。
- 已建立最小 FastAPI `POST /analyze`，使用明确的 Pydantic 请求/响应模型，并安全映射预算、超时和上游错误。
- 已使用故意伪造的 API Key 完成一次真实 401 验收；运行账本不含该 Key，也不持久化上游错误消息。
- 已通过真实 FastAPI `/analyze` 验证 5 个固定公开医学主题，5/5 成功，共消耗 3060 Token。
- `validate_public_topics.py` 作为可重复验收的学习样例保留，不迁入主项目业务包。
- 默认每日 Token 预算已从 10000 提升为 50000，仍可通过 `DEEPSEEK_DAILY_TOKEN_BUDGET` 覆盖。
- 已删除不再使用且与当前 `src/med_evidence_agent/` 架构重复的 `projects/` 占位目录。
- 新增 mock 测试覆盖成功、HTTP 错误、超时、空输出、非法 JSON、Schema 不匹配、预算拦截和 FastAPI；第 1 周收口时为 25 passed。
- 已记录 request ID、延迟、模型和 Token `usage` 到本地 `runs.jsonl`。
- 已成功完成至少 1 次真实 API 调用。
- 已读完 DeepSeek First API Call、JSON Output、Token usage 和错误码，并将总结写入 [DeepSeek 主题笔记](learning-log/2026-07/2026-07-15-deepseek-api.md)。
- 已将 Pydantic v2 第 1 周所需核心知识整理进 [Pydantic 主题笔记](learning-log/2026-07/2026-07-15-pydantic-v2.md)，并完成代码接入和测试。
- 已补齐 [10 组 Python 单项练习](../exercises/README.md)：语法、容器、函数、OOP、异常/JSON、asyncio、HTTPX、Pydantic、FastAPI 和 pytest；这些是可选学习材料，不代表本人已完成练习验收。
- 已建立公开医学资料与医疗输出的安全边界。
- 已建立 `AGENTS.md`、当前架构、项目状态和技术决策记录，用于跨会话接续开发。
- 已将完整 24 周执行摘要写入 `docs/roadmap.md`，新会话无需依赖 Word 或旧聊天即可了解后续路线。
- 已将 DeepSeek Tool Calls、strict mode、`tool_choice`、参数校验与安全执行边界整理进 [第 2 周主题笔记](learning-log/2026-07/2026-07-20-deepseek-tool-calls.md)。
- 已实现 `search_pubmed` strict 工具定义、指定函数请求体和 `SearchPubMedArgs` 本地校验；离线 CLI 不发送请求，非法 JSON、空查询、越界数量、缺字段和额外字段均被拒绝。
- 当前主项目检查通过：Ruff 无问题，`uv run pytest` 为 43 passed。
- 已创建不含 `.env` 和运行日志的首次 Git 基线提交。

## 尚未完成

- 第 2 周工具注册表、未知工具处理和超时控制尚未实现。
- `search_pubmed`、`search_trials` 和 `get_source_metadata` 等第 2 周工具尚未实现。

## 下一次会话建议

唯一下一步：实现只注册一个模拟 `search_pubmed` handler 的最小工具注册表，覆盖正确分发、非法参数和未知工具；不增加其他工具、不访问 PubMed、暂不做超时。

## 已知风险与阻塞

- `runs.jsonl` 只适合作为本地学习期调用账本，不是正式可观测性系统。
- 当前预算按 UTC 日期和已完成调用的实际 `usage` 统计；并发请求可能竞态，且预算下方的最后一次调用可能使实际值超过上限，正式系统需要原子预留。
- 默认预算提高到 50000 后，单日潜在用量也随之提高；需要时通过环境变量主动调低。
- strict 工具请求目前只做了离线结构校验，尚未调用 DeepSeek Beta 接口验证服务端兼容性。

## 更新规则

- 每次编码会话结束时更新本文件。
- 每周结束前必须同时更新“当前周、实验状态、主项目提炼评审、本周验收和唯一下一步”。
- 主项目提炼评审即使结论为“不迁入”，也必须记录原因，不能留空。
- 详细学习过程写入 `docs/learning-log/YYYY-MM/YYYY-MM-DD-topic.md`；本文件不重复保存长篇笔记。
- 只保留当前有效状态；已过时的详细过程移入 Sprint README、学习日志或 Git 历史。
- 不在本文件中记录 API Key、患者信息、公司资料或大段模型输出。
