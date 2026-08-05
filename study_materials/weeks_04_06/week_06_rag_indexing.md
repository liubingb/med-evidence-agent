# 第 6 周：从公开资料到可检索证据

## 先读哪一篇

先读完整版的[用 3 条资料从零理解 RAG](full_course/week_06/00_rag_from_zero.md)。

那篇会用一个具体问题贯穿：

```text
EvidenceRecord
  -> 清洗
  -> EvidenceChunk
  -> JSONL 语料
  -> BM25
  -> embedding
  -> exact dense top-k
  -> BM25 / dense 对比
```

上图第一次出现的词在这里直接解释：

- `EvidenceRecord` 是一份完整公开来源的结构化记录；`EvidenceChunk` 是从记录正文切出的可检索小片段。
- `JSONL` 是“一行一个 JSON 对象”的文本文件格式，本项目用它保存可重建语料。
- `BM25` 按关键词出现、稀有程度和文档长度排序；`embedding` 把文本变成向量，用于语义相似度比较。
- `exact dense top-k` 表示把 query 向量与所有 chunk 向量逐一比较，再取分数最高的前 `k` 条。

本文件只负责复习，不再把 BGE-M3、pgvector、BM25 和一堆指标同时堆在第一遍学习里。

## 1. RAG 是什么

RAG 的完整流程：

```text
用户问题
  -> Retrieval：检索相关证据
  -> Augmented：把证据加入模型上下文
  -> Generation：模型基于证据生成回答
```

第 6 周重点是 Retrieval，不是让模型生成最终回答。

当前项目真实进度：

| 能力 | 状态 |
| --- | --- |
| PubMed -> `EvidenceRecord` | 已完成 |
| 确定性清洗与 `EvidenceChunk` | 已完成 |
| 可重建 JSONL 语料 | 已完成 |
| BM25 关键词检索 | 已完成 |
| embedding 合同与 exact dense | 当前任务 |
| hybrid / RRF | 后续 |
| 接入 Agent Loop | 后续 |
| pgvector / ANN | 数据规模证明需要后再考虑 |

## 2. 九个核心名词

| 名词 | 简单解释 |
| --- | --- |
| document | 一篇完整资料，本项目中是 `EvidenceRecord` |
| chunk | 从 document 切出的可检索片段，本项目中是 `EvidenceChunk` |
| corpus | 全部 chunk 的集合 |
| index | 为了快速找到相关 chunk 建立的数据结构 |
| query | 用户的检索问题 |
| embedding | 把文本映射成固定维度向量 |
| retriever | 根据 query 返回相关 chunk 的组件 |
| top-k | 排名前 k 的检索结果 |
| citation | 将结论关联回 `source_id` 和公开 URL |

## 3. 当前项目的数据流

```text
PubMed ESearch / EFetch
  -> EvidenceRecord
  -> clean_evidence_text()
  -> chunk_evidence_record()
  -> EvidenceChunk[]
  -> write_corpus_jsonl()
  -> data/corpus/pubmed_evidence.jsonl
  -> BM25Index
  -> BM25SearchHit
```

代码入口：

- `src/med_evidence_agent/models.py`
- `src/med_evidence_agent/corpus.py`
- `src/med_evidence_agent/bm25.py`
- `scripts/rebuild_corpus.py`
- `tests/test_corpus.py`

## 4. 为什么要清洗

清洗不是修改医学含义，而是消除不稳定表示：

```text
全角/半角差异
多个空格与换行
控制字符
Unicode 表示差异
```

项目使用：

```text
NFKC + 控制字符处理 + 空白折叠
```

相同输入每次得到相同结果，才能稳定生成 chunk ID 和相同 JSONL。

## 5. 为什么要 chunk

整篇资料直接检索通常太粗：

- 文档可能包含多个主题；
- 局部相关内容被其他内容稀释；
- 传给模型的上下文太长；
- 引用难以定位到具体片段。

chunk 太小也有问题：

- 丢失上下文；
- 否定、结论和限定条件可能分开；
- top-k 可能出现很多碎片。

`overlap` 保留边界上下文，但过大会产生重复。

## 6. EvidenceChunk 为什么字段很多

最关键的不是 `text`，而是“可追溯”：

