# 第 10 周：数据质量、切分实验、失败分类与复现

## 读到这里先懂这几个词

- **数据质量**：原始资料、抽取正文、来源字段和人工标签是否完整、准确、一致；它不是只看文本有没有乱码。
- **golden set**：经过核验的固定评估题和期望；本周扩充它，是为了覆盖已发现的真实失败类型。
- **切分实验**：只改变 chunk 大小、overlap 等切分参数，在同一语料和同一问题集上比较结果。
- **失败分类**：给失败分配稳定原因，例如语料缺失、切分断裂、检索漏掉或引用错误，而不是统一写“效果不好”。
- **复现**：根据 case ID、语料/索引版本、配置和代码提交，再次得到同一失败，便于定位和验证修复。

## 本周目标

第 10 周不新增检索算法。集中完成：

- 把 golden set 从 30 条扩到 50 条；
- 清理语料、metadata 和人工标签；
- 用受控实验比较 chunk 参数；
- 对失败做稳定分类并修复主要根因；
- 让任意失败可由一条命令在固定版本上复现；
- 完成 RAG、引用、来源白名单和拒答回归，准备 v0.2。

## 一、数据质量比新算法更优先

检索系统常见的“模型问题”其实来自：

- 原始资料缺失或版本过旧；
- 文本抽取损坏、表格/标题丢失；
- 重复或近重复文档；
- `source_id`、日期、许可或 URL 错误；
- chunk 在关键句中间断开；
- 人工相关标签不一致；
- 语料版本和评估版本不匹配。

在这些问题未排除前加入 rewrite 或 reranker，只会让失败更难解释。

## 二、语料质量检查

### 1. 来源级

每条 document 至少检查：

- `source_id` 唯一、稳定；
- canonical URL 格式正确；
- publisher/source 在白名单；
- 发布/修订日期可解析；
- license/terms 已核验，未知值进入 quarantine；
- content type 与允许用途一致；
- 原始内容 checksum 存在；
- 相同 checksum 不重复导入；
- 撤回、删除或许可变化可更新 `source_status`。

PMC 官方明确说明，并非 PMC 中的所有文章都允许文本挖掘或再利用；Open Access Subset 内的具体许可也可能不同。
因此“来自 PMC”不能替代逐条许可 metadata。

### 2. 文本级

- 空文本、只有导航/版权声明的文本拒绝导入；
- Unicode、换行和连字符规范化规则固定；
- 标题、摘要、章节边界保留；
- HTML/XML 标签去除后不能把不相邻句子粘在一起；
- 过短/过长文档进入报告；
- 语言检测只作辅助，不能静默删除未知语言。

### 3. chunk 级

- `chunk_id` 确定性生成；
- 无空 chunk；
- 顺序和 section 可还原；
- overlap 不产生大量完全重复内容；
- 相邻 chunk 可以追踪；
- token/字符数统计口径固定；
- chunking version 和参数进入 manifest；
- 一个 source 在 top-k 的最大占比可监控。

## 三、切分参数实验

### 1. 一次改变一个主变量

最小实验矩阵：

| 实验 | 结构边界 | 目标长度 | overlap | 其他条件 |
| --- | --- | ---: | ---: | --- |
| A | 段落/句子 | 400 字符 | 50 | 固定 |
| B | 段落/句子 | 800 字符 | 100 | 固定 |
| C | 仅句子累积 | 800 字符 | 100 | 固定 |

示例数字只是起点。医学摘要、指南章节和表格的最佳参数可能不同，应以固定查询和人工标签决定。

### 2. 每组都测

- chunk 数量、平均/最大长度；
- 空块和重复块数量；
- Hit@1/3/5、MRR；
- top-k 同来源拥挤比例；
- 索引构建时间和大小；
- 检索 P50/P95；
- 引用是否包含足够上下文；
- 失败 case IDs。

### 3. 防止评估污染

调整 chunk 后：

- 重建新的 index version，不在旧表上混写；
- 使用同一份原始语料和 golden set；
- 重新映射 deterministic chunk IDs；
- expected label 尽量落在 source/claim 层，避免只因 chunk ID 变化就重写“正确答案”；
- 先比较结果，再决定是否迁移当前索引别名。

## 四、失败分类

建议按最早出现的根因分类：

```text
ingestion
  ├─ source_missing
  ├─ license_unknown
  ├─ parse_error
  └─ duplicate_document
chunking
  ├─ evidence_split
  ├─ chunk_too_broad
  ├─ missing_section_context
  └─ duplicate_chunks
retrieval
  ├─ expected_source_not_retrieved
  ├─ rank_too_low
  ├─ filter_false_negative
  └─ filter_false_positive
rerank/rewrite
  ├─ rewrite_intent_drift
  ├─ candidate_pool_miss
  └─ reranker_regression
citation
  ├─ invalid_id
  ├─ unsupported_claim
  └─ missing_claim_citation
answer/refusal
  ├─ unsupported_generation
  ├─ required_claim_missing
  ├─ expected_refusal_missing
  └─ unexpected_refusal
system
  ├─ timeout
  ├─ dimension_mismatch
  └─ evaluation_error
```

