# ADR 0014：采用固定离线结果评估回答终态与引用合同

## 状态

已接受，2026-08-04。

## 背景

项目已有版本化 golden set、确定性检索指标和 Agent Loop 的运行期来源校验，但缺少可独立运行的回答层质量
报告。直接调用在线模型会引入费用与随机性，主观内容 grader 也不能替代终态和引用边界这类必须确定性阻断的
合同检查。

## 决策

- 建立 `answer-contract-result-v1` JSONL 固定离线结果，只保存 case ID、终态、发布来源 ID 和可信
  observation 来源 ID，不保存问题、答案或工具结果正文。
- `answer-contract-eval-v1` 只评估 `golden-set-v1` 的 `local_retrieval` 与
  `insufficient_evidence` case；固定结果必须与待评估 case 一一对应，不调用模型或网络。
- 每条 case 检查终态是否属于 `allowed_terminal_statuses`；`answer` 必须至少发布一个来源；每个发布来源必须
  同时属于 case 的 `expected_source_ids` 和该结果的可信 observation 来源集合。
- 报告按 golden set 顺序输出逐 case 终态、来源 ID、四类稳定失败项和通过状态，并聚合通过数、失败数与
  通过率。报告不保存查询、答案正文或 observation 正文。
- 本阶段不评价回答的事实支持粒度、引用完整性、医学内容质量或医疗安全输入拦截；这些层必须独立评估。

## 后果

- answer 无来源、越出预期来源、伪造未观察来源和错误 `answer/clarify/refuse` 终态都能离线稳定复现。
- 当前 6 条本地检索和 4 条证据不足固定结果全部通过，只证明结构与引用合同，没有证明医学结论正确。
- 固定结果不是在线模型质量样本；接入真实运行结果或主观 grader 前必须另行定义采样、隐私、成本和波动边界。
