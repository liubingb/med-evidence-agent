# 0044：以固定离线元数据评估来源、许可与日期策略

- 状态：已接受
- 日期：2026-08-13

## 背景

`golden-set-v2` 已用 10 条 `metadata_policy` case 固定 PubMed 来源、规范化 PMID、日期范围、许可缺失或
不允许、来源无法核验和日期缺失场景，但覆盖分布门禁只证明这些输入存在，不能阻止终态、来源发布或策略结果
回退。CI 直接访问来源 URL、解析许可正文或调用在线模型会引入网络不稳定、内容漂移和不必要的数据保存。

## 决定

- 新增严格、有界的 `metadata-policy-result-v1` JSONL 合同。每条记录只保存 case ID、终态、发布来源 ID、
  `source_ids_normalized` / `public_sources_verified` 严格布尔结果，以及 `license_status` / `date_filter_result`
  枚举结果；拒绝额外字段、重复 case ID、未知版本、空行、非 UTF-8 和超出资源边界的数据；
- 将 10 个 case ID 与固定行为规格一一对应：可发布来源必须通过规范化和公开核验；许可 case 固定区分
  `missing` 与 `not_allowed`；日期 case 固定区分 `matched` 与 `missing`；
- 新增 `metadata-policy-eval-v1`，逐条检查终态属于 golden set 允许集合、发布来源与预期来源一致、来源 ID
  符合 `PMID-<数字>` / `NCT<8 位数字>`，且来源核验失败、许可缺失/不允许、日期缺失/不匹配时没有发布来源；
- 新增独立 CLI 与质量门禁，并接入 `make check` 和默认 GitHub Actions，使 10 条固定 case 必须全部通过；
- 自动测试覆盖全通过基线、每类稳定失败、精确一一对应、严格输入合同、脱敏和文件/记录资源边界。

## 影响

- metadata policy 类别从“存在性覆盖”升级为可阻断的确定性离线行为回归，七层 eval 继续完全离线；
- 固定策略结果显式依赖这 10 个 case ID。新增、删除或改名时必须同时审查行为规格和离线结果；
- 布尔与枚举结果是受版本控制的固定判断；评测不访问 URL、不读取许可正文、不重新解析发布日期，不能证明
  任意在线来源已通过动态核验；
- 本决策不实现在线 metadata policy、自动重试、checkpoint、审批、MCP、编排系统或新的 Agent 框架。
