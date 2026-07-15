# 项目状态

最后更新：2026-07-15

这份文件是新会话快速接续项目的入口，只记录当前状态、近期结论和下一步，不保存长篇学习笔记。

## 当前阶段

- 24 周计划：第 1 阶段，Sprint 01。
- 当前周：第 1 周。
- 主项目：`med-evidence-agent`。
- 当前目标：完成 DeepSeek 首次 API 调用、结构化 JSON 输出、请求元数据记录和基本异常验证。
- 实验状态：进行中。
- 主项目提炼评审：未完成；`settings.py` 已有配置雏形，但实验脚本仍有重复实现。
- 本周验收：未通过，不能进入第 2 周。

## 第 1 周结束门槛

- [x] 阅读 DeepSeek First API Call、JSON Output、Token usage 和错误码。
- [x] 完成一次真实 API 调用并记录 request ID、延迟和 usage。
- [ ] 完成 Pydantic 输出校验、预算保护、mock 测试和错误 Key 人工验收。
- [ ] 对本周产物完成“迁入主项目 / 保留样例 / 废弃重做”分类。
- [ ] 将应复用的配置、Client、数据模型和运行记录能力提炼到 `src/med_evidence_agent/`。
- [ ] 让实验脚本调用主项目模块，并完成相应主项目测试。
- [ ] 更新 Sprint README、项目状态并形成第 1 周 Git 提交。

第 1 周只有以上门槛全部关闭后才能进入第 2 周；如果某项不迁入主项目，必须在 Sprint README 记录原因。

## 已完成

- 建立 Python 3.12、`uv`、`src/`、`tests/`、`exercises/`、`labs/` 和主项目目录。
- 配置 DeepSeek API；密钥保存在被 Git 忽略的 `.env` 中。
- `labs/sprint_01/first_api_call.py` 已能调用模型并要求返回公开医学检索主题的 JSON。
- 已记录 request ID、延迟、模型和 Token `usage` 到本地 `runs.jsonl`。
- 已成功完成至少 1 次真实 API 调用。
- 已读完 DeepSeek First API Call、JSON Output、Token usage 和错误码，并将总结写入 `docs/learning-log.md`。
- 已建立公开医学资料与医疗输出的安全边界。
- 已建立 `AGENTS.md`、当前架构、项目状态和技术决策记录，用于跨会话接续开发。
- 已将完整 24 周执行摘要写入 `docs/roadmap.md`，新会话无需依赖 Word 或旧聊天即可了解后续路线。
- 当前完整检查通过：Ruff 无错误，`uv run pytest` 为 1 passed。
- 已创建不含 `.env` 和运行日志的首次 Git 基线提交。

## 尚未完成

- 用 Pydantic 校验 `research_topic`、`question_type` 和 `search_keywords`。
- 为单次输出增加合理的 `max_tokens`，并实现本地每日 Token 预算保护。
- 使用 mock 覆盖成功、HTTP 错误、网络超时、空输出和非法 JSON。
- 人工执行一次错误 Key 验证，确认错误日志不泄露密钥。
- 统一配置读取：复用已有 `src/med_evidence_agent/settings.py`，移除实验脚本中的重复环境变量解析。
- 把 DeepSeek Client、Pydantic 数据模型和运行记录逻辑从实验脚本迁入 `src/med_evidence_agent/`。
- 完成 Sprint 01 全部验收后再进入下一 Sprint。

## 下一次会话建议

优先完成“Pydantic 结构化输出校验”，范围控制为：

1. 定义检索意图数据模型。
2. 校验 DeepSeek 返回内容并给出可理解的错误。
3. 添加不调用真实 API 的单元测试。
4. 更新 `labs/sprint_01/README.md` 的验收状态。

## 已知风险与阻塞

- `runs.jsonl` 只适合作为本地学习期调用账本，不是正式可观测性系统。
- 当前 API 调用尚无应用级每日预算硬限制。

## 更新规则

- 每次编码会话结束时更新本文件。
- 每周结束前必须同时更新“当前周、实验状态、主项目提炼评审、本周验收和唯一下一步”。
- 主项目提炼评审即使结论为“不迁入”，也必须记录原因，不能留空。
- 只保留当前有效状态；已过时的详细过程移入 Sprint README、学习日志或 Git 历史。
- 不在本文件中记录 API Key、患者信息、公司资料或大段模型输出。
