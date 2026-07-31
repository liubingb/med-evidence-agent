# 第 6 周进阶：RAG 数据合同、版本与重建

> 前置阅读：[用 3 条资料从零理解 RAG](00_rag_from_zero.md)。
>
> 本章深入解释 manifest、许可、checksum、稳定 ID 和版本切换。示例中的 `SourceDocument`、数据库索引版本和原子切换
> 是通用设计知识；当前项目正式合同以 `EvidenceRecord`、`EvidenceChunk` 和 JSONL 语料为准。

## 1. RAG 到底解决什么问题

大模型参数里可能有知识，但你很难保证：

- 知识是否最新；
- 回答来自哪份资料；
- 某个细节是否被模型编造；
- 哪些来源被允许使用；
- 相同问题下次还能否复现依据。

Retrieval-Augmented Generation 把外部资料检索加入回答过程：

```text
用户问题
  -> 检索相关资料
  -> 把有限证据交给模型
  -> 基于证据生成
  -> 输出引用或证据不足
```

当前阶段先学习前半段：

```text
资料 -> 规范化 -> chunk -> embedding/index -> query -> top-k
```

暂时不做 generation。检索都无法证明正确时，生成只会把错误包装成流畅答案。

## 2. 两条数据流

### 离线索引流

```text
source manifest
  -> fetch/load
  -> validate license and metadata
  -> normalize document
  -> chunk
  -> embed
  -> write index
  -> publish index version
```

### 在线查询流

```text
query
  -> validate
  -> embed / tokenize
  -> retrieve top-k
  -> deduplicate
  -> return chunks + source metadata + scores
```

这两条流必须共享：

- embedding model；
- normalization 规则；
- distance/score 语义；
- metadata schema；
- index version。

文档用模型 A、query 用模型 B，向量维度即使相同也不在同一表示空间，结果没有意义。

## 3. source manifest 是根

manifest 是“这次索引允许使用哪些资料”的声明，不是随手保存的 URL 列表。

建议字段：

```json
{
  "source_id": "PMID-12345678",
  "source_url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
  "content_type": "abstract",
  "title": "Example title",
  "publisher": "Example journal",
  "published_date": "2025-01-01",
  "retrieved_at": "2026-07-30T08:00:00Z",
  "language": "en",
  "license_or_terms": "reviewed: metadata/abstract use only",
  "checksum": "sha256:...",
  "allowed_for_index": true
}
```

### 为什么需要 checksum

URL 不变，内容可能变化。checksum 可以回答：

- 这次索引使用的是哪一版正文？
- 重建时输入是否一致？
- 来源内容更新后是否应该创建新索引版本？
- 测试 fixture 是否被意外修改？

checksum 不是许可证明，也不是内容真实性证明，它只证明字节是否一致。

### URL 和 checksum 不是一回事

| 字段 | 能说明什么 | 不能说明什么 |
| --- | --- | --- |
| URL | 去哪里找到并人工核验来源 | 该地址的内容从未变化、内容真实、允许索引 |
| checksum | 按同一规范得到的输入字节是否一致 | 来源是谁、内容是否正确、是否拥有使用许可 |

因此，同一个 URL 在两次抓取中可能产生不同 checksum；两个不同 URL 也可能提供字节完全相同的内容。checksum 的比较
必须同时写清计算范围，例如“原始 XML”或“规范化后的标题 + 摘要”。

## 4. 公开访问不等于开放许可

医学资料常见层次：

- 只公开元数据；
- 公开摘要但受版权保护；
- 全文可阅读但限制再分发；
- 明确开放许可；
- PMC Open Access 子集；
- 公共领域或自行编写模拟资料。

所以 loader 不能只有 `url` 和 `text`。必须记录许可/条款核验结论，不能因为浏览器能打开就把全文提交进 Git。

### 为什么必须在 embedding 前校验许可

embedding 不是把许可问题消除掉，而是对原文进行处理并生成需要继续保存、备份和检索的派生数据。如果来源不允许进入
索引，却已经完成 embedding：

- 已经处理了不应处理的内容；
- 向量、chunk、缓存和索引都需要追踪删除；
- 白白消耗模型调用、CPU/GPU 和存储；
- 后续检索可能在过滤遗漏时返回不允许使用的来源。

所以正确边界是 `license/terms -> allowed_for_index -> chunk -> embedding`。许可不明时停止入库并等待人工核验。

第 6 周最安全的实验选择：

1. 自行编写的 10 篇模拟公开证据摘要；
2. 明确开放许可且记录许可的内容；
3. 只在本地读取允许使用的公开摘要，不把大段正文提交；
4. 保存来源 ID、标题和链接，测试使用短小自写 fixture。

## 5. 规范化 document 模型

外部来源格式各异，先转成内部模型：

