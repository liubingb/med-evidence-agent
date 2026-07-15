# med-evidence-agent

24 周持续演进的公开医学证据整理 Agent。

## 初始范围

- 接收公开医学研究主题、公开指南问题或论文链接。
- 生成结构化检索意图与待补充的非个人化信息。
- 后续逐步接入公开资料工具、RAG、来源审核、trace、eval 和 MCP。
- 对个体症状、诊断、用药或治疗请求安全拒答。

## 数据边界

只使用公开、授权或模拟资料；不接入真实患者数据、公司知识库或内部文档。详细规则见 [`docs/data-boundary.md`](../../docs/data-boundary.md)。

## 目录约定

主项目成熟后，可在本目录下建立独立的 `pyproject.toml`、`src/` 和 `tests/`。前期先复用仓库根目录的环境与工具，减少重复配置。

当前进度见 [`docs/project-status.md`](../../docs/project-status.md)，当前代码结构见 [`docs/architecture.md`](../../docs/architecture.md)。
