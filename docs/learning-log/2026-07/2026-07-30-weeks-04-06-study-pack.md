# 第 4-6 周预习资料整理

日期：2026-07-30

## 结论

已在 [`study_materials/weeks_04_06/`](../../../study_materials/weeks_04_06/) 建立独立预习目录，覆盖：

- 第 4 周 FastAPI testing、pytest fixture/mock、依赖覆盖和异常 trace 回放；
- 第 5 周 Docker、uv、CI、配置/日志、README 与 v0.1 收口；
- 第 6 周 `EvidenceRecord`、确定性清洗与 chunk、JSONL、BM25、embedding 合同与 exact dense；
- 每天 2-3 小时的 12 天集中学习安排。

资料把官方阅读、当前仓库代码入口、最小练习、自测题和验收标准放在一起，便于集中建立完整知识地图。

收到“短版过于简单”的反馈后，又增加了
[`full_course/`](../../../study_materials/weeks_04_06/full_course/) 完整版课程，共 12 个分章：

- 第 4 周：Agent 测试不变量、Stub/Fake/Mock、fixture、仓库测试导读、10 个实验、答案与口述复盘；
- 第 5 周：Docker 构建与缓存、uv 锁定、CI 权限、配置日志、带注释示例、10 个实验与答案；
- 第 6 周：从 3 条资料走通 `EvidenceRecord -> EvidenceChunk -> JSONL -> BM25/dense -> top-k`，
  再学习数据版本、评估和 pgvector 等延伸内容。

短版继续用于快速复习，完整版用于逐章自学。

## 2026-07-31 修订

收到“第 6 周 RAG 部分不够好”的反馈后，重新梳理了内容顺序：

- 新增一篇从 3 条模拟公开资料出发的主课，把 retrieval、augmentation、generation 分开；
- 先映射仓库已经完成的语料构建与 BM25，再聚焦当前 embedding 合同和本地 exact dense；
- 实验改成读取正式包、手算 cosine、实现确定性 Fake、验证 top-k 和比较 BM25/dense；
- BGE-M3、pgvector、ANN 与 Agent 接入降为后续选修，不再冒充当前前置条件。
- 将各章零散的自检题合并为一份周级思考与口述复盘，并为每题提供参考答案和原文定位。

本次修订只调整学习资料，没有修改主项目代码，也没有改变 `MVP-RAG-002` 的实现顺序。

## 进度边界

初版只整理预习资料，没有实现第 4-6 周代码，也不代表对应历史 Sprint 已完成。仓库后来已切换为纵向 MVP
交付；当前真实进度和唯一下一步统一以 `docs/project-status.md` 为准。

## 安全边界

第 6 周资料特别保留以下约束：

- 只使用公开、明确授权或自行编写的模拟资料；
- “可公开访问”不自动等于“可任意复制和再分发”；
- 每条资料保留来源、日期、许可/条款结论和 checksum；
- 不接入真实患者资料、公司内部资料、私密账号数据；
- 检索结果不用于诊断、个体化用药、剂量或治疗建议。
