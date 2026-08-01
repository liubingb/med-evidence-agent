# 0007：采用可替换 embedding 合同和 exact vector baseline

- 状态：已接受
- 日期：2026-08-01

## 背景

版本化 `EvidenceChunk` 和 BM25 已提供可重建的关键词检索基线。下一阶段需要在同一 chunk 身份和来源合同上
建立最小向量检索，验证文档/查询 embedding 兼容性、向量失败边界和稳定 top-k，同时保持自动测试完全离线。

## 决定

- 定义同步 `EmbeddingProvider` 合同，并用 `EmbeddingMetadata` 固定 provider、模型、版本、维度和 L2 归一化；
- `VectorRecord` 将已验证向量、metadata 与完整 `EvidenceChunk` 绑定，拒绝重复 `chunk_id`；
- 文档按有界 batch 生成向量，查询与文档必须使用完全相同的 metadata；
- 拒绝数量或维度不一致、非数值、NaN、Infinity、零向量和非 L2 单位向量，provider 内部错误映射为稳定错误；
- 小规模语料采用 exhaustive cosine search；由于向量已 L2 归一化，使用内积计算，并以 `chunk_id` 稳定处理
  同分；
- 提供无需网络或模型下载的 `token-hashing-l2-v1` 确定性基线，用于合同、索引和排序验收，不把它描述为
  预训练语义 embedding；
- 重建命令以相同的 `rank`、`score`、`chunk_id`、`source_id` 字段输出 BM25 和向量排名；两者固定查询均
  首位命中 `PMID-30553010`；
- 本任务不接入 Agent Loop，不实现 ANN，不引入外部向量数据库。

## 影响

- 未来可替换为本地模型、托管 embedding 或数据库索引，但必须保留 metadata 兼容性、稳定 chunk/source
  身份、错误校验和命中合同；
- exact search 的复杂度随 chunk 数线性增长，适合当前小语料，不是大规模生产索引方案；
- hashing embedding 主要反映 token 重叠，不能代表真实语义召回质量，后续需要在 golden set 上比较替代
  provider；
- 下一步可在 BM25 与 exact vector 的稳定排名上实现可解释的 hybrid fusion，仍保持来源可追溯。
