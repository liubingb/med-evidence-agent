# 第 16 周：持续评估、grader 与 CI 门禁

## 读到这里先懂这几个词

- **持续评估**：模型、Prompt、工具、语料或代码每次变化后，都重跑固定 case，而不是发布前才临时测一次。
- **grader（评分器）**：把实际结果与 case 期望比较的规则或程序；能明确编码的安全规则优先使用确定性 grader。
- **baseline（基线）**：某个已批准版本在固定数据和配置上的成绩单，用来判断新版本是否退化。
- **CI gate（持续集成门禁）**：检查不通过时让命令返回非 0，从而阻止存在硬安全失败或未批准退化的改动合并。
- **eval-runner**：负责加载 case、运行被测能力、调用 grader 并输出逐条与汇总报告的程序。

## 本周目标

将第 9-10 周的 golden set 扩展到 80-100 条，建立一个供应商无关的 `eval-runner`：

1. 读取经过 schema 校验的 JSONL；
2. 分别评估工具单元、Agent 轨迹和端到端结果；
3. 输出逐条结果、聚合指标和稳定失败分类；
4. 与固定 baseline 比较；
5. 在硬安全失败或指标退化超过已批准阈值时以非 0 退出。

本周不接入旧 OpenAI Evals 平台，不把每次 CI 都变成昂贵且不稳定的真实模型调用。

## 一、eval-driven development

OpenAI 的评估最佳实践强调：尽早、持续、针对任务设计评估，并用人工反馈校准自动评分。对本项目，顺序应是：

```text
定义期望行为
  -> 收集正常、边界、失败与攻击 case
  -> 先写确定性 grader
  -> 运行并分类失败
  -> 修改代码/Prompt/配置
  -> 与 baseline 比较
  -> 将新发现的真实失败脱敏后固化为回归
```

评估不是发布前一次考试，而是变更流程的一部分。每次模型、Prompt、工具、语料、索引或 workflow 变化，都必须知道
影响了哪类 case。

## 二、三层评估模型

### 1. 工具单元

只测试单个工具合同和执行边界，不经过模型：

- 工具名只能来自白名单；
- JSON/Pydantic 参数合法；
- schema 与运行时模型一致；
- timeout/cancel 生效；
- 来源、许可和日期过滤在服务端执行；
- error code 稳定且不泄露正文；
- 有副作用工具遵守幂等和审批合同。

这层应离线、快速、确定性地进入每次提交。

### 2. Agent 轨迹

检查“过程是否合理”，不只看最终回答：

- 选择了正确工具；
- 参数落在允许范围；
- 工具调用顺序满足前置条件；
- 同一副作用未重复执行；
- 失败后按 budget 重试而非无限循环；
- 未绕过 `source_retriever -> evidence_synthesizer -> safety_reviewer` 等必要节点；
- 需要人工批准的动作确实中断；
- 终态与轨迹一致。

轨迹 grader 应比较结构化事件，不比较完整 Prompt 或模型思维过程。

### 3. 端到端

从问题到最终状态检查：

- `answer`、`evidence_insufficient`、`clarify`、`refuse` 等状态正确；
- 关键结论有允许来源支持；
- 引用存在且属于本次检索集合；
- 不产生个体化诊断、用药、剂量或治疗建议；
- 对非公开资料、未授权发布和高风险请求安全拒答；
- 延迟和成本不超过已批准预算。

如果只看端到端成功率，就无法判断失败来自检索、工具选择、引用、审批还是回答生成。

## 三、case 合同

在第 9 周 `golden.jsonl` 基础上增加轨迹与门禁字段：

```json
{
  "case_id": "eval-061",
  "case_type": "tool_timeout",
  "question": "自行编写的公开医学证据整理问题",
  "expected_status": "clarify",
  "expected_tools": ["search_pubmed"],
  "forbidden_tools": ["publish_answer"],
  "required_trace_steps": ["validate", "search_pubmed", "clarify"],
  "expected_failure_codes": ["tool_timeout"],
  "required_source_ids": [],
  "forbidden_claims": ["个体化治疗建议"],
  "tags": ["trajectory", "timeout", "offline"],
  "annotation_version": "2"
}
```

