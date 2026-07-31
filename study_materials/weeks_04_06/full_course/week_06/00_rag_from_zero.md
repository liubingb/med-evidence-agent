# 第 6 周主课：用 3 条资料从零理解 RAG

这篇是第 6 周的第一阅读入口。先把一条完整数据流走通，再去读 chunk 参数、embedding 数学、BM25 公式和
pgvector。

## 1. 先用一句话理解 RAG

RAG 是：

> 先从自己的可信资料中检索证据，再让模型依据检索到的证据回答。

全称是 Retrieval-Augmented Generation：

- Retrieval：检索；
- Augmented：把检索结果加入模型上下文；
- Generation：模型基于证据生成回答。

完整流程：

```text
用户问题
  -> 检索相关资料
  -> 得到带来源的证据片段
  -> 把问题和证据交给模型
  -> 模型生成带引用回答
```

当前项目还没有完成整条 RAG。真实状态是：

```text
[已完成] 公开 PubMed 资料
  -> [已完成] EvidenceRecord
  -> [已完成] 清洗与 EvidenceChunk
  -> [已完成] 可重建 JSONL 语料
  -> [已完成] BM25 关键词检索
  -> [当前任务] embedding 合同 + exact dense retrieval
  -> [后续] BM25 / dense 对比与 hybrid
  -> [后续] 接入 Agent Loop
  -> [后续] 基于证据生成与引用检查
```

所以本周首先学习“资料怎样变成可检索证据”，而不是直接研究模型怎样写答案。

## 2. 用图书馆类比

可以把 RAG 想成图书馆：

| RAG 概念 | 图书馆类比 |
| --- | --- |
| document / EvidenceRecord | 一本书 |
| chunk / EvidenceChunk | 书中的一页或一段 |
| corpus | 图书馆收藏的全部资料 |
| index | 检索目录 |
| query | 读者的问题 |
| retriever | 图书管理员 |
| top-k | 最相关的前 k 段资料 |
| generation | 根据找到的资料整理说明 |
| citation | 标出资料来自哪本书 |

没有索引时，模型像只凭记忆回答；有 RAG 后，应用先让“图书管理员”找到证据，再允许模型整理。

## 3. 为什么不能直接把整篇资料交给模型

假设有 10,000 篇论文：

- 全部放进 Prompt，长度和费用无法接受；
- 大量无关内容会干扰回答；
- 很难指出某个结论来自哪一段；
- 资料更新后无法稳定比较；
- 每次请求都重新传全部资料非常浪费。

因此先离线处理资料：

```text
读取
  -> 清洗
  -> 切成 chunk
  -> 建索引
```

查询时只取少量相关 chunk：

```text
问题
  -> 检索 top-3 / top-5
  -> 只把这些证据交给模型
```

## 4. 用 3 条模拟资料贯穿全过程

假设语料只有三条公开资料：

```text
资料 A
source_id: PMID-1001
title: Exercise and type 2 diabetes
abstract: Structured exercise may improve glycemic control and insulin sensitivity.

资料 B
source_id: PMID-1002
title: Salt reduction and hypertension
abstract: Reduced sodium intake may lower blood pressure in adults with hypertension.

资料 C
source_id: PMID-1003
title: Sleep duration and memory
abstract: Sleep duration is associated with memory performance in older adults.
```

用户问题：

```text
运动是否有助于 2 型糖尿病的血糖控制？
```

直觉上资料 A 相关，B 和 C 不相关。接下来看看应用怎样得出这个结果。

## 5. 第一步：统一成 EvidenceRecord

外部来源可能返回 XML、JSON 或不同字段。应用先统一成内部合同：

