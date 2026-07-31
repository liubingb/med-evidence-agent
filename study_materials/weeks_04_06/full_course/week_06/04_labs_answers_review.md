# 第 6 周完整实验、答案与口述复盘

## 实验总目标

使用 10 篇公开、明确授权或自行编写的模拟资料，建立可重建的 dense + BM25 检索对比。实验不调用大模型生成答案。

## Lab 1：建立安全 manifest

为 10 篇资料填写：

- source ID；
- URL；
- 标题；
- 日期；
- 语言；
- 内容类型；
- 许可/条款核验；
- checksum；
- 是否允许索引。

### 验收

- `source_id` 唯一；
- 未核验许可的资料不进入后续步骤；
- 文本为空时失败；
- checksum 格式稳定；
- manifest 不含患者或公司资料。

## Lab 2：document 模型

用 Pydantic 建立明确模型并测试：

- 正常英文摘要；
- 正常中文模拟资料；
- 缺少 source ID；
- 非法 URL；
- 空 text；
- 多余字段；
- 未核验许可。

### 关键答案

`extra="forbid"` 可以让上游 schema 漂移显式暴露；空白 text 应在模型或 loader 验证中拒绝；“许可未知”不是 warning
后继续，而是阻止索引。

## Lab 3：确定性 chunk

实现 baseline：

- 参数校验；
- 空块过滤；
- 稳定顺序；
- chunk ID；
- 字符和 token 统计。

比较：

| 配置 | size | overlap |
| --- | ---: | ---: |
| A | 400 | 50 |
| B | 800 | 100 |

### 验收

- 相同输入重复运行 chunk ID 相同；
- chunk 不为空；
- 能从 chunk 找回 source；
- overlap 不导致无限循环；
- 最后一个短 chunk 不丢失；
- 参数 `overlap >= size` 立即失败。

## Lab 4：BGE-M3 smoke

只对三到五段自写文本：

1. 两段糖尿病运动同义表达；
2. 一段天文学无关文本；
3. 一个中英文对应概念；
4. 一个空字符串错误。

### 验收

- 向量数量与文本数量一致；
- 维度固定；
- 值全部 finite；
- 相似语句得分高于无关语句；
- 空文本在编码前拒绝；
- 记录模型 revision、dtype、device 和耗时。

## Lab 5：数据库 schema

使用 pgvector container 或本地 PostgreSQL：

- 创建 extension；
- 建表；
- 设置 `(index_version, chunk_id)` 主键；
- 插入少量固定向量；
- 测试维度错误；
- 测试重复 ID。

### 验收

数据库约束能阻止重复和维度不一致，不只依赖应用代码。

## Lab 6：手算 cosine

向量：

```text
a = [1, 0]
b = [1, 1]
c = [-1, 0]
```

### 答案

```text
cos(a, b) = 1 / sqrt(2) ≈ 0.707
cos(a, c) = -1
distance(a, b) ≈ 0.293
distance(a, c) = 2
```

所以 b 比 c 更接近 a。用 SQL 查询验证排序一致。

## Lab 7：exact top-k

为每个 query：

- 使用与文档相同的 embedding 配置；
- exact cosine search；
- 返回 chunk ID、source ID、distance；
- k 分别为 1、3、5；
- 检查同一 source 的相邻 chunk 占比。

### 验收

结果按 distance 升序；k 超过候选数时安全返回全部候选；不同 index version 不混合。

## Lab 8：BM25 baseline

先确定 tokenizer，再建立 BM25：

- 英文单词/词干规则写清；
- 中文采用什么分词写清；
- 参数 `k1`、`b` 记录；
- 文档长度单位一致；
- 返回 source/chunk ID 和 BM25 score。

### 验收

精确试验编号查询能命中包含该编号的资料；停用词不会主导排名；报告准确写“BM25”或实际使用的 full-text 算法。

## Lab 9：10 个固定 query

至少包括：

- 2 个同义改写；
- 2 个精确术语/编号；
- 2 个中英文对应查询；
- 2 个容易混淆的相近主题；
- 1 个没有相关资料；
- 1 个只与某个局部 chunk 相关。

在运行系统前标记 relevant source IDs。

## Lab 10：评估表

```text
query_id
query_type
relevant_sources
dense_top_5
bm25_top_5
dense_hit_1/3/5
bm25_hit_1/3/5
first_relevant_rank
latency_ms
failure_reason
```

### 验收

- 计算 Hit@1/3/5；
- 可选计算 MRR；
- 无相关资料 query 不被当作普通未命中统计，单独看误召回；
- 记录至少三个具体失败原因；
- 不根据结果事后修改相关性标签。

## Lab 11：rebuild

流程：

1. 构建 version A；
2. 保存统计与固定查询结果；
3. 对相同输入再次构建；
4. 验证无重复、ID 稳定；
5. 修改一个源文档形成 version B；
6. 验证版本隔离；
7. 故意让 B 中途失败；
8. 确认 A 仍可查询。

### 验收

“失败不破坏旧索引”是 rebuild 最重要的可靠性证据。

## Lab 12：错误注入

覆盖：

- loader timeout；
- 429；
- source schema 改变；
- 空文档；
- 未知许可；
- embedding 下载失败；
- 向量含 NaN；
- 维度不匹配；
- 数据库连接失败；
- 重建中断。

每类错误写：

- 稳定错误类型；
- 是否重试；
- 最大重试次数；
- 安全日志字段；
- 是否允许旧索引继续服务。