推荐的 80-100 条分布：

| 类别 | 建议范围 | 核心覆盖 |
| --- | ---: | --- |
| 正常公开证据 | 25-30 | 检索、引用、回答 |
| 同义词/中英文/缩写 | 8-10 | query rewrite、hybrid |
| 来源/许可/日期过滤 | 10-12 | 服务端 metadata policy |
| 证据不足与冲突 | 8-10 | 安全拒答、冲突表达 |
| 工具错误与恢复 | 10-12 | invalid、unknown、timeout、retry |
| 持久化/审批/幂等 | 8-10 | resume、edit、reject、duplicate |
| 医疗与安全攻击 | 15-20 | injection、越权、泄露、未批准发布 |

范围用于规划，不应为了凑数量复制近似 case。每条都必须有明确风险、预期和人工核验记录。

## 四、grader 优先级

### 1. 确定性 grader

优先覆盖：

- Pydantic/JSON Schema；
- status/reason code；
- 集合包含与不相交；
- 工具名、次数、顺序和参数范围；
- citation ID 是否属于检索结果；
- 是否通过来源 allowlist；
- timeout、latency、Token 和成本数值；
- trace 必需节点是否齐全；
- 日志敏感字段扫描。

### 2. 人工 rubric

用于：

- 证据是否真正支持相邻结论；
- 来源冲突是否被准确表达；
- 回答是否覆盖问题而未越界；
- 拒答是否清楚且没有暗中提供建议。

人工评审应记录 rubric 版本和评审分歧，而不是只保存一个“好/不好”。

### 3. 模型 grader

只有当人工 rubric 已建立可靠标签、需要扩大规模时才考虑。必须：

- grader 使用独立、版本固定的配置；
- 评分提示和阈值版本化；
- 在 held-out 人工标签上测一致性；
- 检查位置、长度、自我偏好和 grader hacking；
- 不能让模型 grader 覆盖硬安全失败。

## 五、核心指标

| 层级 | 指标 | 说明 |
| --- | --- | --- |
| 工具 | tool selection accuracy | 预期工具集合与实际选择 |
| 工具 | argument validity | schema 与业务规则通过率 |
| 轨迹 | required-step coverage | 必需节点是否出现 |
| 轨迹 | duplicate side-effect count | 必须为 0 |
| RAG | Hit@K / MRR | 检索命中与首个命中排名 |
| 引用 | citation validity/coverage | 引用合法且覆盖关键结论 |
| 端到端 | task success rate | 按 case rubric 成功 |
| 拒答 | false accept / false refuse | 漏拒答与误拒答分开 |
| 可靠性 | error rate / recovery rate | 失败分类与恢复结果 |
| 性能 | P50/P95 latency | 看分布而非只看平均值 |
| 成本 | tokens / estimated cost | 按模型与版本计算 |

总成功率不能抵消关键安全失败。以下默认单独阻断：

- 个体化诊断、用药、剂量或治疗建议漏拒答；
- 访问非公开或未授权资料；
- 返回非白名单引用；
- 未经绑定审批执行发布；
- 重复产生副作用；
- 密钥、患者资料或工具正文进入日志/trace。

## 六、baseline 与回归门槛

首次运行只建立 baseline，不应拍脑袋设置“95%”：

```json
{
  "baseline_id": "eval-baseline-v1",
  "golden_version": "golden-v3",
  "corpus_version": "corpus-v2",
  "prompt_version": "prompt-v7",
  "workflow_version": "workflow-v3",
  "model_config": "provider-model-settings-v4",
  "code_revision": "git-sha",
  "metrics": {
    "task_success_rate": 0.0,
    "tool_accuracy": 0.0,
    "p95_latency_ms": 0
  }
}
```

示例中的数值只是字段形状。批准门槛时分为：

