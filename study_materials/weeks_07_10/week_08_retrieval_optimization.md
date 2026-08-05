# 第 8 周：query rewrite、hybrid search、rerank 与指标

## 读到这里先懂这几个词

- **query rewrite（查询改写）**：把口语、缩写或不完整问题改成更适合检索的表达，但不能改变用户原意。
- **hybrid search（混合检索）**：组合 BM25 关键词检索和 dense 向量检索，同时利用精确词与语义匹配。
- **rerank（重排）**：对第一阶段找出的少量候选做更精细的二次排序；它找不回第一阶段完全漏掉的资料。
- **Hit@K / MRR**：Hit@K 看前 `k` 条是否出现期望来源；MRR 还会奖励第一个正确来源排得更靠前。
- **P95**：95% 请求不超过的延迟，用来防止平均速度正常却存在一批特别慢的请求。
- **消融实验**：一次只增加或移除一个主要策略，才能判断收益究竟来自哪项变化。

## 本周目标

在同一语料版本、同一查询集和同一过滤规则下，对以下策略做消融实验：

1. BM25 baseline；
2. dense baseline；
3. dense + query rewrite；
4. dense + BM25 + rank fusion；
5. hybrid 候选 + cross-encoder rerank。

本周目标不是把所有策略都合入主项目，而是只保留在 Hit@K/MRR 上有稳定收益且 P95 可接受的部分。

## 一、先固定实验条件

每次运行都记录：

```json
{
  "run_id": "retrieval-eval-...",
  "corpus_version": "rag-corpus-v1",
  "golden_version": "golden-v1",
  "chunking_version": "chunk-v1",
  "embedding_model": "BAAI/bge-m3",
  "retrieval_strategy": "hybrid_rrf_rerank",
  "top_k": 5,
  "candidate_k": 30,
  "rewrite_version": "rewrite-v1",
  "reranker_model": "explicit-model-and-revision",
  "code_revision": "git-sha"
}
```

白名单、许可和日期过滤必须对每条检索分支一致生效。不能让 dense 走过滤、BM25 却搜索整个语料。

## 二、query rewrite

### 1. 它解决什么

原始问题可能过短、含代词、口语化、缩写不明确，或中英文术语不一致。rewrite 的作用是生成更适合检索的查询表达，
不是先替用户回答问题。

可比较三种最小策略：

- 原查询直接检索；
- 规则化：去除无信息前缀、展开已批准的术语表；
- 模型改写：生成 1-3 个检索查询，但保留原查询一起参与。

### 2. 安全合同

改写结果只能改变检索表达，不能改变：

- 用户问题的核心意图；
- 来源白名单、许可、日期和内容类型规则；
- 医疗安全边界；
- 预期输出语言；
- “证据不足时拒答”的要求。

模型改写可能引入未经用户表达的药物、诊断或人群条件。因此需要保存原查询与改写查询的差异，并设置：

- 查询条数上限；
- 每条长度上限；
- 禁止生成 SQL/过滤表达式；
- 超时或非法输出时回退原查询；
- 改写版必须在 golden set 上证明收益。

Query2doc、HyDE 等论文说明 LLM 生成的扩展文本可改善某些检索任务，但生成文本不是证据，也可能带入模型记忆中的错误。
本项目先从短、可审计的 rewrite 开始，不把假想文档直接当作医学事实。

## 三、hybrid search

### 1. 为什么 dense 与 BM25 互补

- dense：擅长语义相近、措辞不同和跨语言表达；
- BM25：擅长药物名、试验编号、缩写、罕见术语和精确短语；
- 两者分数尺度不同，不能未经校准直接相加。

### 2. Reciprocal Rank Fusion（RRF）

RRF 使用名次而不是原始分数：

```text
rrf_score(document) = Σ 1 / (c + rank_i(document))
```

`rank_i` 是文档在第 i 条检索列表中的名次，`c` 是平滑常量。学习实验可以使用固定 `c`，但必须记录它并通过
golden set 比较，不把论文或库的默认值当成通用最佳值。

RRF 的优点是避免直接比较 cosine score 与 BM25 score；代价是丢失绝对分数信息。因此相关性阈值如果需要存在，
应在各自检索分支内校准，而不是拿融合分数冒充概率。

### 3. 去重与候选池

融合前要决定按 `chunk_id` 还是 `source_id` 去重：

- 按 chunk 去重可保留同一来源的不同局部证据；
- 按 source 限额可防止相邻 chunk 挤满 top-k。

建议记录 `candidate_k`、每来源最大 chunk 数和每条结果来自 dense/BM25 哪些分支。若 BM25 分支长期贡献为 0，
所谓 hybrid 可能实际上已经退化为 dense-only。

## 四、rerank

### 1. 两阶段检索

```text
全语料
  -> 低成本 BM25/dense 召回 candidate_k
  -> 合并、去重、来源过滤
  -> cross-encoder 对 query-document pair 逐个评分
  -> 返回最终 top-k
```

bi-encoder 可以预计算文档向量，适合全库召回；cross-encoder 同时读取 query 与 document，排序通常更精细，但计算量
更大。因此 reranker 只处理有限候选集。

### 2. 重要约束