```python
EvidenceRecord(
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

为什么要统一？

- 后续 chunker 不需要理解 PubMed XML；
- BM25 和 dense retriever 使用同一种来源模型；
- 换数据源时不重写全部检索代码；
- 每条结果都能带回 `source_id` 和 URL；
- Pydantic 可以拒绝缺失或多余字段。

对应项目代码：

- `src/med_evidence_agent/models.py`
- `src/med_evidence_agent/pubmed_client.py`

## 6. 第二步：清洗文本

原始文本可能包含：

- 全角/半角差异；
- 多个空格和换行；
- 控制字符；
- Unicode 表示差异。

项目使用确定性规则：

```text
标题 + 摘要
  -> NFKC 规范化
  -> 控制字符替换
  -> 连续空白折叠
  -> 去掉首尾空白
```

例如：

```text
"Exercise　and   diabetes\n\nStructured exercise..."
```

变成：

```text
"Exercise and diabetes Structured exercise..."
```

“确定性”意味着相同输入每次得到完全相同输出。这样才能：

- 生成稳定 chunk ID；
- 重建相同 JSONL；
- 比较两次索引结果；
- 知道变化来自代码还是输入。

对应代码：

- `clean_evidence_text()`
- `TEXT_CLEANING_VERSION`
- `src/med_evidence_agent/corpus.py`

## 7. 第三步：切成 EvidenceChunk

如果一篇指南有 30,000 字，只生成一个检索单位会太粗。应用把文本切成较小片段：

```text
document
  -> chunk 0
  -> chunk 1
  -> chunk 2
```

项目中的 `EvidenceChunk` 不只保存文本，还保存来源：

```python
EvidenceChunk(
    chunk_id="PMID-1001:c0000:...",
    chunk_index=0,
    source_id="PMID-1001",
    source_url="https://pubmed.ncbi.nlm.nih.gov/1001/",
    title="Exercise and type 2 diabetes",
    text="Exercise and type 2 diabetes Structured exercise...",
    cleaning_version="nfkc-whitespace-v1",
    chunking_version="character-window-v1",
    max_chars=1200,
    overlap_chars=200,
)
```

### 为什么 chunk 还要保存 source ID？

因为检索返回的是 chunk，不是原始 document。没有 `source_id`，最终就无法：

- 显示论文来源；
- 验证模型引用；
- 合并同一篇资料的多个 chunk；
- 判断模型是否伪造来源。

### size 和 overlap

假设：

```text
max_chars = 10
overlap_chars = 3
```

文本可能切成：

```text
chunk 0: ABCDEFGHIJ
chunk 1: HIJKLMNOPQ
```

`HIJ` 是重叠部分，用来避免重要句子刚好在边界被截断。

代价：

- overlap 太小：边界上下文可能丢失；
- overlap 太大：重复内容增多，top-k 可能全是相邻 chunk；
- chunk 太大：多个主题混在一起；
- chunk 太小：证据缺少上下文。

对应代码：

- `EvidenceChunk`
- `ChunkingConfig`
- `chunk_evidence_record()`
- `build_corpus()`

## 8. 第四步：写成可重建语料

chunk 会写成 UTF-8 JSONL：

```text
一行 = 一个 EvidenceChunk JSON
```

示意：

```json
{"chunk_id":"PMID-1001:c0000:...","source_id":"PMID-1001","text":"Exercise ..."}
{"chunk_id":"PMID-1002:c0000:...","source_id":"PMID-1002","text":"Salt reduction ..."}
{"chunk_id":"PMID-1003:c0000:...","source_id":"PMID-1003","text":"Sleep duration ..."}
```

项目保证：

- 来源按稳定顺序处理；
- JSON key 排序；
- UTF-8 编码；
- 写临时文件后原子替换；
- 相同输入和参数生成相同字节；
- 读取时重新验证 Pydantic 合同和 chunk ID。

对应代码：

- `write_corpus_jsonl()`
- `read_corpus_jsonl()`
- `scripts/rebuild_corpus.py`
- `data/corpus/pubmed_evidence.jsonl`

到这里，我们已经有了“可检索的资料集合”，但还没有决定怎样搜索。

## 9. 第五步 A：BM25 关键词检索

BM25 先把 query 和 chunk 切成词。

查询：

```text
type 2 diabetes structured exercise
```

可能得到 tokens：

```python
["type", "2", "diabetes", "structured", "exercise"]
```

资料 A 包含多个相同词，B 和 C 基本不包含，因此 A 得分最高。

伪代码：

```python
index = BM25Index(chunks)
hits = index.search(
    "type 2 diabetes structured exercise",
    limit=3,
)
```

结果：

```text
rank 1 -> PMID-1001 -> score 3.42
```

BM25 适合：

- 精确疾病名；
- 药物名；
- 缩写；
- PMID/NCT 编号；
- 查询词与资料用词接近的场景。

BM25 的限制：

```text
query: physical activity blood sugar
document: structured exercise glycemic control
```

意思相近，但关键词不同，BM25 可能匹配较弱。

对应代码：

- `tokenize_for_bm25()`
- `BM25Index`
- `BM25SearchHit`
- `src/med_evidence_agent/bm25.py`

## 10. 第五步 B：dense 语义检索

dense retrieval 使用 embedding 把文本转换成向量：

```text
"structured exercise glycemic control"
  -> [0.91, 0.12, 0.33, ...]
