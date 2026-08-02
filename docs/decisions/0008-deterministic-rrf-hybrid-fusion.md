# 0008：采用确定性 RRF 融合 BM25 与向量排名

- 状态：已接受
- 日期：2026-08-02

## 背景

BM25 与 exact vector 已在同一版本化 `EvidenceChunk` 语料上提供稳定排名，但两者的原始分数分别来自
Okapi BM25 与 cosine，相互不在同一量纲。最小 hybrid 层需要利用两路排序，同时保持离线可重复、来源可
追溯和资源有界。

## 决定

- 使用 Reciprocal Rank Fusion v1，两路每个命中的贡献固定为 `1 / (60 + rank)`；
- 只使用路线内排名，不归一化或直接相加 BM25 与 cosine 原始分数；
- 输入每路最多 100 条，要求 rank 从 1 连续且不重复，并拒绝同一路线的重复 `chunk_id`；
- 同一 `chunk_id` 跨路线合并为一个结果并累加两路贡献；如果完整 `EvidenceChunk` 不一致则拒绝融合；
- 输出保留完整 `EvidenceChunk`、BM25 rank 和 vector rank，按融合分数降序、`chunk_id` 升序稳定排名；
- 单路为空时退化为另一条路线的 rank 顺序，两路都为空时返回空结果；
- 本任务不做 source 级聚合，不封装检索服务，也不接入 Agent Loop。

## 影响

- 融合结果可解释、无需训练或网络，并可在未来替换 embedding provider 后继续复用；
- 固定 `k=60` 是当前 baseline 配置，是否优于单路检索必须由后续 golden set 与离线 eval 验证；
- 同一来源的不同 chunk 仍是不同检索单元，未来如需来源级去重，应在检索服务或评估合同中显式定义；
- 下一步将三条离线检索路径封装为项目级检索服务，再决定 Agent 工具 observation 合同。
