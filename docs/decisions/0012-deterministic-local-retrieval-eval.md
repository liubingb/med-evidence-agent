# ADR 0012：采用完整固定语料上的确定性检索评估

## 状态

已接受，2026-08-04。

## 背景

项目已有版本化 golden set 和同一语料上的 BM25、exact vector、RRF hybrid 检索能力，但没有统一指标与失败
报告。只检查单个首位命中无法比较三条路线，也无法在查询或索引变化后定位具体回退。在线模型输出具有成本和
随机性，不适合作为本阶段检索质量的判定输入。

## 决策

- `retrieval-eval-v1` 只读取 `golden-set-v1` 中的 `local_retrieval` case，忽略回答、证据不足和医疗安全层，
  不调用模型或网络。
- 三条路线共享同一批固定 chunk 和同一个查询；索引各构建一次。每条 case 以第一个预期 `source_id` 的排名
  计算 Hit@1、Hit@3 和 reciprocal rank，总体 MRR 是所有 case reciprocal rank 的算术平均，未命中计 0。
- 为保证 MRR 是完整排名而非截断近似，首版只接受不超过 100 个 chunk 的小规模评估语料，排名深度等于语料
  chunk 数。扩大规模前必须显式设计分层采样或截断指标，不能静默改变口径。
- 报告输出三路逐 case 的 `rank`、`chunk_id`、`source_id`、首个相关排名，以及所有 Top-3 未命中的失败项；
  同时记录 corpus/cleaning/chunking、embedding 与 fusion 版本 metadata。
- 报告不保存查询正文、chunk 正文、答案、工具 observation 或模型输出。不同路线的原始 BM25/cosine/RRF
  分数不进入跨路线质量比较。

## 后果

- 固定语料上的回退能以 case ID、路线和版本稳定复现，并可在后续 CI 任务中作为离线质量输入。
- 当前 6 条 case、3 个 chunk 的三路 Hit@1、Hit@3 和 MRR 均为 1.0，只证明小规模固定回归通过，不证明
  hashing embedding 具有预训练语义能力，也不能外推到大规模语料。
- 回答终态、引用正确性、内容质量和医疗安全仍需独立 grader；本决策不定义这些指标。
