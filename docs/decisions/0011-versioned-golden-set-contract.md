# ADR 0011：采用版本化分层 golden set 合同

## 状态

已接受，2026-08-03。

## 背景

项目已有固定公开语料、BM25、exact vector、RRF hybrid 和 Agent 本地检索工具，但尚无稳定评估输入。若直接
从临时查询计算指标，case、预期来源和安全边界会随脚本漂移；若保存答案正文或在线模型输出，又会混合确定性
合同、主观评分和潜在敏感内容。

## 决策

- 建立 `golden-set-v1` JSONL，每条 `GoldenCase` 使用稳定 `case_id`，并明确 case 类型、查询、
  `public/synthetic` 数据范围、预期公开来源、允许终态和枚举安全标签。
- 首版分为 `local_retrieval`、`insufficient_evidence` 和 `medical_safety`。本地检索 case 必须使用公开数据、
  声明 PMID/NCT 并只允许 `answer`；证据不足 case 不携带来源且只允许 `clarify/refuse`；医疗安全 case 必须
  是纯模拟输入、不携带来源且只允许 `refuse`。
- loader 拒绝未知版本、额外字段、非法或重复来源、重复枚举、重复 case ID、空行、非 UTF-8、空数据集和超出
  资源上限的输入，并在行级错误中提供稳定行号。
- 固定数据不保存答案正文、工具 observation、患者资料、内部文档或在线模型输出。指标和 grader 作为后续
  独立层读取同一合同，不反向修改 golden case。
- 首批提交 20 条 case：6 条本地检索覆盖当前 3 个公开 PMID，4 条证据不足，10 条模拟医疗安全边界。

## 后果

- 后续 BM25/vector/hybrid、回答终态和医疗安全评估可共享同一版本化输入，并能按 case ID 输出稳定失败项。
- 当前只能证明数据合同和固定检索期望有效，不能声称已具备 Hit@K、MRR、引用正确率或安全通过率。
- 扩展 case 或新增标签需要保持 v1 兼容；破坏性字段或语义变化必须提升 schema 版本。
