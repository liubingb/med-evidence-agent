# 0032：API 发布最终引用来源的可核验详情

- 状态：已接受
- 日期：2026-08-07

## 背景

`AgentAnalysisResult` 只返回 `source_ids`。调用方虽然可以把 `PMID-<数字>` 手工拼成 PubMed URL，但 Swagger
演示无法直接展示文献标题、发布日期和可点击链接；NCT 来源还需要调用方了解另一套 URL 规则。工具 observation
本身已经包含经过数据模型校验的公开 metadata，因此没有必要再次联网，也不应让最终模型重新生成来源详情。

## 决定

- 新增冻结的 `EvidenceSourceReference` 合同，字段为 `source_id`、`source_url`、`source`、`title` 和可选
  `published_date`，并校验 PubMed/NCT ID 与来源类型一致；
- `AgentLoop` 只从执行成功的可信工具 observation 中递归提取同时具备 ID、URL、来源类型和标题的结构化详情；
- 详情只保存在当前请求内；最终 answer 通过既有来源 ID 校验后，按照终态 `source_ids` 顺序选择对应详情；
- `AgentAnalysisResult` 保留兼容字段 `source_ids`，新增 `sources`，并要求其无重复且是 `source_ids` 的有序子集；
- 未被最终答案引用的候选不发布；不完整或损坏详情不猜测补全；clarify/refuse 和来源校验失败结果返回空
  `sources`；
- 最终详情不包含 abstract、chunk text、query、完整 observation 或 reasoning，运行账本仍只保存来源数量。

## 影响

- Swagger 和前端可以直接展示文献标题并跳转 PubMed/ClinicalTrials.gov，不需要根据 ID 自行拼接 URL；
- 来源详情来自同一可信 observation，与既有“只有已观察来源才能进入答案”边界一致，不增加模型调用或外部请求；
- `source_ids` 保持不变，现有调用方兼容；新调用方优先使用 `sources`；
- 项目正式工具均返回完整 metadata；自定义或测试工具若只返回 ID，引用校验仍可工作，但 `sources` 中不会出现
  应用无法验证的详情。
