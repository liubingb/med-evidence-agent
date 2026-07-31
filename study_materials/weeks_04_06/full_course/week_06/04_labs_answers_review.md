# 第 6 周实验、答案与口述复盘

这组实验按当前项目的真实顺序设计。前 7 个实验使用现有小语料和 Fake Embedding，不下载真实模型、不安装
pgvector、不接入 Agent Loop。

## 实验总路线

```text
Lab 1：画出现有数据流
  -> Lab 2：EvidenceRecord 变成 EvidenceChunk
  -> Lab 3：重建 JSONL 并执行 BM25
  -> Lab 4：手算 cosine
  -> Lab 5：设计 Fake Embedding
  -> Lab 6：执行 exact dense top-k
  -> Lab 7：比较 BM25 与 dense
  -> Lab 8：验证错误边界

可选：
  -> Lab 9：接真实 embedding adapter
  -> Lab 10：评估是否需要 pgvector
```

## Lab 1：画出现有 RAG 数据流

### 任务

只阅读下列文件：

- `src/med_evidence_agent/models.py`
- `src/med_evidence_agent/corpus.py`
- `src/med_evidence_agent/bm25.py`
- `scripts/rebuild_corpus.py`
- `tests/test_corpus.py`

不看讲义，自己画：

```text
公开 JSON / PubMed
  -> ?
  -> ?
  -> JSONL
  -> ?
  -> search hit
```

### 参考答案

```text
公开 JSON / PubMed
  -> EvidenceRecord
  -> clean_evidence_text
  -> chunk_evidence_record / build_corpus
  -> EvidenceChunk[]
  -> write_corpus_jsonl
  -> read_corpus_jsonl
  -> BM25Index
  -> BM25SearchHit
```

### 掌握标准

能指出每一步的输入、输出、错误和对应测试。

## Lab 2：一条 EvidenceRecord 怎样变成 chunk

### 输入

```python
record = EvidenceRecord(
    source_id="PMID-1001",
    source_url="https://pubmed.ncbi.nlm.nih.gov/1001/",
    source="pubmed",
    title="Exercise and type 2 diabetes",
    abstract=(
        "Structured exercise may improve glycemic control "
        "and insulin sensitivity."
    ),
)
```

### 任务

使用一个较小的 `ChunkingConfig`，观察：

- 清洗后的文本；
- chunk 数量；
- 每个 `chunk_id`；
- overlap；
- `source_id` 和 URL 是否保留。

### 必须测试

- 相同输入生成相同 chunk ID；
- `overlap_chars >= max_chars` 被拒绝；
- 空白和控制字符被稳定处理；
- 修改 chunk 文本后，Pydantic 拒绝不匹配的 `chunk_id`；
- 结果可追溯到原始来源。

### 关键理解

chunk 不是普通字符串。它是“文本 + 来源 + 版本 + 顺序 + 切分参数”的数据合同。

## Lab 3：重建语料并执行 BM25

### 执行

```bash
uv run python scripts/rebuild_corpus.py \
  --verify-query "structured exercise insulin resistance type 2 diabetes" \
  --expected-source-id PMID-30553010
```

### 观察

- 输入记录数；
- 输出 chunk 数；
- 输出 JSONL 路径；
- 固定查询第一名；
- 是否访问网络；
- 相同命令执行两次，文件内容是否相同。

### 参考结论

- 命令读取仓库内固定公开记录；
- 不访问 DeepSeek 或 PubMed；
- 相同输入、清洗版本和 chunk 参数应生成相同字节；
- BM25 第一名命中预期来源；
- 这证明关键词基线可重建，不证明 dense retrieval 或完整 RAG 已完成。

## Lab 4：手算 cosine similarity

给定：

```text
query = [1, 0]
a     = [1, 1]
b     = [0, 1]
c     = [-1, 0]
```

公式：

```text
cos(a, b) = (a · b) / (||a|| × ||b||)
```

### 自己先算

1. `query` 与 `a`；
2. `query` 与 `b`；
3. `query` 与 `c`；
4. 从高到低排序。

