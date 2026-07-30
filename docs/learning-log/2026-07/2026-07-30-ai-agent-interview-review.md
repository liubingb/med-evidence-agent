# AI Agent 面试可用性审计

## 结论

24 周资料已经覆盖 AI Agent 应用工程的主要知识面，但原资料定位是学习讲义和未来路线，其中第 4-24 周大部分
内容尚未形成代码、评估报告或部署证据。因此，不能把整套讲义直接当作项目实战经历。

已新增 [AI Agent 面试专稿](../../../study_materials/interview/README.md)，集中提供：

- 与当前代码逐项绑定的证据地图；
- 面向 8 年后端候选人的 30 秒、90 秒、2 分钟和 5 分钟表达；
- 36 个可直接口述且明确真实边界的问答；
- Python/Agent 现场代码题；
- 45 分钟系统设计稿；
- 4 个 AI 项目 STAR，以及必须用本人事实填写的 3 个生产后端 STAR 模板；
- 简历项目段、7 天冲刺和自评分表。

## 当前适配岗位

- 候选人有 8 年后端工作经验，不应按初级或零经验转行定位，也不能包装成 8 年 AI 经验；
- 可以主投中级 AI Agent、AI 应用和 LLM 后端岗位，并根据既有架构、线上故障、交付和带领证据选择性冲刺
  偏后端/平台的高级 AI 应用岗位；
- 项目深挖时必须明确多轮 Loop 仍在离线 lab，主项目接入尚未完成；
- 既有生产后端经验可以证明通用工程成熟度，但仅凭当前项目仍不足以证明生产级 RAG、高级 Agent 平台、
  LangGraph 持久化、MCP 或 Agent 线上运维经验。

## 岗位校准

参考当前代表性官方岗位与工程资料，面试准备应优先覆盖：

1. Python 和系统工程基础；
2. 多步工作流、工具调用与上下文构造；
3. eval、失败分类与反馈闭环；
4. 生产可靠性、成本、延迟和可观测性；
5. 安全边界与清晰说明 trade-off。

参考资料：

- [OpenAI Applied AI Engineer, Codex Core Agent](https://openai.com/careers/applied-ai-engineer-codex-core-agent-san-francisco/)
- [LangChain Careers（当前岗位入口）](https://www.langchain.com/careers)
- [LangChain：State of Agent Engineering](https://www.langchain.com/state-of-agent-engineering)
- [Anthropic：Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)

## 项目进度边界

本次只整理面试材料，没有把第 4-24 周预习改写成已完成进度，也没有提前实现新框架。项目唯一下一步仍是：
先完成第 3 周主项目提炼评审，再接入真实异步 Agent Loop 和 15 条集成用例。