- 先过滤再 rerank，reranker 不能看到禁止来源；
- 明确模型名、revision、最大长度、截断策略和 batch size；
- candidate_k 太小会使 reranker 无法找回已漏掉的文档；
- candidate_k 太大则增加 P95 和内存；
- 记录冷启动与热运行；
- 相同输入尽量使用确定性推理配置；
- reranker 分数主要用于相对排序，阈值必须在本数据上校准。

## 五、指标

### 1. Hit@K

若一个查询的 top-k 中至少包含一个人工标记的相关来源，则该查询命中：

```text
Hit@K = 命中的查询数 / 查询总数
```

本项目初期按 `source_id` 计算，比按相邻 chunk 计算更不容易虚高。需要同时保存每个 query 的布尔命中，不能只保存平均值。

### 2. MRR

对每个查询找到第一个相关结果的名次 `rank`：

```text
RR = 1 / rank
MRR = 所有查询 RR 的平均值
```

未命中时 RR 为 0。Hit@K 只关心前 k 是否出现，MRR 还奖励相关结果排得更靠前。

### 3. P95

P95 是 95% 请求不超过的延迟位置。报告必须说明：

- 样本量；
- 是否包含模型冷启动；
- 测量边界是仅检索、检索+rerank，还是端到端；
- 并发度与硬件；
- percentile 计算方法。

小样本 P95 很不稳定。先保存每次延迟的原始数值，再计算 P50/P95/max，不只保存一个聚合值。

### 4. 还应一起记录

- index/build time；
- 每查询候选数和最终结果数；
- rewrite/rerank 的 Token 或本地推理耗时；
- timeout/error rate；
- 过滤后不足 k 条的比例；
- 同一来源占据 top-k 的比例；
- 各检索分支对最终结果的贡献。

## 六、消融实验

建议表格：

| 策略 | Hit@1 | Hit@3 | Hit@5 | MRR@5 | P50 ms | P95 ms | 错误率 | 结论 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| BM25 |  |  |  |  |  |  |  | baseline |
| dense |  |  |  |  |  |  |  | baseline |
| dense + rewrite |  |  |  |  |  |  |  |  |
| hybrid RRF |  |  |  |  |  |  |  |  |
| hybrid + rerank |  |  |  |  |  |  |  |  |

一次只改变一个主要变量。若同时改变 chunk、embedding、rewrite、fusion 和 reranker，结果无法归因。

合入标准在实验前写下，例如：

- Hit@5 或 MRR 有明确、可重复改善；
- 不使关键查询类别明显退化；
- P95 增幅在预算内；
- timeout/error rate 不恶化；
- 非白名单结果仍为 0；
- 失败案例能解释，不只看平均值。

这些阈值应由项目实际 baseline 决定，不在预习阶段虚构数值。

## 七、失败分析

按查询类别切片，而不是只看总平均：

- 精确编号；
- 中英文同义表达；
- 缩写；
- 时间限制；
- 多条件问题；
- 无证据问题；
- 同一来源多个相邻 chunk；
- 易被 rewrite 改变意图的问题。

典型判断：

- BM25 命中、dense 漏掉：检查罕见术语、编号和 embedding；
- dense 命中、BM25 漏掉：检查同义词、跨语言和分词；
- 两者候选都有、最终排序差：检查 fusion 或 reranker；
- 两者都漏掉：先检查语料、标签和 chunk，不急着加模型；
- 质量提高但 P95 大幅恶化：缩小候选池或不合入 rerank。

## 八、本周验收标准

- 所有策略使用同一 corpus/golden/filter/chunk 版本；
- 原始查询始终保留，rewrite 失败可安全回退；
- dense 与 BM25 都在服务端应用同一来源规则；
- 记录 Hit@1/3/5、MRR、P50/P95、错误率和失败用例；
- rerank 只处理已允许的有限候选；
- 至少有一张完整消融表；
- 只合入有明确收益的策略；没有收益时保留 baseline 并记录“不迁入”。

## 常见坑

- 把模型生成的 rewrite 当作事实或证据；
- dense 与 BM25 使用不同语料快照；
- 直接相加两种不可比分数；
- rerank 全库，导致成本和延迟失控；
- candidate_k 小于有效召回所需范围；
- 只看 Hit@5，不看第一条结果位置和 P95；
- 用 5 个查询宣布算法提升；
- 在结果不佳时同时改五个参数。

## 自测题

1. query rewrite 为什么必须保留原查询作为 baseline/回退？
2. RRF 为什么能融合不同分数尺度的排序？
3. reranker 为什么不能找回候选池之外的文档？
4. Hit@5 相同的两个系统，MRR 为什么可能不同？
5. P95 报告为什么必须注明冷启动、测量边界和样本量？
6. 如果 hybrid 没有提升，首先应检查哪些数据和实现问题？

## 官方资料与原始论文

- [pgvector：Hybrid Search](https://github.com/pgvector/pgvector)
- [PostgreSQL：Full Text Search](https://www.postgresql.org/docs/current/textsearch.html)
- [BGE-M3 论文](https://arxiv.org/abs/2402.03216)
- [BGE Reranker 官方文档](https://bge-model.com/bge/bge_reranker.html)
- [Query2doc 论文](https://arxiv.org/abs/2303.07678)
- [HyDE 论文](https://aclanthology.org/2023.acl-long.99/)
- [Reciprocal Rank Fusion 原始论文](https://cormack.uwaterloo.ca/cormacksigir09-rrf.pdf)
- [BEIR 检索评估论文](https://arxiv.org/abs/2104.08663)
