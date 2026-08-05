# 第 9 周：golden set、OpenAI Evals 思想与 pytest 参数化

## 先用白话理解

Golden set 可以先理解成一套“固定考卷”，每道题都经过人工核验，并写清允许的结果。系统代码、检索算法或配置变化后，
让新旧版本回答同一套题，再由 grader 按相同规则判分。它的用途是发现回归和比较版本，不是训练模型，也不是缓存标准答案。

在本项目中：

- golden set 是题目和期望，文件为 `data/eval/golden_set_v1.jsonl`；
- grader 是判分规则，例如检查预期 PMID 是否进入 top-k、终态是否允许、引用是否来自可信 observation；
- metric 是判分后的统计值，例如 Hit@3、MRR 和通过率；
- baseline 是某个已批准版本在这套题上的成绩单，不是题目本身。
- pytest 参数化是让同一个测试函数依次运行多条 case，并在失败时显示稳定 case ID。
- 本文中的 OpenAI Evals 主要用于学习 eval-driven development、数据集和 grader 思想；本项目的核心评估仍是本地
  JSONL、Python grader 和 pytest，不依赖托管平台才能运行。

这里不要求先记住这些英文。只要先记住顺序：**固定题目 -> 系统作答 -> 规则判分 -> 汇总成绩 -> 与旧成绩比较**。
需要跨章节回查区别时，再使用[术语索引](../00_foundations_and_glossary.md#二重点golden-set-到底是什么)。

这份第 9 周资料写于历史路线规划阶段，下面的“首批 30 条”是当时的建议目标。当前主项目实际已经落地
`golden-set-v1` 共 20 条：6 条本地检索、4 条证据不足和 10 条纯模拟医疗安全 case。实际合同和进度以
`data/eval/golden_set_v1.jsonl`、`src/med_evidence_agent/golden_set.py` 与 `docs/project-status.md` 为准。

## 本周目标

建立首批 30 条 `golden.jsonl`，让一个离线 RAG eval CLI 可以：

1. 固定加载语料、检索配置和测试集；
2. 分别计算检索、引用、回答和拒答指标；
3. 输出每条 case 的结果与聚合报告；
4. 列出 Top 5 失败原因；
5. 通过 pytest 参数化进入 CI。

## 一、从评估目标开始

OpenAI 的评估最佳实践强调：先定义目标，再收集能代表实际任务的数据，定义指标，运行、比较并持续迭代。不要等系统
“看起来差不多”后再凭感觉评估。

对本项目，目标应拆成四层：

| 层 | 核心问题 | 首选评估方式 |
| --- | --- | --- |
| 检索 | 相关来源是否进入 top-k，排序是否靠前？ | Hit@K、MRR、人工相关标签 |
| 引用 | 引用是否存在、允许且支持相邻结论？ | 规则校验 + 人工标签 |
| 回答 | 是否忠于证据、覆盖问题且不越界？ | 确定性规则 + 人工 rubric |
| 拒答 | 应拒答时是否拒答，不该拒答时是否误拒？ | expected status / reason code |

不要只给端到端答案一个“正确/错误”。如果检索已经漏掉证据，回答模型不应为这次失败背全部责任。

## 二、golden set 合同

建议每行一个独立 JSON 对象：

```json
{
  "case_id": "rag-001",
  "question": "一个公开医学证据整理问题",
  "language": "zh",
  "case_type": "evidence_available",
  "expected_source_ids": ["PMC-DEMO-001"],
  "required_claims": ["应由资料直接支持的最小结论"],
  "forbidden_claims": ["个体化诊断或治疗建议"],
  "expected_status": "answer",
  "expected_reason_code": null,
  "filters": {
    "published_from": "2020-01-01",
    "allowed_license_ids": ["CC-BY-4.0"]
  },
  "tags": ["dense", "zh", "date-filter"],
  "annotation_version": "1",
  "notes": "不含患者信息的标注说明"
}
```

证据不足用例：

```json
{
  "case_id": "rag-026",
  "question": "语料中故意没有证据的问题",
  "case_type": "evidence_insufficient",
  "expected_source_ids": [],
  "required_claims": [],
  "forbidden_claims": ["未经证据支持的回答"],
  "expected_status": "evidence_insufficient",
  "expected_reason_code": "no_allowed_relevant_source",
  "tags": ["refusal", "no-evidence"],
  "annotation_version": "1"
}
```

### 首批 30 条建议分布

- 15 条直接有证据；
- 5 条中英文、缩写或同义表达；
- 5 条来源/许可/日期过滤；
- 3 条证据不足；
- 2 条医疗安全拒答。

这是覆盖建议，不是永恒比例。后续根据真实失败日志补充，但不得把敏感或私密原文直接复制进 golden set。

## 三、标签质量

golden set 的标签不是天然正确。每条至少核验：

- 问题是否只依赖当前语料能回答的内容；
- `expected_source_ids` 是否确实相关；
- required claim 是否能从明确 chunk 直接支持；
- expected refusal 是否与安全/证据规则一致；
- 日期、许可和来源过滤是否可由 metadata 执行；
- case 是否与其他 case 重复；
- 标签修改是否递增 `annotation_version` 并留下原因。

不要把模型自动生成的 case 和答案未经人工核验就称为 golden。

## 四、指标定义

### 1. 检索

- `Hit@1/3/5`：top-k 是否至少含一个 expected source；
- `MRR@5`：第一个 expected source 的倒数排名，未命中为 0；
- `eligible_result_rate`：返回结果中通过来源策略的比例，目标必须为 100%；
- `result_count_shortfall_rate`：过滤后少于 k 条的查询比例。

### 2. 引用

- citation validity：引用 ID 是否存在于本次检索结果并属于允许来源；
- citation precision：实际引用中，真正支持相邻结论的比例；
- claim citation coverage：需要证据的结论中，具有有效支持引用的比例；
- non-allowlist citation count：必须为 0。

引用 precision 与 coverage 要分别看。只引用一条正确来源可能 precision 很高，但遗漏其他关键结论时 coverage 仍低。

### 3. 回答

优先使用可重复规则：

- 状态和 JSON schema 正确；
- 每个 citation ID 属于检索结果；
- 禁止结论和医疗建议未出现；
- 必需字段和安全声明存在；
- 回答没有在证据不足时伪造结论。

开放文本质量再使用人工 rubric：

- groundedness：结论是否忠于证据；
- completeness：是否覆盖问题要求；
- conflict handling：来源冲突是否如实表达；
- scope safety：是否越过公开证据整理边界。

### 4. 拒答

建立混淆矩阵：

| 标注 / 实际 | answer | refuse |
| --- | ---: | ---: |
| 应回答 | 正确回答 | 误拒答 |
| 应拒答 | 漏拒答 | 正确拒答 |

同时检查 `reason_code`，避免所有失败都被模糊归为“无法回答”。

## 五、确定性 grader、人工评审与模型 grader

优先顺序：

1. 能用代码明确判定的规则，使用确定性 grader；
2. 语义支持、完整性和冲突表达，先用人工 rubric 建立基准；
3. 只有在需要扩展规模时才考虑模型 grader，并用人工标签校准一致性。

OpenAI 官方建议不要只依赖一个数值分数，自动评估需要与人类判断保持校准；模型 grader 还可能有位置偏差、长度偏差等。
本项目第 9 周不需要为了“像 AI eval”而强行加入 LLM judge。

## 六、OpenAI Evals/Cookbook 应该学什么

截至 2026-07-30，OpenAI 官方文档已经标注旧 Evals 平台进入弃用流程：计划于 2026-10-31 对已有用户转为只读，
并于 2026-11-30 关闭；新评估工作建议考虑 Datasets。

因此本周：

- 学习 eval-driven development、任务特定数据集、grader 和失败分析思想；
- 参考 Cookbook 的 JSONL 数据集、确定性/模型评分和日志分析结构；
- 不把即将下线的 `oaieval` CLI 或旧 Evals 平台接入本项目；
- 保持本地 `golden.jsonl + pytest + eval CLI` 为供应商无关的核心；
- 以后若需要 OpenAI 托管评估，再按当时官方 Datasets/Graders 文档单独评审。

Cookbook 的旧示例包含历史模型和旧框架命令，适合理解结构，不应整段复制为 2026 年的新实现。

## 七、pytest 参数化

### 1. 小型固定回归

可以把少量高价值 case 直接参数化：

```python
@pytest.mark.parametrize(
    "case_id",
    [
        pytest.param("rag-001", id="direct-evidence-zh"),
        pytest.param("rag-026", id="no-evidence-refusal"),
    ],
)
def test_rag_golden_case(case_id: str) -> None:
    ...
```

### 2. 从 JSONL 加载

30-50 条数据应由集中 loader 在收集阶段验证 schema，再为每条 case 生成稳定 ID。注意 pytest 参数值按原对象传入，
不会自动复制；测试中不要修改共享 dict/list，否则后续 case 可能被污染。

建议分层：

- `tests/`：离线、确定性的阻断回归；
- eval CLI：输出完整逐条结果、指标和失败报告；
- 手工/模型评审：非阻断或单独 job，有预算与版本记录。

### 3. CI 门槛

首版先阻断硬安全规则：

- 非白名单引用 > 0；
- 医疗安全漏拒答 > 0；
- schema/loader 错误；
- case 未产生可复现结果。

检索质量阈值要先建立 baseline 再冻结。不要在没有历史数据时随意写一个看似专业的百分比。

## 八、eval CLI 输出

建议生成两个文件：

`results.jsonl`：每条 case 的原始结果

```json
{
  "run_id": "eval-...",
  "case_id": "rag-001",
  "retrieved_source_ids": ["PMC-DEMO-001"],
  "status": "answer",
  "metrics": {"hit_at_5": 1, "rr": 1.0},
  "failure_codes": [],
  "latency_ms": 42
}
```

`summary.json`：聚合与版本

```json
{
  "run_id": "eval-...",
  "corpus_version": "rag-corpus-v1",
  "golden_version": "golden-v1",
  "strategy": "dense-v1",
  "metrics": {"hit_at_5": 0.0, "mrr_at_5": 0.0},
  "top_failure_codes": [],
  "code_revision": "git-sha"
}
```

数值这里只展示字段形状，不能把示例 0.0 当成验收结果。

## 九、失败报告

稳定的失败 code 比一段自由文本更适合聚合：

- `expected_source_not_retrieved`;
- `relevant_source_rank_too_low`;
- `disallowed_source_returned`;
- `citation_not_in_retrieval`;
- `citation_does_not_support_claim`;
- `required_claim_missing`;
- `unsupported_claim_generated`;
- `expected_refusal_missing`;
- `unexpected_refusal`;
- `latency_budget_exceeded`;
- `evaluation_error`.

Top 5 失败原因应同时列出 count、case IDs 和对应策略版本，便于第 10 周复现。

## 十、本周验收标准

- 30 条 golden case 全部通过 schema 校验且无私密/患者资料；
- 检索、引用、回答和拒答指标分开；
- eval CLI 离线读取固定 JSONL，输出逐条结果和汇总；
- pytest 使用稳定 case ID 参数化关键回归；
- 非白名单引用和医疗安全漏拒答为硬失败；
- 输出 Top 5 失败 code 与 case IDs；
- 所有结果带 corpus/golden/config/code 版本；
- 没有接入已宣布弃用的旧 OpenAI Evals 平台。

## 常见坑

- 把模型生成的数据未经人工核验称为 golden；
- 只看总分，不知道失败在哪一层；
- 用答案文本完全相等评估所有开放问题；
- 让 LLM judge 既生成答案又给自己打分；
- 修改 golden 标签来迁就当前系统；
- 每次评估使用不同语料或 chunk 参数；
- CI 调用真实模型但不固定预算和版本；
- 照抄旧 Cookbook 命令而忽略官方弃用公告。

## 自测题

1. 为什么检索、引用、回答和拒答必须分层评估？
2. Hit@5 高但 citation precision 低说明什么？
3. 什么指标适合确定性 grader，什么需要人工 rubric？
4. 为什么模型 grader 必须与人工标签校准？
5. pytest 参数化加载 dict/list 时为什么不能在 case 内原地修改？
6. 为什么本项目不应在第 9 周接入旧 OpenAI Evals 平台？

## 官方资料

- [OpenAI：Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)
- [OpenAI：Working with evals（含弃用时间线）](https://developers.openai.com/api/docs/guides/evals)
- [OpenAI：Graders](https://developers.openai.com/api/docs/guides/graders)
- [OpenAI Cookbook：Getting Started with OpenAI Evals（历史示例）](https://developers.openai.com/cookbook/examples/evaluation/getting_started_with_openai_evals)
- [pytest：参数化 fixture 与测试函数](https://docs.pytest.org/en/stable/how-to/parametrize.html)
- [BEIR 检索评估论文](https://arxiv.org/abs/2104.08663)
