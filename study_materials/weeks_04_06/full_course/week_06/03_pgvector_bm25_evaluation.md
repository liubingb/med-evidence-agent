# 第 6 周延伸：pgvector、BM25 与检索评估

> 前置阅读：[用 3 条资料从零理解 RAG](00_rag_from_zero.md)。
>
> 本章是扩展知识，不是当前 `MVP-RAG-002` 的实施清单。当前先完成内存 exact dense 与 BM25 对比；只有数据规模、
> 持久化需求或 P95 证明有必要时，再评估 PostgreSQL + pgvector 和近似索引。

## 1. 为什么使用 PostgreSQL + pgvector

pgvector 让向量与关系数据放在同一个 PostgreSQL 中：

- 文本、metadata 和 embedding 可事务更新；
- 可以用 SQL 过滤日期、来源和语言；
- 支持 exact 与 approximate nearest-neighbor；
- 复用 PostgreSQL 的备份、约束和监控；
- 后续可与 full-text search 组合。

当前数据很小，暂不选择它作为实现依赖；这里学习它是为了理解未来迁移时哪些合同应保持不变。

## 2. 教学表结构

假设 embedding 维度为 `D`，正式实现时用模型实际输出替换：

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE document_chunks (
    index_version text NOT NULL,
    chunk_id text NOT NULL,
    source_id text NOT NULL,
    chunk_index integer NOT NULL,
    title text NOT NULL,
    content text NOT NULL,
    metadata jsonb NOT NULL,
    embedding vector(D) NOT NULL,
    PRIMARY KEY (index_version, chunk_id)
);

CREATE INDEX document_chunks_source_idx
    ON document_chunks (index_version, source_id);
```

为什么 metadata 不全部塞进 JSONB？

- 高频过滤和约束字段应有明确列；
- `source_id`、`chunk_index` 需要唯一性/排序；
- JSONB 适合较灵活的扩展 metadata；
- 数据合同仍由应用模型和数据库约束共同保护。

## 3. exact cosine search

```sql
SELECT
    chunk_id,
    source_id,
    content,
    embedding <=> :query_embedding AS cosine_distance
FROM document_chunks
WHERE index_version = :index_version
ORDER BY embedding <=> :query_embedding
LIMIT :top_k;
```

注意 pgvector 使用近似索引时，需要 `ORDER BY` 距离操作符本身并升序，才能正确匹配索引。写成
`ORDER BY 1 - distance DESC` 可能无法使用索引。

## 4. 为什么先 exact

默认 exact search：

- 遍历候选并返回完整 recall；
- 结果是近似索引的对照；
- 配置简单；
- 在几十到几百 chunks 上足够快。

先解决：

- 数据正确；
- 向量维度正确；
- 查询处理一致；
- 距离方向正确；
- metadata 过滤正确；
- top-k 结果可解释。

没有 exact baseline 就上 HNSW，结果差时无法区分是 embedding 问题还是 ANN recall 损失。

## 5. HNSW

HNSW 构建多层近邻图。

特征：

- 查询速度/召回取舍通常优于 IVFFlat；
- 构建慢；
- 使用更多内存；
- 不需要先有训练数据；
- 参数如 `m`、`ef_construction`、查询时 `ef_search` 影响速度和 recall。

教学 SQL：

```sql
CREATE INDEX document_chunks_embedding_hnsw_idx
ON document_chunks
USING hnsw (embedding vector_cosine_ops);
```

不是第 6 周默认动作。只有数据规模和 P95 表明 exact 不够，再加入并与 exact 比 recall。

## 6. IVFFlat

IVFFlat 先把向量分到多个列表，查询时只探测部分列表。

特征：

- 构建更快、内存较少；
- 需要已有数据完成聚类训练；
- `lists` 与 `probes` 影响速度/recall；
- 数据太少或 lists 不合理时结果可能很差；
- 数据分布大变后可能需要重建。

这正是 10 篇资料不应先用它的原因。

## 7. metadata filtering

概念查询：

```sql
SELECT ...
FROM document_chunks
WHERE index_version = :version
  AND source_id = ANY(:allowed_source_ids)
  AND metadata->>'language' = :language
ORDER BY embedding <=> :query_embedding
LIMIT :top_k;
```

approximate index 与过滤组合时要特别小心：索引先找候选，再过滤，可能剩不够 k 条。第 7 周会正式做来源白名单；
第 6 周先理解过滤不是简单附加条件，必须测试返回数量和 recall。

## 8. BM25 的直觉与公式

对查询词 `q` 和文档 `D`，BM25 常写成：

```text
score(D, Q) =
  Σ IDF(q) *
  [ f(q,D) * (k1 + 1) ] /
  [ f(q,D) + k1 * (1 - b + b * |D| / avgdl) ]
