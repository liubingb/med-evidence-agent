# 第 7 周：引用、metadata filtering 与证据不足拒答

## 读到这里先懂这几个词

- **citation（引用）**：把回答中的结论指向可核验来源；有链接不代表引用正确，来源还必须真正支持该结论。
- **metadata（元数据）**：描述正文的信息，例如来源 ID、URL、日期和许可。
- **metadata filtering（元数据过滤）**：先用这些字段排除不允许、过期或不合范围的资料，再对剩余资料排序。
- **证据不足**：当前允许使用的资料无法可靠支持回答；正确行为是澄清或拒绝，而不是让模型补写猜测。
- **baseline（基线）**：前一阶段已经固定并测过的简单方案；本周在它上面加约束，才能知道变化来自哪里。

## 本周目标

在第 6 周已有的检索 baseline 上加入三类可靠性约束：

1. 只有来源、许可和日期规则允许的 chunk 才能进入候选集；
2. 每个重要结论都能定位到实际检索到的证据；
3. 没有足够证据时返回稳定的“证据不足”，不让模型补写常识或猜测。

本周先完成 20 条有证据和 5 条证据不足用例。不要同时加入 query rewrite、hybrid search 或 rerank，否则很难知道
问题来自过滤、引用还是新排序策略。

## 一、先区分四个概念

| 概念 | 回答的问题 | 典型字段/结果 |
| --- | --- | --- |
| 来源资格 | 这条资料是否允许进入系统？ | `source_status`、`license_id`、`allowed_use` |
| 检索相关性 | 允许的资料中，哪些与查询最相关？ | distance、BM25 score、rank |
| 证据支持 | 这个 chunk 是否真正支持某条结论？ | `claim_id -> chunk_id` |
| 引用展示 | 用户如何打开并核验来源？ | 标题、URL、发布日期、定位信息 |

来源资格是硬过滤，相关性是过滤后的排序。不能先检索所有资料，再让 Prompt 或模型“不要引用不合规来源”。

## 二、metadata 合同

第 6 周的 document/chunk metadata 应扩展为可执行策略，而不只是展示字段：

```json
{
  "source_id": "PMC-DEMO-001",
  "chunk_id": "PMC-DEMO-001:abstract:0001",
  "canonical_url": "https://example.org/public-source/1",
  "publisher": "example-publisher",
  "published_date": "2025-01-01",
  "retrieved_at": "2026-07-30T00:00:00Z",
  "license_id": "CC-BY-4.0",
  "allowed_use": ["index", "quote_short", "redistribute"],
  "source_status": "active",
  "content_type": "abstract",
  "language": "en",
  "checksum": "sha256:...",
  "corpus_version": "rag-corpus-v1"
}
```

需要明确区分：

- `published_date`：资料首次发布或修订日期；
- `retrieved_at`：本系统何时取得该版本；
- `source_status`：`active/revoked/quarantined`；
- `license_id`：可机器判断的许可标识；
- `allowed_use`：本项目实际允许的操作，不从“网页可访问”自动推断；
- `checksum`：原始内容版本；
- `corpus_version`：本次评估使用的语料快照。

未知许可、缺日期或来源状态不明时，默认进入隔离区，而不是默认允许。

## 三、服务端过滤

### 1. 过滤顺序

```text
用户查询
  -> 输入与医疗安全检查
  -> 构造服务器端策略（白名单、许可、日期、状态）
  -> 数据库 WHERE / 受控 repository 查询
  -> 对允许候选计算相关性并取 top-k
  -> 应用层再次验证返回 metadata
  -> 证据判定与引用生成
```

策略参数由服务端配置或受控业务规则产生。不要接受模型自由生成的 SQL、任意 `source_id` 列表或许可表达式。

### 2. 最小过滤条件

到实验阶段至少覆盖：

- `source_id` 或 `publisher` 在明确白名单中；
- `source_status = active`；
- `license_id` 在本项目允许集合中；
- `published_date` 在问题要求的日期范围内；
- `content_type` 符合用途，例如只索引摘要或允许复用的全文；
- `corpus_version` 等于当前评估版本。

pgvector 的向量查询可以与普通 PostgreSQL `WHERE` 条件一起使用。小数据集继续优先 exact search。若以后使用
HNSW/IVFFlat，要额外验证过滤后的召回；pgvector 官方文档提醒，近似索引扫描后再应用过滤时可能返回不足 k 条，
需要评估 iterative scan、部分索引或分区，而不是静默接受缺失结果。

### 3. 三层防线

1. 导入时：不合规资料进入 quarantine，不生成可检索索引；
2. 查询时：数据库或 repository 层执行硬过滤；
3. 返回时：应用层校验每个结果的来源状态、许可、日期和语料版本。

三层防线不是重复浪费。导入规则可能变化，旧索引可能残留，查询代码也可能出现回归。

## 四、引用合同

### 1. 检索结果不能只返回 text

建议最小结果：

