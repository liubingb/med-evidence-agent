# 0006：采用版本化确定性语料和自实现 BM25 基线

- 状态：已接受
- 日期：2026-07-31

## 背景

真实 PubMed 后端已经输出统一 `EvidenceRecord`，但记录尚未形成可重建的检索语料。后续向量检索、引用过滤
和离线 eval 需要一个不依赖网络或模型、能够稳定复现 chunk 身份与基础排名的对照实现。

## 决定

- 使用 NFKC、控制/格式字符替换和空白折叠作为 `nfkc-whitespace-v1` 清洗规则；
- 使用有界字符窗口作为 `character-window-v1` chunk 规则，默认最大 1200 字符、重叠 200 字符，并在每个
  `EvidenceChunk` 保存 schema、清洗、chunk 版本和窗口参数；
- `chunk_id` 由版本、窗口参数、`source_id`、顺序和清洗后文本的 SHA-256 摘要生成；
- 构建时拒绝重复 `source_id`，按 `source_id` 排序，并使用固定键序、紧凑 UTF-8 JSONL 原子写入；
- 提交三条固定公开 PubMed 题录和相应可重建语料，自动测试与重建命令均不访问网络；
- 在正式包内实现小规模内存 Okapi BM25，使用固定 Unicode 字母数字 tokenizer，并以 `chunk_id` 处理同分；
- BM25 命中返回完整 `EvidenceChunk`，继续保留公开来源 ID 和 URL，不直接接入 Agent Loop 或答案生成。

固定公开题录来自对应 PubMed 页面：

- [PMID-30553010](https://pubmed.ncbi.nlm.nih.gov/30553010/)
- [PMID-33268342](https://pubmed.ncbi.nlm.nih.gov/33268342/)
- [PMID-37295593](https://pubmed.ncbi.nlm.nih.gov/37295593/)

## 影响

- 相同输入、版本和窗口参数可生成字节一致的本地语料，后续算法可以复用稳定 `chunk_id`；
- 清洗或 chunk 规则发生语义变化时必须发布新版本，不能在旧版本名下静默改变身份；
- 当前 tokenizer 是可解释的 baseline，不做词干化、同义词扩展或中文分词；
- BM25 尚未注入 Agent Loop；下一步可在同一 `EvidenceChunk` 合同上实现最小本地向量检索并与基线比较。
