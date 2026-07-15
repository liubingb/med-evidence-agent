# AiAgent 协作规则

本文件适用于整个仓库。无论使用哪个 AI 编码会话，都先读取本文件以及下面列出的项目文档。

## 项目目标

- 主语言是 Python 3.12，依赖与命令统一使用 `uv`。
- 24 周只持续演进一个主项目：`med-evidence-agent`。
- `exercises/` 用于单项 Python 练习，`labs/` 用于可独立验收的阶段实验，`src/med_evidence_agent/` 用于主项目可复用代码。
- 当前主线是公开医学证据整理，不是诊断或治疗系统。

## 每个会话开始时

1. 阅读 `README.md`、`docs/project-status.md`、`docs/roadmap.md`、`docs/architecture.md` 和 `docs/data-boundary.md`。
2. 阅读当前 `labs/sprint_xx/README.md` 的目标、状态与验收点。
3. 检查 `git status`，保留用户已有修改，不覆盖无关文件。
4. 明确本次会话只处理一个可验证目标，避免提前实现后续 Sprint。

## 编码约定

- 新的可复用代码优先放入 `src/med_evidence_agent/`，不要长期堆在单文件 Demo 中。
- API 输入输出使用明确的数据模型和类型标注；外部请求必须设置超时并处理异常。
- 测试放入 `tests/`；固定实验可以在对应 `labs/sprint_xx/` 保留少量专用测试或样例。
- 除非当前 Sprint 明确要求，不新增大型 Agent 框架。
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
3. 更新当前 Sprint README 的状态与验收结果。
4. 架构发生变化时更新 `docs/architecture.md`；重要取舍写入 `docs/decisions/`。
5. 汇报改动文件、测试结果和下一次会话建议，不把聊天记录当作唯一项目记忆。