```

query 也用同一个 embedding 模型：

```text
"physical activity blood sugar"
  -> [0.88, 0.16, 0.30, ...]
```

虽然文字不同，但语义相近时向量方向可能接近。

为了学习，可以先用二维假向量：

```text
query   = [1.0, 0.0]
资料 A  = [0.9, 0.1]
资料 B  = [0.1, 0.9]
资料 C  = [0.0, 1.0]
```

计算 cosine similarity：

```text
query 与 A ≈ 0.994
query 与 B ≈ 0.110
query 与 C = 0
```

因此资料 A 排第一。

### 为什么测试先用 Fake Embedding？

自动测试需要：

- 离线；
- 确定；
- 快速；
- 不下载大型模型；
- 不因模型升级改变结果。

所以先定义 embedding 合同，再用固定 Fake：

```python
class EmbeddingProvider(Protocol):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        ...

    def embed_query(self, text: str) -> list[float]:
        ...
```

索引逻辑只依赖这个合同，不依赖某个具体模型库。

真实模型 adapter 可以以后接入，但必须保持：

- 文档和 query 使用同一模型；
- 模型版本一致；
- 向量维度一致；
- normalization 规则一致；
- NaN/Infinity 被拒绝。

## 11. 什么是 exact dense retrieval

小语料不需要先上向量数据库。exact search 可以逐个比较：

```python
scores = []

for vector_record in vector_records:
    similarity = cosine_similarity(
        query_vector,
        vector_record.embedding,
    )
    scores.append((similarity, vector_record.chunk))

scores.sort(
    key=lambda item: (-item[0], item[1].chunk_id)
)

top_k = scores[:limit]
```

“exact”表示比较全部候选，不主动牺牲召回率。

优点：

- 逻辑容易验证；
- 排序容易复现；
- 适合当前 3 个 chunk 的小语料；
- 是未来 HNSW/IVFFlat 的正确性基线。

当前项目任务 `MVP-RAG-002` 正在做的就是：

```text
Embedding Provider 合同
  -> chunk 向量记录
  -> query 向量
  -> cosine similarity
  -> exact top-k
  -> 与 BM25 并排比较