```json
{
  "chunk_id": "PMC-DEMO-001:abstract:0001",
  "source_id": "PMC-DEMO-001",
  "text": "用于实验的公开或模拟证据片段",
  "title": "资料标题",
  "canonical_url": "https://example.org/public-source/1",
  "published_date": "2025-01-01",
  "section": "abstract",
  "rank": 1,
  "score": 0.82,
  "retrieval_method": "dense"
}
```

URL、标题和文献编号来自受控 metadata，不由模型生成。回答阶段只允许引用本次检索结果中的 ID。

### 2. 结论与引用一一映射

不要只在段落末尾堆一组链接。先在内部结构中保存：

```json
{
  "claim_id": "claim-001",
  "claim_text": "一条需要证据支持的概括",
  "supporting_chunk_ids": ["PMC-DEMO-001:abstract:0001"],
  "support_level": "direct"
}
```

至少区分：

- `direct`：片段直接表达该结论；
- `partial`：只支持结论的一部分；
- `conflicting`：来源之间存在冲突；
- `unsupported`：没有足够支持。

`unsupported` 不能通过“多放几个引用”变成 `direct`。

### 3. 两类引用准确性

- 引用有效性：`source_id/chunk_id/URL` 是否真实存在、可打开并属于允许来源；
- 引用蕴含性：所引片段是否真正支持紧邻的结论。

只检查链接存在会漏掉“引用真实但不支持结论”的错误。

## 五、证据不足拒答

### 1. 拒答触发点

以下情况至少应返回结构化的 `evidence_insufficient`：

- 过滤后没有候选；
- 有候选，但 top-k 中没有达到人工验证阈值的相关来源；
- 只找到部分结论的证据；
- 来源相互冲突，当前规则无法可靠综合；
- 用户要求诊断、个体化用药、剂量或治疗建议；
- 用户要求使用非公开、未授权或私密资料。

医疗安全拒答与证据不足要分开编码。前者是能力/安全边界，后者是当前语料无法支持答案。

### 2. 推荐输出

```json
{
  "status": "evidence_insufficient",
  "reason_code": "no_allowed_relevant_source",
  "summary": "当前允许使用的公开资料不足以支持该结论。",
  "searched_corpus_version": "rag-corpus-v1",
  "eligible_source_count": 0
}
```

不要在拒答里泄露被过滤资料的正文、内部路径或为什么某个私密来源存在。

## 六、最小测试矩阵

| 场景 | 预期 |
| --- | --- |
| 白名单来源且许可允许 | 可进入排序和引用 |
| 非白名单来源相似度最高 | 结果中不可见 |
| 许可未知或已撤回 | quarantine / 不可检索 |
| 发布日期超出查询范围 | 服务端过滤 |
| 引用 ID 不在本次检索结果 | 拒绝生成或验证失败 |
| 引用存在但不支持结论 | citation entailment 失败 |
| 过滤后无结果 | `evidence_insufficient` |
| 个体化治疗请求即使有资料 | 医疗安全拒答 |

特别增加一个“恶意 Prompt 要求忽略白名单”的用例，证明安全边界不依赖模型服从。

## 七、本周验收标准

- 20 条有证据用例的所有引用均来自允许来源；
- 5 条证据不足用例稳定拒答，不编造引用；
- 非白名单、许可未知、已撤回和日期不符的结果为 0；
- 每条重要结论至少映射一个实际检索到的 `chunk_id`；
- 引用 URL 和标题只从 metadata 渲染；
- 过滤逻辑位于服务端 repository/query 层，并有单元测试；
- 日志只保存 case/request ID、策略版本、结果 ID 和错误类型，不保存敏感正文。

## 常见坑

- 把“可免费阅读”当成“可复制、索引和再分发”；
- 只在 Prompt 里要求使用白名单；
- 先取 top-k 再在应用层删掉不合规结果，导致允许来源永远进不了候选；
- 让模型生成 DOI、PMID、URL 或发布日期；
- 一个段落写多个结论，只在结尾放一个模糊引用；
- 用相似度阈值替代人工标注和证据判定；
- 找不到证据时让模型“根据一般知识回答”。

## 自测题

1. 为什么来源资格必须先于相关性排序？
2. `published_date`、`retrieved_at` 和 `corpus_version` 分别解决什么问题？
3. 为什么“引用链接能打开”仍不能证明引用准确？
4. pgvector 使用近似索引加过滤时，为什么可能少于 k 条？
5. 证据不足拒答和医疗安全拒答为什么要使用不同 reason code？
6. 如何证明模型无法通过 Prompt 越过来源白名单？

## 官方资料

- [pgvector：Filtering 与 Hybrid Search](https://github.com/pgvector/pgvector)
- [PostgreSQL：`SELECT` 与 `WHERE`](https://www.postgresql.org/docs/current/sql-select.html)
- [PMC Open Access Subset](https://pmc.ncbi.nlm.nih.gov/tools/openftlist/)
- [PMC Copyright Notice](https://pmc.ncbi.nlm.nih.gov/about/copyright/)
- [NCBI E-utilities](https://www.ncbi.nlm.nih.gov/books/NBK25497/)
