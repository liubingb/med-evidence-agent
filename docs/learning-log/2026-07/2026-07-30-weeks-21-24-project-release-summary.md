# 第 21-24 周公开项目说明、部署与发布验收资料学习总结

日期：2026-07-30

## 总结

第 21-24 周不再扩展 Agent 功能，而是把 24 周积累转化为可复现、可核验的项目交付资产：

```text
README 让陌生人理解并复现
  -> 唯一配套工具证明 packaging 与兼容性
  -> 真实证据支撑系统设计、Q&A 和项目能力摘要
  -> 空环境、部署、演示和回滚共同验证 v1.0
```

详细讲义：

- [第 21-24 周总览](../../../study_materials/weeks_21_24/README.md)
- [第 21 周：公开项目 README 与 10 分钟复现](../../../study_materials/weeks_21_24/week_21_project_readme.md)
- [第 22 周：Python 配套工具打包、版本与兼容性](../../../study_materials/weeks_21_24/week_22_packaging_tool.md)
- [第 23 周：系统设计、20 题 Q&A 与项目复盘](../../../study_materials/weeks_21_24/week_23_system_design_review.md)
- [第 24 周：部署、演示与 v1.0 最终验收](../../../study_materials/weeks_21_24/week_24_release_demo.md)

## 每周核心结论

### 第 21 周

- README 首屏先说明问题、目标用户、价值、安全边界和离线 quickstart，不以技术栈和徽章开场。
- 通过 FastAPI、Pydantic、Agents SDK、MCP Python SDK 和 LangGraph README 学习信息结构，不复制宣传语。
- quickstart 默认无密钥、无网络；真实 provider 作为显式可选路径。
- 空环境复现必须使用新目录、新虚拟环境和锁文件，并记录首次下载和系统前置条件。
- eval、trace 和性能数字都要链接版本化报告，路线图目标不能冒充实际指标。

### 第 22 周

- 正式配套产物只能有一个；推荐无密钥、供应商无关的离线 eval CLI。
- 配套工具复用主项目稳定 schema，不复制 RAG、Agent Loop 或安全业务逻辑。
- `pyproject.toml` 明确 build system、project metadata、dependencies 和 CLI entry point。
- wheel 与 sdist 都要构建，并在隔离环境从 artifact 安装运行三个固定样例。
- Python 包版本、数据 schema、报告、模型、workflow 和 MCP 版本分别记录。

### 第 23 周

- 每个项目说法分为 Implemented、Experimented、Measured、Designed 或 Read，措辞不能越级。
- 20 题覆盖 RAG、Agent、状态、MCP、安全、eval、trace 和成本，每题绑定代码、测试、ADR、trace 或报告。
- 45 分钟系统设计从需求和医疗安全边界开始，再进入架构、失败、指标和 trade-off。
- 失败故事必须来自真实实验；预习中发现的风险只能作为设计判断。
- 项目指标使用最终实际结果，并区分 mock、离线和真实 provider。

### 第 24 周

- 功能冻结，只修复发布阻塞、文档、安全、构建、部署和回滚问题。
- 源码路径与 artifact/container 路径都要在空环境复现。
- healthcheck 不调用真实模型；secret 扫描覆盖 Git、构建产物、镜像、日志、trace、报告和录屏。
- 5 分钟 Demo 同时展示成功、证据不足/拒答、失败恢复、eval/trace 和限制。
- `v1.0.0` 需要公开 API、兼容性、许可、release report、回滚和全部门禁，不按日历强行发布。

## 五个容易混淆的边界

| 容易混淆 | 正确认识 |
| --- | --- |
| README = 技术说明书 | README 是价值、复现和证据入口，细节链接到专门文档 |
| 公开仓库 = 开源 | 没有许可证时默认版权仍受限制 |
| editable install 通过 = 包可发布 | 必须从 wheel/sdist 在隔离环境安装验证 |
| 学过/设计过 = 做过 | 项目说明必须按证据等级区分 |
| v1.0 = 学习到第 24 周 | v1.0 是公开 API 与质量承诺，阻塞未清不能发布 |

## 对主项目的约束

- 当前真实进度仍是第 3 周 Day 1-2，不能因为 24 周资料已整理就跳过任何实验、提炼评审或里程碑。
- 第 21 周 README 只陈述届时已实现内容，当前路线图仍属于预习。
- 第 22 周配套工具必须经过“唯一性”评审，不能把仓库扩展成多个主项目。
- 第 23 周所有技术复盘材料以 Git、测试和报告为事实来源，不把 mock 或预习写成已交付能力。
- 第 24 周只有空环境、全量回归、部署、许可、回滚和文档全部通过后才打 `v1.0.0`。
- 全程只使用公开、授权或自行编写的模拟资料，不保存患者、公司或私密账号数据。

## 资料来源

- [GitHub：Best practices for repositories](https://docs.github.com/en/repositories/creating-and-managing-repositories/best-practices-for-repositories)
- [The Twelve-Factor App](https://12factor.net/)
- [Python Packaging：Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)
- [Python Packaging：Package formats](https://packaging.python.org/en/latest/discussions/package-formats/)
- [uv：Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/)
- [uv：Building and publishing](https://docs.astral.sh/uv/guides/package/)
- [GitHub：About releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)
- [GitHub：Licensing a repository](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)
- [Semantic Versioning 2.0.0](https://semver.org/)