```python
class SourceDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str
    title: str
    text: str
    source_url: HttpUrl
    published_date: date | None
    language: str
    license_or_terms: str
    checksum: str
```

价值：

- loader 只负责来源格式到内部合同；
- chunker 不需要知道 PubMed XML 或 JSON；
- 测试可以用安全 `SourceDocument` fixture；
- 后续换来源不必重写索引层。

## 6. 稳定 ID

### 错误做法

每次运行：

```python
chunk_id = str(uuid4())
```

相同资料重建后全部 ID 变化，评估、引用和 diff 无法比较。

### 稳定思路

chunk ID 没有唯一通用公式，关键是公式必须明确、确定，并能区分真正不同的 chunk。

当前项目使用的思路接近：

```text
语料 schema 版本
  + 清洗版本
  + 切分版本和窗口参数
source_id
  + chunk index
  + 当前 chunk 文本
  -> stable chunk ID
```

例如对组合字符串做 SHA-256。不要只用 `chunk_index`，因为内容或切分规则变化后同一 index 可能指向不同文本。

因此，同一 source 只修改一个字符时，**不要求所有 chunk ID 一定变化**：

- 包含修改字符的 chunk 必须变化；
- 如果修改造成切分边界移动，后续受影响的 chunk 也会变化；
- 文本、顺序和参数完全没变的 chunk 可以保留原 ID。

另一种设计是把整篇 source checksum 放入每个 chunk ID，这会让正文改一个字符时所有 chunk ID 都变化。它也能工作，
但 diff 更嘈杂、无法复用未变化的 chunk。整批语料是否变化应主要由 manifest/index version 表达，而不是强迫所有局部
chunk ID 一起变化。

## 7. 索引版本

一个索引版本至少对应：

```json
{
  "index_version": "2026-07-30-bge-m3-chunk-v1",
  "manifest_checksum": "sha256:...",
  "embedding_model": "BAAI/bge-m3",
  "embedding_revision": "reviewed revision",
  "chunking_version": "v1",
  "distance_metric": "cosine",
  "created_at": "2026-07-30T08:30:00Z"
}
```

为什么不只写模型名？远程模型仓库的同一 branch 可能更新。严格复现需要记录已审核 revision/commit；预习阶段先理解，
正式实验时再锁定。

## 8. rebuild 的语义

rebuild 不是“再跑一遍 insert”。理想过程：

1. 读取 manifest；
2. 验证所有来源和配置；
3. 在新版本空间构建；
4. 检查文档数、chunk 数、维度和查询 smoke；
5. 原子切换 active index；
6. 失败时旧版本仍可用；
7. 按策略清理旧版本。

小实验可以用临时表或新 `index_version` 字段模拟，不需要提前做复杂发布系统。

“先构建再切换”的核心是避免把半成品暴露给在线查询。新版本构建或 smoke test 失败时，active index 仍指向旧的完整
版本；只有新版本全部验收通过，才进行一次很小的原子指针/别名切换。

## 9. 幂等

相同 manifest + 相同配置重复构建，结果应该：

- 文档数相同；
- chunk ID 相同；
- 不产生重复记录；
- 查询结果在允许浮点误差内一致；
- 索引版本可判断已存在或安全替换。

可用数据库唯一约束：

```text
UNIQUE(index_version, chunk_id)
```

幂等不是“第二次没报错”，而是第二次没有制造额外语义变化。

## 10. loader 的错误分类

| 错误 | 是否重试 | 处理 |
| --- | --- | --- |
| timeout | 有限重试 | 记录稳定错误与来源 ID |
| 429 | 按 Retry-After / 退避 | 不无限请求 |
| 404 | 通常不重试 | 标记来源失效 |
| schema 改变 | 不盲目重试 | 隔离并人工检查 |
| 空文本 | 不入索引 | 报数据质量错误 |
| 许可未知 | 不入索引 | 人工核验 |
| checksum 改变 | 不是错误 | 触发版本评审 |

外部请求设置 timeout、遵守公开 API 速率规则，并在测试中使用 mock。

## 11. 数据统计

索引前输出：

- 文档数；
- 空文档数；
- 语言分布；
- 日期范围；
- 每篇字符/token 数；
- 重复 checksum；
- 缺失 metadata；
- 许可未核验数。

索引后输出：

- chunk 总数；
- 每篇 chunk 数；
- chunk 长度 P50/P95；
- 向量维度；
- embedding 失败数；
- 重复 chunk ID；
- 索引耗时。

统计让“索引成功”从一句话变成可检查事实。

## 12. 本周统一思考入口

本课不单独放自检题。读完本周章节并完成实验后，统一完成
[第 6 周思考题与口述复盘](05_weekly_thinking_review.md)。

## 本课掌握标准

能设计 manifest、document/chunk 合同、稳定 ID 和索引版本；能解释许可、checksum、幂等、rebuild 与数据统计之间的
关系。
