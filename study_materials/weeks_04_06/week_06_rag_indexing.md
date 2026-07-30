# 第 6 周：RAG、BGE-M3、pgvector 与 BM25

## 本周目标

为 10 篇公开或明确授权的医学资料建立可重建的小型索引实验，理解从原始资料到 top-k 结果的完整过程；验证后再
扩到主项目的 20-50 篇资料。

本周只做到“检索”。不要急着让大模型基于检索结果生成医疗回答，也不提前实现第 7 周的引用过滤和证据不足拒答。

## 一、最小 RAG 检索链

```text
公开资料
  -> loader 读取并保留来源 metadata
  -> 清洗与 chunk
  -> embedding 模型生成向量
  -> index 保存文本、metadata 与向量
  -> query 使用同一模型向量化
  -> top-k 相似度检索
  -> 与 BM25 baseline 比较
```

RAG 不是“把文件丢进向量库”。每一步都有可验证的输入输出，任何一步不可重建都会让后续引用和评估失去依据。

## 二、数据合同与安全边界

建议每篇原始资料至少保存：

```json
{
  "source_id": "PMID-12345678",
  "title": "公开论文标题",
  "source_url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
  "publisher": "来源机构",
  "published_date": "2025-01-01",
  "retrieved_at": "2026-07-30T00:00:00Z",
  "license_or_terms": "已核验的许可或使用条款",
  "content_type": "abstract",
  "language": "en",
  "checksum": "原始内容摘要值"
}
```

每个 chunk 额外保存：

- `chunk_id`；
- `source_id`；
- `chunk_index`；
- `section`；
- `text`；
- `token_count` 或字符数；
- `embedding_model` 与版本；
- `chunking_version`。

注意：PubMed 可公开检索不等于所有摘要或全文都可任意再分发。实验必须查看来源条款；需要提交到 Git 的固定语料，
优先使用自行编写的模拟资料、明确开放许可的 PMC Open Access 内容，或只保存允许使用的最小字段。

## 三、chunk 必须懂

### 1. 为什么切分

整篇文档往往包含多个主题，直接生成一个向量会稀释局部信息；切得过碎又会丢掉上下文。chunk 是检索召回、
上下文完整度、索引大小和延迟之间的取舍。

### 2. 第一次实验从简单规则开始

对论文摘要或短指南片段：

1. 优先按标题、摘要、章节等结构边界切分；
2. 过长段落再按句子累积到目标长度；
3. 保留少量 overlap；
4. 不在单词或 Unicode 字符中间硬切；
5. 记录 chunking version，使索引可重建。

先比较两组参数即可，例如：

| 方案 | 目标长度 | overlap | 观察重点 |
| --- | --- | --- | --- |
| A | 300-500 字符 | 50 字符 | 精细局部召回 |
| B | 700-1000 字符 | 100 字符 | 上下文完整度 |

这些只是实验起点，不是医学文档的通用最佳值。用固定查询和人工相关性判断决定，而不是凭感觉挑一个数字。

## 四、BGE-M3 与 FlagEmbedding

BGE-M3 的“M3”强调：

- Multi-linguality：多语言；
- Multi-functionality：支持 dense、lexical 和 multi-vector 表示；
- Multi-granularity：支持不同粒度和较长输入。

第 6 周只先使用 dense embedding，避免一次混入三种检索机制。必须保证：

- 文档和 query 使用同一模型与同一归一化方式；
- 模型名、版本、向量维度进入索引 metadata；
- batch size 和 max length 有明确上限；
- 模型下载失败、输入为空和维度不匹配有稳定错误；
- 第一次运行记录下载与编码耗时，后续区分冷启动和热运行。

`use_fp16=True` 可能提速但会带来轻微精度变化；Apple Silicon、CPU 或不支持相应半精度的环境不要盲目开启。
先用小样本验证输出形状和相似度，再批量索引。

## 五、pgvector 必须懂

### 1. 表里不只保存向量

向量必须与原文和 metadata 同行或可稳定关联。最小逻辑结构：

```text
document_chunks
  chunk_id
  source_id
  chunk_index
  text
  metadata
  embedding
  embedding_model
  chunking_version
```

### 2. 距离函数必须与模型约定一致

pgvector 常用：

- `<->`：L2 distance；
- `<#>`：negative inner product；
- `<=>`：cosine distance。

距离越小越近；如果需要 cosine similarity，通常用 `1 - cosine distance`。不要在同一实验中混用不同距离，再拿分数
直接比较。

### 3. 10-50 篇资料先用 exact search

pgvector 默认 exact nearest-neighbor search，结果有完整 recall。HNSW 和 IVFFlat 是用部分 recall 换速度的近似索引：

- HNSW 查询的速度/召回取舍通常更好，但构建慢、占内存；
- IVFFlat 构建更快、内存更少，但需要已有数据用于训练，并依赖 lists/probes；
- 数据很小时顺序扫描往往更简单，甚至更快。

因此第 6 周先保存和 exact search，确认合同、维度、距离和结果正确；只有数据量和延迟数据证明有需要时才加近似索引。

## 六、BM25 baseline

BM25 是基于词项匹配的经典稀疏检索方法。它对药物名、试验编号、缩写和罕见医学术语等精确词项通常很重要。

学习时理解三个直觉：

- 查询词在文档中出现更有利；
- 稀有词比到处出现的词更有区分度；
- 文档长度和词频增长需要归一化/饱和，不能简单按出现次数无限加分。

