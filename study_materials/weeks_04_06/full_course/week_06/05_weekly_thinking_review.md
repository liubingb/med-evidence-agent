# 第 6 周统一思考题与口述复盘

这份文件集中第 6 周所有概念思考题，其他章节不再各放一组零散问题。

## 怎么使用

1. 先读完 `00` 到 `03`，并完成 `04` 的实验；
2. 第一遍只看题目，尽量用自己的话回答；
3. 回答至少包含“结论、原因、当前项目怎么做”三部分；
4. 再对照后半部分的参考答案和原文位置；
5. 不要求背术语，要求能用一条 `EvidenceRecord` 讲完整链路。

## 一、基础链路

1. RAG 中 Retrieval、Augmentation 和 Generation 分别做什么？当前项目做到哪一步？
2. 为什么 document 需要切成 chunk？`EvidenceChunk` 为什么不能只是字符串？
3. 为什么语料构建必须确定性？哪些输入变化应该造成 chunk ID 变化？
4. BM25 和 dense retrieval 的核心区别是什么？各举一个更擅长的查询。
5. 检索得到 top-k 后，为什么还不能把结果直接称为最终答案？

## 二、来源、许可与重建

6. URL 和 checksum 分别能说明什么，又分别不能证明什么？
7. 为什么许可或使用条款必须在 chunk 和 embedding 前成为硬门禁？
8. 同一个 source 只修改一个字符，是否要求所有 chunk ID 都变化？当前项目的答案是什么？
9. rebuild 为什么要先构建并验证新版本，再切换 active index？
10. 为什么内部使用 `EvidenceRecord`，而不让 chunker 直接依赖 PubMed XML/JSON？

## 三、embedding 与检索评估

11. embedding 模型支持长输入，为什么仍然需要 chunk？
12. 两个向量维度相同，为什么不一定可以比较？cosine distance `0.1` 和 `0.7` 哪个更相似？
13. 为什么 document 和 query 必须使用同一个 embedding 模型、revision 和预处理规则？
14. 为什么 BM25 score 和 cosine similarity 不能直接相加？如果以后要融合，可以采用什么思路？
15. `top_k=5` 为什么不是质量指标？两个系统 Hit@5 相同时，还可能有哪些差异？

## 四、工程取舍

16. overlap 为什么既能保留上下文，也可能降低 top-k 的来源多样性？
17. embedding cache key 为什么必须包含模型 revision 和预处理版本？
18. 为什么当前小语料先做 exact search，而不是直接使用 pgvector/HNSW？
19. approximate search 为什么必须和 exact baseline 比较 recall？
20. metadata filtering 为什么可能让 ANN 最终返回少于 k 条？

---

# 参考答案

## 1. RAG 三个阶段和当前边界

- Retrieval：从语料中找到相关 `EvidenceChunk`；
- Augmentation：把允许使用的检索结果组织进模型上下文；
- Generation：模型基于给定证据生成回答。

当前项目已经完成语料、JSONL 和 BM25，当前任务是 embedding 合同与本地 exact dense。还不能宣称完成了整条 RAG。

原文：[主课第 1-3 节](00_rag_from_zero.md)。

## 2. chunk 与 EvidenceChunk

整篇 document 可能同时包含多个主题，直接检索会稀释局部相关性；切得太碎又会丢失上下文。`EvidenceChunk.text`
保存片段，其他字段保存 `source_id`、URL、顺序、清洗/切分版本和窗口参数，保证结果可追溯、可重建。

原文：[主课第 7 节](00_rag_from_zero.md)。

## 3. 确定性与 chunk ID

相同输入和配置应生成相同清洗文本、chunk 顺序、ID 和 JSONL，否则无法区分“数据变化”和“程序随机变化”。当前项目的
ID 身份包含版本、窗口参数、`source_id`、`chunk_index` 和当前 chunk 文本；这些身份输入真正变化时，ID 才应变化。

原文：[数据合同第 6、9 节](01_rag_data_foundations.md)。

## 4. BM25 与 dense

BM25 依赖词面匹配，擅长 PMID、药名、缩写等精确表达；dense 用向量表达语义，可能找出“blood sugar”和
“glycemic control”这类用词不同但含义相近的内容。两者是互补 baseline，不存在脱离查询集的绝对胜负。

原文：[主课第 9-12 节](00_rag_from_zero.md)。

## 5. 检索结果不是答案

top-k 只是相关证据候选。后续仍要执行来源过滤、证据组织、生成、引用验证、证据不足处理和医疗安全边界；相似度高也不
证明内容真实、最新或足以支持结论。

原文：[主课第 14 节](00_rag_from_zero.md)。

## 6. URL 与 checksum

URL 是“去哪里定位和人工核验来源”；checksum 是“按同一规范计算的字节是否一致”。URL 不冻结内容版本，checksum
也不证明来源身份、内容真实性或许可。checksum 还必须写清计算范围，例如原始 XML 或规范化后的标题与摘要。

原文：[数据合同第 3 节](01_rag_data_foundations.md)。

## 7. 为什么许可先于 embedding

embedding 是对原文的处理，并会产生向量、缓存和索引等派生数据。先生成后核验会扩大需要清理的数据、浪费计算资源，
还可能让不允许使用的来源进入检索结果。正确门禁是：许可/条款核验通过，才允许 chunk 和 embedding。

原文：[数据合同第 4 节](01_rag_data_foundations.md)。

## 8. 修改一个字符时哪些 ID 变化

不要求所有 chunk ID 一定变化，答案取决于 ID 公式和切分边界：包含修改字符的 chunk 必须变化；如果边界移动，后续受
影响的 chunk 也会变化；文本、顺序和参数都未变化的 chunk 可以保留 ID。当前项目使用 chunk 局部文本参与身份计算，
而不是强制把整篇 source checksum 放入每个 chunk ID。