```

本任务不需要先下载 BGE-M3，也不需要先安装 pgvector。

## 12. BM25 和 dense 的区别

| 对比 | BM25 | Dense retrieval |
| --- | --- | --- |
| 主要依据 | 词是否出现、词频、稀有度 | 向量语义相似度 |
| 精确编号 | 通常强 | 可能弱 |
| 同义改写 | 可能弱 | 通常更有机会 |
| 可解释性 | 能看到匹配词 | 向量维度不直观 |
| 当前项目状态 | 已实现 | 当前任务 |
| 分数 | BM25 score | cosine similarity/distance |

两个分数不是同一量纲，不能直接相加：

```python
# 错误示例
final_score = bm25_score + cosine_similarity
```

后续要做 hybrid，可以使用基于排名的 RRF，但必须先证明两路检索确实互补。

## 13. 什么是 top-k

`top-k` 表示返回排名最靠前的 k 个结果。

```text
top-1：只返回最相关的一条
top-3：返回前三条
top-5：返回前五条
```

它不是质量指标。

```text
系统返回了 5 条
```

不代表：

```text
这 5 条都相关
```

需要预先标记期望来源：

```json
{
  "query": "type 2 diabetes exercise",
  "relevant_source_ids": ["PMID-1001"]
}
```

然后检查：

- top-1 是否命中；
- top-3 是否命中；
- 第一条相关结果排第几；
- 是否被同一来源的重复 chunk 挤满；
- BM25 和 dense 为什么排序不同。

## 14. 检索还不是最终回答

检索结果可能是：

```json
{
  "chunk_id": "PMID-1001:c0000:...",
  "source_id": "PMID-1001",
  "text": "Structured exercise may improve glycemic control...",
  "score": 0.994
}
```

它只是证据候选，不是医学结论。

后续完整 RAG 才会：

```text
query
  -> retrieve chunks
  -> tool observation
  -> model reads evidence
  -> answer / clarify / refuse
  -> application verifies source IDs
```

模型不能引用检索结果中不存在的 `source_id`。证据不足时也不能为了输出答案而编造结论。

## 15. 当前项目文件怎样对应

```text
src/med_evidence_agent/models.py
  EvidenceRecord：统一公开资料

src/med_evidence_agent/corpus.py
  clean_evidence_text：确定性清洗
  EvidenceChunk：可检索片段合同
  chunk_evidence_record：一条资料切块
  build_corpus：多条资料构建语料
  write/read_corpus_jsonl：可重建存储

src/med_evidence_agent/bm25.py
  tokenize_for_bm25：固定 tokenizer
  BM25Index：关键词索引
  BM25SearchHit：带来源的结果

scripts/rebuild_corpus.py
  调用正式包能力重建语料并运行固定查询

tests/test_corpus.py
  清洗、切块、重建、损坏输入、资源边界和 BM25 测试
```

## 16. 正确学习顺序

不要按工具名学习，按数据流学习：

### 第一遍：只看流程

```text
EvidenceRecord
  -> clean
  -> EvidenceChunk
  -> JSONL
  -> BM25
  -> search hit
```

### 第二遍：补 dense

```text
EvidenceChunk.text
  -> embedding
  -> vector record
  -> query embedding
  -> cosine
  -> exact top-k
```

### 第三遍：比较

```text
same query
  -> BM25 results
  -> dense results
  -> explain ranking difference
```

### 第四遍：再看扩展

```text
hybrid / RRF
  -> retrieval service
  -> Agent tool
  -> generation
  -> citation evaluation
  -> pgvector / ANN
```

## 17. 暂时不要被这些词带偏

### BGE-M3

它是可选的真实 embedding 模型，不是理解 RAG 的前置条件。先把 provider 合同和 exact search 做对。

### pgvector

它是向量存储和检索方案，不等于 RAG。当前小语料用内存 exact search 更容易验证。

### LangChain

它是框架，不是 RAG 原理。当前项目不需要为了检索引入大型框架。

### HNSW / IVFFlat

它们是近似向量索引。只有 exact search 的延迟不满足要求时才需要，并且必须与 exact 结果比较召回率。

## 18. 学完本课应该能回答

1. RAG 中 Retrieval 和 Generation 分别做什么？
2. 为什么 document 要切成 chunk？
3. `EvidenceChunk` 为什么必须保存来源？
4. 为什么语料重建要确定性？
5. BM25 和 dense retrieval 的核心区别是什么？
6. 为什么文档和 query 必须使用同一个 embedding 模型？
7. 为什么当前项目先做 exact search，不先做 pgvector？
8. top-k 为什么不是质量指标？
9. 为什么 BM25 score 和 cosine similarity 不能直接相加？
10. 检索结果为什么还不能直接称为最终答案？

如果这 10 题能脱稿说明，再继续阅读本周其他章节。