baseline 的意义不是宣称 BM25 一定比向量检索差，而是建立一个低成本参照：

- dense 找到语义相近但措辞不同的内容；
- BM25 找到精确术语和编号；
- 两者失败类型不同，后续第 8 周才有依据研究 hybrid search 与 rerank。

小型实验可先使用内存 BM25 库；如果直接使用 PostgreSQL full-text search，要清楚它的 ranking 不是严格等同于
Okapi BM25。报告中必须准确写出实际算法。

## 七、top-k 与最小评估

`top-k` 是返回得分最高的 k 个 chunk，不代表这些结果一定相关。第 6 周至少准备 5-10 个固定查询，为每个查询
人工标记预期相关的 `source_id`，比较：

| query_id | 预期 source | dense top-5 | BM25 top-5 | 失败说明 |
| --- | --- | --- | --- | --- |
| q01 | PMID-DEMO-001 | 是否命中 | 是否命中 | 术语、切分、语言或模型问题 |

观察：

- Hit@1、Hit@3、Hit@5；
- 重复 chunk 是否挤占 top-k；
- 相关 chunk 是否缺少足够上下文；
- 中英文查询表现是否不同；
- 精确编号和同义表达分别由谁命中；
- 索引重建前后结果是否稳定。

第 8-9 周才会正式做 MRR 和 golden set；第 6 周先把固定查询、预期来源和失败原因保存下来。

## 八、loader / chunk / index / rebuild 职责

| 模块 | 输入 | 输出 | 关键保证 |
| --- | --- | --- | --- |
| loader | 来源清单或公开 API 响应 | 规范化 document | 来源、日期、许可和 checksum 可追踪 |
| chunk | document | 有序 chunks | 稳定 ID、无空块、边界可解释 |
| embed | chunks/query | 固定维度向量 | 同模型同版本、失败可重试 |
| index | chunks + vectors | 可查询存储 | 文本、metadata 与向量一致 |
| rebuild | manifest + 配置 | 新索引版本 | 幂等、可清理、可比较 |

不要让一个 `rag_demo.py` 同时承担所有职责。即使本周只做实验，也应让中间合同可以被测试。

## 九、最小实验步骤

1. 创建只含 10 篇公开/授权资料的 manifest；
2. 验证每条来源、日期、许可、语言和 checksum；
3. 实现确定性 chunk，并输出统计信息；
4. 用 BGE-M3 对 2 个短文本做 smoke test；
5. 批量生成 dense vectors，验证数量和维度；
6. 写入 pgvector，先做 exact cosine search；
7. 建立 BM25 baseline；
8. 对 5-10 个固定查询比较 top-1/3/5；
9. 删除索引后从 manifest 重建；
10. 完成第 6 周提炼评审，再决定哪些合同进入 `src/`。

## 十、验收标准

- 10 篇实验资料全部有来源、日期、许可/条款结论和 checksum；
- loader、chunk、index、rebuild 职责分开；
- 重建不会重复插入，也不会留下旧版本混合数据；
- 空文档、空 chunk、模型失败和向量维度错误可稳定处理；
- dense 与 BM25 使用同一组固定查询比较；
- top-k 返回 `source_id`、`chunk_id` 和分数；
- 不把真实患者资料、公司内部资料、私密账号数据或凭证写入语料和日志；
- 不根据检索结果直接提供诊断、个体化用药或治疗建议。

## 常见坑

- 把“能公开访问”误认为“可以任意复制和再分发”；
- 只存 embedding，不存原文来源与模型版本；
- 文档和 query 使用不同 embedding 模型；
- 一开始就调 HNSW 参数，却没有 exact baseline；
- 把 PostgreSQL full-text ranking 直接称作 BM25；
- 只看相似度分数，没有人工相关性标签；
- top-k 被同一篇文档的相邻 chunk 占满；
- 每次重建产生新 ID，导致评估无法比较；
- 在 10 篇资料上引入复杂 RAG 框架，掩盖基本数据合同。

## 自测题

1. chunk 太大和太小各会造成什么问题？
2. 为什么 embedding 模型版本必须进入索引 metadata？
3. cosine distance 与 cosine similarity 有什么关系？
4. 10-50 篇资料为什么先用 exact search？
5. BM25 对精确医学术语可能有什么优势？
6. “PostgreSQL full-text search”为什么不能自动写成“BM25”？
7. rebuild 如何证明幂等和可追踪？
8. 一条公开资料进入索引前必须核验哪些安全与许可字段？

## 官方资料与原始资料

- [BGE-M3 官方模型卡](https://huggingface.co/BAAI/bge-m3)
- [FlagEmbedding 官方仓库](https://github.com/FlagOpen/FlagEmbedding)
- [BGE-M3 论文](https://arxiv.org/abs/2402.03216)
- [pgvector 官方仓库与查询文档](https://github.com/pgvector/pgvector)
- [pgvector-python 官方仓库](https://github.com/pgvector/pgvector-python)
- [PostgreSQL：Full Text Search](https://www.postgresql.org/docs/current/textsearch.html)
- [BM25 原始综述：The Probabilistic Relevance Framework](https://www.nowpublishers.com/article/Details/INR-019)
- [NCBI 官方 API 入口](https://www.ncbi.nlm.nih.gov/home/develop/api/)
- [NCBI E-utilities 使用说明](https://www.ncbi.nlm.nih.gov/books/NBK25497/)