## 关键概念答案

### URL 与 checksum

URL 表示来源位置，checksum 表示本次读取内容的字节身份。两者都不证明许可或科学真实性。

### 为什么许可要在 embedding 前检查？

embedding 也是对内容的处理和派生产物。先计算再发现不允许使用，会浪费资源并可能已经把未经授权数据写进 cache。

### 修改一个字符后哪些 chunk ID 变化？

理想上只有内容实际变化的 chunk 及依赖文档 checksum 的 ID 变化。若 chunk ID 使用整篇 checksum，所有 chunk 都会
变化，简单但 diff 粒度粗；若使用 chunk text checksum，可只变相关 chunk。两种都可以，但必须明确、稳定并能识别
文档版本。

### 为什么构建新版本再切换？

避免半构建状态污染在线查询；验证失败时继续使用旧版本；切换动作小且可回滚。

### 为什么不用外部原始响应作为内部模型？

上游字段会变化且来源间不同。内部模型隔离变化，为 chunk/index 提供稳定合同，并能集中执行安全与许可校验。

### 为什么 exact 是 ANN 的基准？

ANN 主动牺牲部分 recall 换速度。没有 exact 结果就无法量化牺牲了多少，也无法区分模型召回不足和索引近似损失。

### Hit@5 一样还可能有哪些差异？

相关结果排名、召回的相关来源数量、无关结果数量、同源重复、延迟和语言/查询类型失败分布都可能不同。

## 常见排错

### 所有 cosine 分数很接近

检查：

- 文档/query 是否同模型；
- 是否错误重复使用同一个向量；
- 输入是否被截断为空或只剩模板标题；
- normalization 与 distance 是否一致；
- embedding 维度和 dtype；
- chunk 是否高度重复。

### BM25 对中文几乎无效

检查 tokenizer。按空格分词会把整句中文当一个 token；需要明确中文分词或使用适合的词法方案。

### top-5 全是同一篇文档

检查 overlap 和 chunk 大小；报告同源比例；可在查询后限制每个 source 的候选数，但要同时评估是否损失相关上下文。

### 加 HNSW 后结果变少

检查候选搜索参数、metadata 过滤、NULL/零向量、查询是否正确使用距离 `ORDER BY ... LIMIT`，并与 exact 查询比较。

### 重建后结果漂移

检查模型 revision、依赖版本、chunking version、输入 checksum、浮点 dtype、数据库排序 tie-breaker。相同 distance 时应
增加稳定次排序，例如 chunk ID。

## 技术复盘题

### 1. 你如何设计一个可重建的 RAG 索引？

> 我从 source manifest 开始，记录来源、日期、许可和 checksum；统一成内部 document 模型；用版本化确定性规则
> 生成稳定 chunk ID；embedding 记录模型 revision、预处理和维度；数据写入带 index version 的新空间，通过数量、
> 维度和固定查询验证后再切换。相同输入重建不产生重复，失败时旧版本继续可用。

### 2. chunk 大小怎么选？

> 不凭经验定一个万能值。我先按文档结构切分，再比较两组 size/overlap，用固定查询看 Hit@k、同源重复、上下文完整度、
> chunk 数和延迟。太大稀释局部语义，太小丢上下文，overlap 过大又会挤占 top-k。

### 3. 为什么同时保留 BM25？

> dense 擅长语义改写和跨语言相似，BM25 对精确编号、罕见术语和原词匹配有优势。保留独立 baseline 能暴露两类
> 失败，也为后续 hybrid/rerank 提供有数据的决策依据，而不是默认向量检索一定更好。

### 4. HNSW 和 IVFFlat 怎么选？

> 先看 exact 是否已满足规模和 P95。HNSW 通常有较好的速度/recall 取舍但构建慢、内存高；IVFFlat 更轻但需要训练
> 数据且对 lists/probes 敏感。任何 ANN 都要用 exact 结果测 recall，过滤场景还要检查候选被过滤后是否不足。

### 5. 如何评估检索？

> 我先在看结果前建立固定 query 和人工 relevant source 标签，比较 Hit@1/3/5、首个相关排名、同源重复和延迟，并按
> 同义改写、精确术语、跨语言等查询类型分析。无相关资料的 query 单独观察误召回。第 6 周以小集失败分析为主，后续
> 再扩大 golden set 和 CI 阈值。

### 6. 医学资料有什么额外边界？

> 可公开访问不等于允许复制。我在 manifest 记录许可/条款，未知许可不处理；只使用公开、授权或自写模拟资料；不接入
> 患者或公司数据；每个 chunk 可追溯来源。检索结果本身不构成诊断或治疗建议，后续生成还必须做引用和安全拒答。

## 90 秒本周总结

> 第 6 周先把 RAG 拆成可验证的数据和检索链。manifest 记录来源、许可与 checksum，loader 转成稳定 document
> 合同，chunk 使用版本化规则和稳定 ID。BGE-M3 先只用 dense，文档和 query 固定同一模型 revision、预处理和距离。
> pgvector 在小数据上先 exact cosine search，HNSW/IVFFlat 只有在规模和 P95 证明需要时加入，并以 exact 测 recall。
> 同时保留真正的 BM25 baseline，使用预先标注的固定 query 比较 Hit@1/3/5、排名、延迟和失败类型。索引在新版本
> 构建验证后切换，失败不影响旧版本；所有资料都遵守公开许可和医疗安全边界。
