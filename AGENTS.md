# med-evidence-agent 协作规则

本文件适用于整个仓库。无论使用哪个 AI 编码会话，都先读取本文件以及下面列出的项目文档。

## 项目目标

- 主语言是 Python 3.12，依赖与命令统一使用 `uv`。
- 当前执行模式是纵向 MVP 交付，只持续演进一个主项目：`med-evidence-agent`。
- 只编写项目级代码：核心实现放入 `src/med_evidence_agent/`，自动测试放入 `tests/`，数据导入、索引、
  eval 和运维命令放入 `scripts/`。
- `exercises/`、`labs/` 和 24 周 Sprint 路线已冻结为历史学习资料；不再新增每周练习、Sprint Demo 或实验后
  再迁移的双份实现。
- 当前主线是公开医学证据整理，不是诊断或治疗系统。
- 当前范围与交付顺序以 `docs/mvp-delivery-plan.md` 和 `docs/project-status.md` 为准。

## 每个会话开始时

1. 阅读 `README.md`、`docs/project-status.md`、`docs/mvp-delivery-plan.md`、`docs/architecture.md` 和
   `docs/data-boundary.md`。
2. 如果本地存在 `.local/20-day-study-plan.md`，读取其中的当前学习日、掌握要求和复盘清单；该文件只用于
   私人学习进度，不决定项目代码顺序。
3. 检查 `git status` 和最近提交，保留用户已有修改，不覆盖无关文件。
4. 从 `docs/project-status.md` 确认当前完成项、阻塞项和唯一下一步。
5. 明确本次会话只处理一个可验证的项目目标，避免同时铺开后续能力。
6. 只有维护历史代码时才阅读对应 `labs/sprint_xx/README.md`；正常项目开发不进入 `exercises/` 或 `labs/`。

## GitHub 操作

- 优先使用本机已登录的 `gh` CLI 和 `git` 操作 GitHub，无需连接 GitHub 插件。
- 如果沙箱限制联网，按当前会话的权限流程申请执行所需命令，避免把网络失败误判为 GitHub 登录失效。

## 项目级直接交付

所有新能力直接进入主项目，不再执行“先做周实验、再提炼迁移”的流程：

1. 先定义输入、输出、失败状态、安全边界和验收条件。
2. 在 `src/med_evidence_agent/` 实现可复用核心逻辑，避免单文件 Demo 和重复实现。
3. 在 `tests/` 增加单元、组件或集成测试；外部服务默认使用 Fake、MockTransport 或固定公开样例。
4. 只有数据导入、索引重建、eval、smoke 或运维入口放入 `scripts/`，脚本必须调用正式包能力。
5. 不新增 Python 语法练习、每周实验、教学 CLI 或只为展示概念存在的占位模块。
6. 重要架构取舍写入 `docs/decisions/`；当前状态和唯一下一步写入 `docs/project-status.md`。

一个项目目标只有同时满足以下条件才算完成：

- 核心实现已进入 `src/`，相关命令进入必要的 `scripts/`；
- 正常、异常、安全和资源边界有相称的自动测试；
- Ruff、格式和相关回归通过；
- 架构、状态、README 或决策文档已按实际变化同步；
- 已形成范围清晰、可追踪的 Git 提交。

## 学习记录约定

- `docs/learning-log.md` 只保存月份索引和一句话摘要，不写长篇笔记。
- 每个月使用 `docs/learning-log/YYYY-MM/` 目录；目录中的 `README.md` 只保存当月主题索引。
- 每个独立主题写入 `docs/learning-log/YYYY-MM/YYYY-MM-DD-topic.md`；同一主题跨会话更新原文件，不按会话新建。
- 月份变化时创建新的月份目录和月份索引，并在总索引新增一行。
- 只有实际发生文档阅读或技术学习总结时才更新学习记录；日常项目编码不强制写学习笔记。
- `docs/project-status.md` 只记录当前状态和下一步，过时过程移入决策记录、相关项目文档或 Git 历史。

## 编码约定

- 新的可复用代码优先放入 `src/med_evidence_agent/`，不要长期堆在单文件 Demo 中。
- API 输入输出使用明确的数据模型和类型标注；外部请求必须设置超时并处理异常。
- 测试统一放入 `tests/`；不为新能力在 `labs/` 建立第二套实现或专用测试。
- 除非 `docs/mvp-delivery-plan.md` 或新的技术决策明确要求，不新增大型 Agent 框架。
- 密钥只写入 `.env`，日志、测试快照和提交内容不得包含密钥。
- 运行记录可以保存 request ID、耗时、Token 用量和错误类型，但不保存个人健康信息或敏感原文。

## 数据与医疗安全

- 只使用公开、明确授权或自行编写的模拟资料。
- 禁止接入真实患者资料、公司知识库、内部文档、私有接口或私密账号数据。
- 不提供诊断、个体化用药、剂量或治疗建议。
- 公开医学结论必须保留来源；证据不足时明确说明，不允许编造引用。

## 完成与交接

一次编码会话结束前应当：

1. 运行与改动相称的测试，通常至少执行 `uv run pytest`。
2. 更新 `docs/project-status.md` 中的完成项、阻塞项和下一步。
3. 达成或调整 MVP 里程碑时更新 `docs/mvp-delivery-plan.md`。
4. 架构发生变化时更新 `docs/architecture.md`；重要取舍写入 `docs/decisions/`。
5. 只有修改历史 Sprint 产物时才更新对应 Sprint README。
6. 汇报改动文件、测试结果和下一次会话建议，不把聊天记录当作唯一项目记忆。
7. 本次确实包含学习总结时，更新对应主题文件，并确认月份索引和总索引仍然准确。