```

其中：

- `f(q,D)`：查询词在文档中的频率；
- `IDF(q)`：词越稀有，区分度通常越高；
- `|D|`：文档长度；
- `avgdl`：平均文档长度；
- `k1`：控制词频饱和；
- `b`：控制长度归一化。

### 词频饱和

一个词出现 10 次通常比出现 1 次相关，但不应简单高 10 倍。BM25 让收益逐渐饱和。

### 长度归一化

长文档天然包含更多词，不应只因更长就获得过高分。

### IDF

“NCT01234567”这样的稀有试验编号区分度高；“study”到处出现，区分度低。

## 9. PostgreSQL full-text search 不等于 BM25

PostgreSQL 原生 `tsvector`、`tsquery`、`ts_rank`/`ts_rank_cd` 提供词法检索与排名，但其 ranking 公式不是自动等同于
Okapi BM25。

实验报告要准确写：

- 如果用 `rank_bm25` 等库：BM25 baseline；
- 如果用 PostgreSQL `ts_rank_cd`：PostgreSQL full-text baseline；
- 如果使用额外 BM25 扩展：写清扩展和版本。

把所有关键词检索都叫 BM25，会让对比结论失真。

## 10. 中文与医学词项

英文全文检索常有成熟分词和词干化。中文没有空格，直接按空格 tokenization 会失败。医学检索还包含：

- 连字符；
- 希腊字母；
- 基因/药物缩写；
- 试验编号；
- 中英文混合；
- 同义词。

BGE-M3 的多语言能力不等于 BM25 自动支持中文分词。baseline 必须写清 tokenizer，否则分数不可解释。

小实验可以：

- 英文摘要先用明确英文 tokenizer；
- 中文模拟资料用明确的分词方案；
- 或把中英文数据分开评估；
- 不在同一个指标中掩盖语言差异。

## 11. top-k

top-k 是系统返回的候选数量，不是质量指标。k 增大通常：

- recall 上升；
- 延迟和上下文成本上升；
- 无关结果增多；
- 同源重复机会增加。

比较 k=1、3、5，观察命中与噪声。不要直接把 k=20 的任何命中称为检索成功。

## 12. 人工相关性标签

固定查询样例：

```json
{
  "query_id": "q01",
  "query": "exercise and glycemic control in type 2 diabetes",
  "relevant_source_ids": ["PMID-DEMO-001", "PMID-DEMO-004"],
  "notes": "Both sources discuss adult exercise interventions."
}
```

标签要在看系统结果前尽量确定，否则容易根据结果倒推“它也算相关”。

## 13. Hit@k

只要 top-k 中存在一个相关来源：

```text
Hit@k(query) = 1
```

否则为 0。整体：

```text
Hit@k = 命中的查询数 / 查询总数
```

例：10 个查询中 8 个在 top-5 命中，Hit@5 = 0.8。

它不关心第 1 名还是第 5 名，也不关心多个相关来源是否都召回。

## 14. MRR

第一个相关结果排名为 `rank`：

```text
RR = 1 / rank
MRR = 所有 query 的 RR 平均
```

例如相关结果分别在 1、2、未命中：

```text
MRR = (1 + 1/2 + 0) / 3 = 0.5
```

路线图第 8-9 周才正式使用 MRR；第 6 周理解它有助于发现“都命中 top-5，但 dense 排名更靠前”。

## 15. dense 与 BM25 对比

准备不同失败类型：

| 查询类型 | dense 可能优势 | BM25 可能优势 |
| --- | --- | --- |
| 同义改写 | 是 | 可能失败 |
| 精确试验编号 | 可能弱 | 是 |
| 稀有药物名 | 视模型而定 | 常有优势 |
| 跨语言语义 | 多语言模型可能有优势 | 依赖 tokenizer |
| 否定/细粒度条件 | 两者都可能失败 | 两者都可能失败 |

记录失败原因比宣布谁“更强”重要。第 8 周 hybrid search 才会利用互补性。

## 16. 延迟测量

至少区分：

- query embedding 延迟；
- 数据库检索延迟；
- 总检索延迟；
- 冷启动模型加载；
- top-k；
- 数据规模；
- exact/ANN；
- device。

不能把首次模型下载 30 秒和后续查询 50ms 混成一个平均值。

## 17. 停下来想一想

1. 为什么 approximate search 必须与 exact 对比 recall？
2. HNSW 为什么不是“永远更好”？
3. PostgreSQL `ts_rank_cd` 为什么不能直接写成 BM25？
4. Hit@5 相同的两个系统，质量仍可能怎样不同？
5. metadata 过滤为什么可能让 ANN 返回少于 k 条？

## 本课掌握标准

能写出 exact cosine SQL，解释 HNSW/IVFFlat 的使用条件；能说明 BM25 的词频饱和、IDF 和长度归一化；能人工计算
Hit@k 与简单 MRR，并按失败类型比较 dense 和词法 baseline。