```text
chunk_id
source_id
source_url
title
chunk_index
text
cleaning_version
chunking_version
max_chars
overlap_chars
```

检索返回 chunk 后，应用仍能知道：

- 它来自哪篇资料；
- 公开链接是什么；
- 使用哪一版清洗与切分规则；
- 相同语料是否可重新生成；
- 模型引用的来源是否真的被检索到。

## 7. BM25 做什么

BM25 是关键词检索基线。

它主要考虑：

- 查询词是否出现在 chunk；
- 查询词在 chunk 中出现几次；
- 一个词在整个语料中是否稀有；
- 长文档不能因为词多就天然占优。

适合：

- 疾病名；
- 药物名；
- PMID/NCT 编号；
- 缩写；
- 精确术语。

限制：query 和资料意思相近但用词不同时，可能匹配不到。

## 8. dense retrieval 做什么

dense retrieval 使用 embedding：

```text
document text -> document vector
query text    -> query vector
```

然后计算向量相似度。

它更有机会处理：

```text
physical activity blood sugar
```

和：

```text
structured exercise glycemic control
```

这种用词不同但语义相近的情况。

必须保证：

- document 与 query 使用同一模型；
- 模型版本一致；
- 向量维度一致；
- normalization 一致；
- NaN/Infinity 被拒绝。

## 9. 为什么先做 exact search

当前语料很小，可以让 query 与每一个 document vector 比较：

```text
query vector
  -> compare chunk 1
  -> compare chunk 2
  -> compare chunk 3
  -> sort
  -> top-k
```

这叫 exact search。

优点：

- 简单；
- 结果容易验证；
- 不牺牲召回；
- 是以后 pgvector/HNSW/IVFFlat 的正确性基线。

pgvector 是存储和检索方案，不是 RAG 本身，也不是第一个必须掌握的知识。

## 10. BM25 与 dense 如何比较

使用同一 query，分别输出：

| rank | BM25 | dense |
| ---: | --- | --- |
| 1 | chunk A | chunk A |
| 2 | chunk B | chunk C |
| 3 | chunk C | chunk B |

然后解释：

- 哪个命中了期望 `source_id`；
- 排名为什么不同；
- 是精确词优势还是语义优势；
- 是否出现同一来源的重复 chunk；
- 查询没有相关资料时是否仍返回高分结果。

注意：

```text
BM25 score != cosine similarity
```

不能直接把两个原始分数相加。

## 11. 检索结果还不是答案

检索只返回证据候选：

```json
{
  "source_id": "PMID-30553010",
  "chunk_id": "PMID-30553010:c0000:...",
  "text": "......",
  "rank": 1
}
```

后面还需要：

```text
检索结果
  -> tool observation
  -> 模型基于证据生成
  -> 来源验证
  -> answer / clarify / refuse
```

模型不能引用本轮检索结果之外的来源。

## 12. 正确学习顺序

1. 先画出 `EvidenceRecord -> EvidenceChunk -> JSONL`；
2. 阅读并运行 BM25 固定查询；
3. 手算两个二维向量的 cosine similarity；
4. 理解 embedding provider 合同；
5. 实现/阅读 exact dense top-k；
6. 用同一 query 比较 BM25 和 dense；
7. 再学习 hybrid、Agent 接入和检索评估；
8. 数据量和 P95 证明需要时，才研究 pgvector/ANN。

## 13. 本周思考

第 6 周只维护一份集中思考题。完成主课、进阶章节和实验后，统一进入
[第 6 周思考题与口述复盘](full_course/week_06/05_weekly_thinking_review.md)。

## 后续详细章节

1. [用 3 条资料从零理解 RAG](full_course/week_06/00_rag_from_zero.md)
2. [RAG 数据合同、版本与重建](full_course/week_06/01_rag_data_foundations.md)
3. [chunk、embedding 与相似度](full_course/week_06/02_chunk_embedding_similarity.md)
4. [pgvector、BM25 与检索评估进阶](full_course/week_06/03_pgvector_bm25_evaluation.md)
5. [完整实验与答案](full_course/week_06/04_labs_answers_review.md)
6. [本周统一思考题与口述复盘](full_course/week_06/05_weekly_thinking_review.md)