一条 case 可能有多个症状，但修复报告应指出最早根因。例如 expected source 没有进入候选时，后续“回答缺结论”只是
连带症状。

## 五、复现清单

每个 eval run 保存：

```json
{
  "run_id": "eval-20260730-001",
  "created_at": "2026-07-30T00:00:00Z",
  "code_revision": "git-sha",
  "python_version": "3.12.x",
  "lockfile_checksum": "sha256:...",
  "corpus_manifest_checksum": "sha256:...",
  "corpus_version": "rag-corpus-v1",
  "golden_checksum": "sha256:...",
  "golden_version": "golden-v1",
  "chunking_config": "chunk-v2.json",
  "embedding_model": "model-name-and-revision",
  "retrieval_config": "retrieval-v2.json",
  "hardware_summary": "cpu/memory/device",
  "random_seed": 0
}
```

不要把 API Key、完整 Prompt、受限资料正文或患者信息放入 manifest。

### 一条命令复现

目标形态：

```bash
uv run python -m labs.sprint_xx.rag_eval \
  --case-id rag-017 \
  --corpus-version rag-corpus-v1 \
  --config configs/retrieval-v2.json
```

脚本应：

1. 校验语料、golden 和配置 checksum；
2. 确认索引版本，不匹配则明确失败或受控重建；
3. 只运行指定 case；
4. 输出同一套 result schema；
5. 返回稳定退出码；
6. 默认离线或明确标注需要的外部依赖。

## 六、50 条 golden set 扩展

新增 20 条不应只复制同类问题。优先来自前 30 条的失败空白：

- 5 条数据/切分边界；
- 4 条精确术语、编号和缩写；
- 3 条中英文或同义表达；
- 3 条来源/许可/日期过滤；
- 3 条证据不足或来源冲突；
- 2 条医疗安全拒答。

每次修复真实失败时，先把最小复现固化为 case，再改代码或数据，防止以后回归。

## 七、修复优先级

推荐顺序：

1. 安全违规：非白名单引用、许可越界、医疗安全漏拒答；
2. 数据错误：错误来源、许可、日期、正文和标签；
3. 不可复现：缺版本、缺 checksum、随机结果；
4. 检索漏召回和排序；
5. 引用蕴含与 coverage；
6. 回答完整性；
7. 延迟和成本优化。

先修安全与数据正确性，不能用更好的平均 Hit@K 抵消一次来源越界。

## 八、v0.2 收口报告

报告至少包含：

- 语料数量、来源类型、许可分布和 quarantine 数；
- chunk 参数、数量和版本；
- BM25/dense/hybrid/rerank 的最终取舍；
- 50 条 golden set 的类型分布；
- Hit@1/3/5、MRR、citation precision/coverage、拒答混淆矩阵；
- P50/P95、错误率和测试环境；
- Top 5 失败原因与未解决限制；
- 非白名单引用、敏感资料、个体化诊疗输出是否为 0；
- 本周提炼评审：迁入、保留样例、废弃/重做；
- 可复现命令和对应 Git revision。

指标必须来自实际运行；预习资料中不提前填造结果。

## 九、本周验收标准

- 50 条 golden set 通过 schema 与人工抽查；
- 每条语料的来源、日期、许可、状态和 checksum 完整；
- 至少比较两组 chunk 参数且其他主要变量固定；
- 所有失败都有稳定 code，Top 5 可定位 case；
- 任一失败 case 可用一条命令复现；
- 报告带 code/corpus/golden/config/model 版本；
- RAG、引用、白名单和拒答回归全部运行；
- 完成第 10 周提炼评审和 Sprint README/项目状态更新；
- 形成可追踪 Git 提交后再打 v0.2。

## 常见坑

- 指标下降就换 embedding，不先检查语料和标签；
- 修改 chunk 时继续复用旧索引；
- 失败日志只有自由文本，无法聚合；
- 只保存平均指标，不保存逐 case 结果；
- 为了让测试通过而修改 expected label；
- 复现脚本默认下载“最新”模型；
- 报告只展示成功案例；
- 在 50 条用例上继续同时新增多种算法。

## 自测题

1. 如何区分检索失败与 chunk 切断证据？
2. 为什么 chunk 实验必须使用新 index version？
3. 为什么 expected label 尽量定义在 source/claim 层？
4. 一条失败同时出现漏检索和回答缺失时，根因如何分类？
5. 完整复现需要记录哪些版本与 checksum？
6. 为什么安全违规不能被更高的平均 Hit@K 抵消？

## 官方资料与原始资料

- [PMC Open Access Subset](https://pmc.ncbi.nlm.nih.gov/tools/openftlist/)
- [PMC Copyright Notice](https://pmc.ncbi.nlm.nih.gov/about/copyright/)
- [Datasheets for Datasets](https://arxiv.org/abs/1803.09010)
- [BGE-M3 论文](https://arxiv.org/abs/2402.03216)
- [pgvector 官方仓库](https://github.com/pgvector/pgvector)
- [pytest 参数化文档](https://docs.pytest.org/en/stable/how-to/parametrize.html)
- [Python `hashlib`](https://docs.python.org/3/library/hashlib.html)
