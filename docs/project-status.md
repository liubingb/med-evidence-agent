# 项目状态

最后更新：2026-07-15

这份文件是新会话快速接续项目的入口，只记录当前状态、近期结论和下一步，不保存长篇学习笔记。

## 当前阶段

- 24 周计划：第 1 阶段，Sprint 01。
- 当前周：第 1 周。
- 主项目：`med-evidence-agent`。
- 当前目标：完成 DeepSeek 首次 API 调用、Pydantic 结构化输出、请求元数据记录和基本异常验证。
- 实验状态：进行中。
- 主项目提炼评审：本次能力已完成提炼；配置、Client、数据模型、错误类型和运行记录器已进入 `src/`，实验脚本已复用主项目模块。
- 本周验收：未通过，不能进入第 2 周。

## 第 1 周结束门槛

- [x] 阅读 DeepSeek First API Call、JSON Output、Token usage 和错误码。
- [x] 完成一次真实 API 调用并记录 request ID、延迟和 usage。
- [ ] 完成预算保护和错误 Key 人工验收。
- [x] 对本周当前产物完成“迁入主项目 / 保留样例 / 废弃重做”分类。
- [x] 将配置、Client、数据模型、错误类型和运行记录能力提炼到 `src/med_evidence_agent/`。
- [x] 让实验脚本调用主项目模块，并完成相应主项目测试。
- [ ] 更新 Sprint README、项目状态并形成第 1 周 Git 提交。

第 1 周只有以上门槛全部关闭后才能进入第 2 周；如果某项不迁入主项目，必须在 Sprint README 记录原因。

## 已完成

- 建立 Python 3.12、`uv`、`src/`、`tests/`、`exercises/`、`labs/` 和主项目目录。
- 配置 DeepSeek API；密钥保存在被 Git 忽略的 `.env` 中。
- `labs/sprint_01/first_api_call.py` 已能调用模型并要求返回公开医学检索主题的 JSON。
- 已使用 Pydantic `EvidenceQuery` 校验 DeepSeek 输出，并生成可重复构建的 JSON Schema。
- 已将 HTTP 状态码、DeepSeek 业务错误码、本地响应错误码和超时秒数统一为安全日志字段。
- 已增加离线 Schema Demo 和错误处理 Demo，不调用真实 API 即可练习 429、超时和非法 JSON。
- 配置、Client、模型、错误和记录器已提炼到主项目，真实实验不再重复核心实现。
- 新增 mock 测试覆盖成功、HTTP 错误、超时、空输出、非法 JSON 和 Schema 不匹配；当前项目测试为 18 passed。
- 已记录 request ID、延迟、模型和 Token `usage` 到本地 `runs.jsonl`。
- 已成功完成至少 1 次真实 API 调用。
- 已读完 DeepSeek First API Call、JSON Output、Token usage 和错误码，并将总结写入 [DeepSeek 主题笔记](learning-log/2026-07/2026-07-15-deepseek-api.md)。
- 已将 Pydantic v2 第 1 周所需核心知识整理进 [Pydantic 主题笔记](learning-log/2026-07/2026-07-15-pydantic-v2.md)；代码接入和测试仍未完成。
- 已补齐 [10 组 Python 单项练习](../exercises/README.md)：语法、容器、函数、OOP、异常/JSON、asyncio、HTTPX、Pydantic、FastAPI 和 pytest；这些是可选学习材料，不代表本人已完成练习验收。
- 已建立公开医学资料与医疗输出的安全边界。
- 已建立 `AGENTS.md`、当前架构、项目状态和技术决策记录，用于跨会话接续开发。
- 已将完整 24 周执行摘要写入 `docs/roadmap.md`，新会话无需依赖 Word 或旧聊天即可了解后续路线。
- 当前完整检查通过：练习目录 Ruff/格式检查通过，01-09 示例全部可运行，pytest 专项 11 passed，主项目 `uv run pytest` 为 1 passed。
- 已创建不含 `.env` 和运行日志的首次 Git 基线提交。

## 尚未完成

- 已为单次输出增加 `max_tokens=512` 默认限制，但还未实现本地每日 Token 预算保护。
- 人工执行一次错误 Key 验证，确认错误日志不泄露密钥。
- 完成 Sprint 01 全部验收后再进入下一 Sprint。

## 下一次会话建议

优先完成“每日 Token 预算保护”，范围控制为：

1. 在请求前读取当天 `runs.jsonl` 的累计 `total_tokens`。
2. 达到本地预算时拒绝真实请求，并给出可理解的错误。
3. 添加不调用真实 API 的预算单元测试。
4. 人工使用错误 Key 验证一次安全错误日志。

## 已知风险与阻塞

- `runs.jsonl` 只适合作为本地学习期调用账本，不是正式可观测性系统。
- 当前 API 调用尚无应用级每日预算硬限制。

## 更新规则

- 每次编码会话结束时更新本文件。
- 每周结束前必须同时更新“当前周、实验状态、主项目提炼评审、本周验收和唯一下一步”。
- 主项目提炼评审即使结论为“不迁入”，也必须记录原因，不能留空。
- 详细学习过程写入 `docs/learning-log/YYYY-MM/YYYY-MM-DD-topic.md`；本文件不重复保存长篇笔记。
- 只保留当前有效状态；已过时的详细过程移入 Sprint README、学习日志或 Git 历史。
- 不在本文件中记录 API Key、患者信息、公司资料或大段模型输出。