### 答案

```text
cos(query, a) = 1 / sqrt(2) ≈ 0.707
cos(query, b) = 0
cos(query, c) = -1

排序：a > b > c
```

如果使用 cosine distance：

```text
distance = 1 - similarity
```

则距离越小越相似。

## Lab 5：设计确定性 Fake Embedding

### 目标

不下载真实模型，也能验证索引逻辑。

### 合同思路

```python
class EmbeddingProvider(Protocol):
    @property
    def dimension(self) -> int:
        ...

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        ...

    def embed_query(self, text: str) -> list[float]:
        ...
```

### Fake 数据

```text
"diabetes exercise" -> [1.0, 0.0]
"blood pressure"     -> [0.0, 1.0]
"sleep memory"       -> [-1.0, 0.0]
```

query：

```text
"physical activity glycemic control" -> [0.9, 0.1]
```

### 必须验证

- 相同文本每次返回相同向量；
- document/query 维度一致；
- 空文本被拒绝；
- NaN 和 Infinity 被拒绝；
- 返回向量数量与输入文本数量一致；
- Fake 不访问网络。

### 为什么不是随机向量

随机向量会让测试排序不稳定，也无法表达“这个 query 应该命中哪条资料”。

## Lab 6：实现或阅读 exact dense top-k

### 核心伪代码

```python
query_vector = provider.embed_query(query)

scored = []
for record in vector_records:
    similarity = cosine_similarity(
        query_vector,
        record.embedding,
    )
    scored.append((similarity, record.chunk))

scored.sort(
    key=lambda item: (-item[0], item[1].chunk_id)
)

hits = scored[:limit]
```

### 必须测试

- 预期 chunk 排第一；
- 相同分数使用 `chunk_id` 稳定排序；
- 空索引返回空结果；
- `limit <= 0` 被拒绝；
- `limit` 超过资源上限被拒绝；
- query/document 维度不一致被拒绝；
- 非有限浮点数被拒绝；
- 每个 hit 保留完整 `EvidenceChunk`。

### 为什么 hit 必须带完整 chunk

排名本身不能用于引用。后续 Agent observation 需要 `source_id`、URL、标题和文本。

## Lab 7：公平比较 BM25 与 dense

### 固定三类 query

#### 精确术语

```text
PMID-30553010 structured exercise
```

预期：BM25 通常有优势。

#### 同义改写

```text
physical activity blood sugar management
```

预期：dense 更可能识别与 `exercise / glycemic control` 的语义关系。

#### 无相关资料

```text
astronomy black hole
```

观察：检索器是否仍强制返回结果，以及应用应怎样表达“没有足够证据”。

### 对比表

| query | 预期来源 | BM25 top-3 | dense top-3 | 差异原因 |
| --- | --- | --- | --- | --- |

### 必须遵守

- 使用同一组 query；
- 使用同一组 `EvidenceChunk`；
- 分别保留 rank 和各自分数；
- 不直接相加 BM25 score 与 cosine；
- 在运行前写下预期来源；
- 记录失败 query，不只记录平均结果。

## Lab 8：错误边界

为每个错误写出：

| 错误 | 在哪一层拒绝 | 是否重试 | 安全日志字段 |
| --- | --- | --- | --- |
| 空 EvidenceRecord 文本 | 模型/语料合同 | 否 | source ID + error type |
| 重复 source ID | corpus builder | 否 | error type |
| 损坏 JSONL | corpus reader | 否 | line number + error type |
| 空 embedding 文本 | provider boundary | 否 | error type |
| 维度不一致 | vector contract/index | 否 | expected/actual dimension |
| NaN/Infinity | vector validation | 否 | error type |
| 非法 top-k | retriever | 否 | limit |
| 模型下载 timeout | 真实 adapter | 有界重试或失败 | model ID + error type |

日志不能保存：

- 患者信息；
- 私密资料正文；
- API Key；
- 完整 Prompt；
- 未授权语料。

## 可选 Lab 9：接入真实 embedding adapter