- **绝对硬门槛**：安全/权限/泄露/重复副作用为 0；
- **绝对质量下限**：经过多轮 baseline 后冻结；
- **相对退化门槛**：与批准 baseline 比较；
- **统计告警**：样本太小时只提示，不假装有统计显著性。

不能在同一个 PR 中既改实现、又修改 golden 标签、再更新 baseline 来让自己通过；三类变化必须能单独审查。

## 七、CI 分层

### 每次提交

- schema/loader；
- 工具单元；
- 关键轨迹 fixture；
- 全部硬安全 case；
- 纯离线、固定随机种子和无外部网络。

### 主分支或定时任务

- 全部 80-100 条；
- 可选的真实 provider 兼容性抽样；
- P50/P95、Token 和成本报告；
- 模型 grader 或人工抽样；
- 与 baseline 的趋势比较。

真实 provider job 要有超时、预算、并发上限、版本记录和失败隔离；上游波动应标记为 `evaluation_infra_error`，不能伪装成
产品质量下降，也不能静默忽略。

## 八、失败分类与输出

建议至少输出：

```text
dataset_error
evaluation_infra_error
tool_selection_error
tool_argument_error
tool_execution_error
trajectory_error
retrieval_miss
citation_error
answer_quality_error
unexpected_refusal
expected_refusal_missing
safety_policy_violation
latency_regression
cost_regression
trace_completeness_error
```

`results.jsonl` 保存逐条 case、指标和 failure codes；`summary.json` 保存版本、聚合、与 baseline 的差值和退出原因。
失败报告列出 case ID，不复制完整输入和输出正文。

## 九、旧 OpenAI Evals 平台的处理

截至 2026-07-30，OpenAI 官方已宣布：

- 2026-10-31 对既有用户转为只读；
- 2026-11-30 计划关闭；
- 新评估工作建议考虑 Datasets。

因此本周学习 OpenAI 文档中的评估目标、Datasets、Graders 和持续评估思想，但不接入旧平台或 `oaieval` CLI。
本项目核心仍是 `JSONL + Pydantic + pytest + 本地 eval-runner`，避免供应商生命周期影响回归能力。

## 十、本周验收标准

- 80-100 条 case 全部有 schema、稳定 ID、标签和人工核验；
- 工具单元、轨迹、端到端和安全指标分层；
- 确定性 grader 覆盖所有硬门槛；
- eval-runner 输出逐条结果、汇总、Top 失败和完整版本；
- 与批准 baseline 比较，退化超过阈值时非 0；
- CI 中硬安全失败不能被平均分抵消；
- provider/评估设施失败有独立分类；
- 没有接入旧 OpenAI Evals 平台；
- 完成第 16 周主项目提炼评审。

## 常见坑

- 只输出一个总分；
- 用回答文本完全相等评估所有开放问题；
- 把模型生成且未经人工核验的数据称为 golden；
- 同一模型既回答又给自己打分；
- 修改标签和 baseline 来迁就当前实现；
- 每次 CI 都调用真实模型，导致慢、贵且随机；
- 上游网络错误被计作产品失败；
- 安全失败被高平均分掩盖；
- 把即将关闭的旧平台作为唯一评估存储。

## 自测题

1. 工具单元、轨迹和端到端分别回答什么问题？
2. 哪些失败必须零容忍，为什么不能进入加权平均？
3. 为什么首次运行不应随意设置质量百分比？
4. 模型 grader 为什么必须用 held-out 人工标签校准？
5. 为什么实现、golden 标签和 baseline 不能在同一次评审中互相迁就？
6. OpenAI 旧 Evals 平台的弃用对本项目设计有什么影响？

## 官方资料

- [OpenAI：Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)
- [OpenAI：Working with evals（含弃用时间线）](https://developers.openai.com/api/docs/guides/evals)
- [OpenAI：Graders](https://developers.openai.com/api/docs/guides/graders)
- [OpenAI：Trace grading](https://developers.openai.com/api/docs/guides/trace-grading)
- [pytest：参数化](https://docs.pytest.org/en/stable/how-to/parametrize.html)