原文：[数据合同第 6 节](01_rag_data_foundations.md)。

## 9. 先构建再切换

在线查询必须始终看到一个完整、已验收的索引。新版本先在独立空间构建并执行数量、维度和 smoke 检查；失败时旧版本仍
可用，全部通过后才原子切换 active pointer/alias，避免用户读到半成品。

原文：[数据合同第 8 节](01_rag_data_foundations.md)。

## 10. 为什么使用内部模型

`EvidenceRecord` 把 PubMed XML/JSON 转成稳定合同，使 chunker 不依赖外部响应细节；将来接入其他公开来源时也能复用
相同的语料逻辑。内部模型还提供统一校验，并允许测试使用短小、安全的 fixture。

原文：[数据合同第 5 节](01_rag_data_foundations.md)。

## 11. 长输入模型仍需要 chunk

“模型能接收”不等于“整篇作为一个检索单位效果最好”。整篇向量会混合多个主题，降低局部召回和引用粒度，还会增加
编码成本；chunk 是召回、上下文完整度、成本和可追溯粒度之间的取舍。

原文：[chunk 与 embedding 第 2-3 节](02_chunk_embedding_similarity.md)。

## 12. 向量维度与 cosine distance

维度相同只表示数组长度相同，不表示来自同一向量空间。不同模型或预处理产生的坐标没有共同语义，不能直接比较。在
pgvector 的 cosine distance 语义中距离越小越相似，所以 `0.1` 比 `0.7` 更相似。

原文：[chunk 与 embedding 第 8-9 节](02_chunk_embedding_similarity.md)。

## 13. document/query 必须共享 embedding 配置

检索比较的是 query 与 document 在同一表示空间里的距离。模型、revision、预处理或归一化任一不一致，都可能造成空间
或分数语义漂移；维度碰巧相同也不能补救。

原文：[chunk 与 embedding 第 7、10 节](02_chunk_embedding_similarity.md)。

## 14. 为什么不能直接相加两种分数

BM25 score 和 cosine similarity 的量纲、范围和分布不同，直接相加会让某一种分数仅因数值范围更大而主导排序。后续
可以先校准/归一化，或使用 Reciprocal Rank Fusion 按名次融合；当前阶段先并排比较，不提前混合变量。

原文：[主课第 12 节](00_rag_from_zero.md)。

## 15. top-k、Hit@5 与质量

`top_k=5` 只是请求返回数量。Hit@5 只表示前五名是否至少命中一个相关项；即使 Hit@5 相同，两个系统仍可能在首个相关
结果名次、噪声、重复 chunk、来源多样性、无答案查询、延迟和资源消耗方面不同，还需结合 MRR、失败分类等观察。

原文：[pgvector/BM25/评估第 11-16 节](03_pgvector_bm25_evaluation.md)。

## 16. overlap 的两面性

overlap 能让跨边界的句子保留上下文，但相邻 chunk 会包含大量相同文本。它们可能同时占据 top-k，使结果看起来有多个
命中，实际却来自同一 source 的重复区域，因此需要观察 source 分布和重复率。

原文：[chunk 与 embedding 第 3、14 节](02_chunk_embedding_similarity.md)。

## 17. embedding cache key

相同文本经过不同模型 revision、清洗或归一化可能得到不同向量。cache key 如果只有文本 hash，模型升级后会错误复用旧
向量，因此至少包含文本 checksum、模型/revision、预处理版本和归一化设置。

原文：[chunk 与 embedding 第 13 节](02_chunk_embedding_similarity.md)。

## 18. 当前为什么先 exact

小语料可以逐个计算相似度，exact 简单、确定且不牺牲召回，最适合验证 embedding、距离、排序、tie-break 和错误边界。
pgvector 是存储方案，HNSW 是近似索引；只有规模、内存或 P95 数据证明需要时才值得增加这些复杂度。

原文：[主课第 10、17 节](00_rag_from_zero.md)。

## 19. ANN 必须对比 exact recall

ANN 用可能漏掉真实近邻来换速度。没有同一语料和 query 上的 exact top-k，就不知道它漏了多少、参数调整是否改善，
也无法区分问题来自 embedding 还是近似索引。

原文：[pgvector/BM25/评估第 4-7 节](03_pgvector_bm25_evaluation.md)。

## 20. 过滤后可能少于 k

如果 ANN 先取少量候选，再在外层按许可、来源或日期过滤，候选可能被大量删除，最终不足 k。正确方案取决于存储能力：
尽量在检索阶段应用过滤，或扩大候选池并测量过滤后的 recall 与延迟。

原文：[pgvector/BM25/评估第 8 节](03_pgvector_bm25_evaluation.md)。

## 60 秒口述模板

> 当前 RAG 学习从数据流开始：公开资料统一成 `EvidenceRecord`，经过版本化确定性清洗与切分得到
> `EvidenceChunk`，再写成可重建 JSONL。BM25 已提供关键词 baseline；下一步通过统一 embedding provider 把
> document 和 query 映射到同一向量空间，用 cosine 做本地 exact top-k，并与 BM25 使用相同 query 比较。小语料
> 暂时不需要 pgvector，检索结果也还不是最终回答；后续才接入 Agent、生成、引用和评估。

## 掌握标准

- 能在 60 秒内说清当前链路、已完成项和下一步；
- 20 题至少 16 题能先给出正确结论，再解释原因；
- 不把 checksum 当许可证明，不把 top-k 当质量，不把检索结果当最终回答；
- 能说清为什么当前选择 BM25 baseline、Fake embedding 和 exact dense。