只有 provider 合同、Fake 和 exact search 全部测试完成后再做。

### 实施前决定

- 模型名称与 revision；
- 向量维度；
- 是否归一化；
- query/document 是否使用不同前缀；
- 最大文本长度；
- batch size；
- CPU、Apple Silicon 或 GPU；
- 下载缓存与许可；
- timeout 和错误合同。

### smoke 标准

使用三条自行编写的安全文本：

- 两条语义相近；
- 一条无关；
- 相近文本分数高于无关文本；
- 记录冷启动和热运行耗时。

这只是 adapter smoke，不是检索质量结论。

## 可选 Lab 10：什么时候迁移 pgvector

不要因为“RAG 通常配向量数据库”就迁移。

先回答：

1. 当前 chunk 数是多少？
2. exact search 的 P95 是否不满足目标？
3. 内存占用是否成为问题？
4. 是否需要数据库事务、metadata filtering 或持久化？
5. 迁移后能否保持相同 `EvidenceChunk` 和 search hit 合同？
6. 是否有 exact baseline 用于测 ANN recall？

如果没有真实瓶颈，保留本地 exact search 更简单。

## 常见误区

### “装好向量数据库就有 RAG”

错误。向量数据库只解决部分存储和检索问题；数据合同、chunk、embedding、来源、评估和 generation 仍需应用负责。

### “cosine 最高的结果一定正确”

错误。相似度只表示向量接近，不证明科学事实、许可、时效或结论支持关系。

### “top-5 有相关资料，所以效果很好”

不完整。还要看排名、噪声、重复 chunk、无相关 query 和失败类型。

### “BM25 比向量老，所以可以删掉”

错误。BM25 对精确编号、药物名和缩写可能更强，也是 dense/hybrid 的对照基线。

### “真实模型比 Fake 更适合测试”

错误。Fake 验证控制逻辑和资源边界；真实 adapter 用少量 smoke 验证兼容性，两者职责不同。

## 技术复盘题

### 1. 当前项目已经完成了 RAG 吗？

> 还没有完成整条 RAG。当前已完成公开资料到 `EvidenceRecord`、确定性 `EvidenceChunk`、可重建 JSONL 和 BM25
> baseline；正在实现 embedding 合同与 exact dense retrieval。检索服务、Agent 工具接入、generation 和引用评估
> 属于后续任务。

### 2. 为什么 `EvidenceChunk` 不能只是字符串？

> 检索结果需要可追溯到来源，并且必须知道使用哪一版清洗和切分规则。完整合同保留 `source_id`、URL、chunk 顺序、
> 版本和窗口参数，后续才能验证引用、重建语料和稳定比较。

### 3. 为什么先 BM25，再 dense？

> BM25 实现简单、确定、离线，对精确术语有优势；它建立了关键词 baseline。dense 完成后可以用同一 query 对比排序，
> 判断语义检索到底解决了哪些 BM25 失败，而不是默认向量一定更好。

### 4. 为什么先 exact，不先 pgvector？

> 当前语料很小，exact search 简单且不牺牲召回，是验证 embedding、距离、排序和资源边界的最好基线。只有规模或 P95
> 证明需要时，才迁移 pgvector/ANN，并用 exact 结果测 recall。

### 5. 为什么检索结果不等于最终回答？

> 检索结果只是相关证据候选。模型还需要基于证据生成，应用需要验证 source ID、拒绝未观察来源，并在证据不足或医疗
> 越界时 clarify/refuse。

## 60 秒总结

> 当前 RAG 学习从数据流开始：公开资料统一成 `EvidenceRecord`，经过版本化确定性清洗与切分得到
> `EvidenceChunk`，再写成可重建 JSONL。BM25 已提供关键词 baseline；下一步通过统一 embedding provider 把
> document 和 query 映射到同一向量空间，用 cosine 做本地 exact top-k，并与 BM25 使用相同 query 比较。小语料
> 暂时不需要 pgvector，检索结果也还不是最终回答；后续才接入 Agent、生成、引用和评估。
