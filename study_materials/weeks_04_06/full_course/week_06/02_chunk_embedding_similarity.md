# 第 6 周进阶：chunk、embedding 与相似度

> 前置阅读：[用 3 条资料从零理解 RAG](00_rag_from_zero.md)。
>
> 当前项目先定义供应商无关的 embedding 合同，并用确定性 Fake 验证 exact search。BGE-M3 只作为未来真实 adapter
> 的候选示例，不是理解或完成当前任务的前置条件。

## 1. chunk 为什么决定检索上限

embedding 只能表示你交给它的文本。如果 chunk：

- 太长：多个主题混在一个向量里，局部概念被稀释；
- 太短：相关句子缺少上下文，模型生成时难以正确解释；
- 边界错误：标题与内容分离，否定词被切走；
- 重叠太多：top-k 被同一内容的重复块占满。

向量库无法修复错误切分，只能快速返回错误切分后的结果。

## 2. 固定长度切分

最简单：

```python
def chunk_text(text: str, size: int, overlap: int) -> list[str]:
    if size <= 0:
        raise ValueError("size must be positive")
    if overlap < 0 or overlap >= size:
        raise ValueError("overlap must satisfy 0 <= overlap < size")

    chunks = []
    start = 0
    while start < len(text):
        chunk = text[start : start + size].strip()
        if chunk:
            chunks.append(chunk)
        start += size - overlap
    return chunks
```

这是教学实现，不适合直接处理所有医学文本：

- 可能切断句子；
- 字符数不等于模型 token 数；
- 中文与英文字符密度不同；
- 标题和章节结构丢失。

它的价值是建立确定性 baseline。

## 3. 结构优先切分

更合理顺序：

```text
document
  -> section headings
  -> paragraphs
  -> sentences
  -> only then hard length limit
```

论文摘要可保留 Objective/Methods/Results/Conclusion；指南可以保留章节名和建议段落。但标题 metadata 不一定需要重复
写进每个 chunk 文本，可以在检索拼接或 embedding 输入中有策略地加入。

## 4. overlap

假设：

```text
chunk 1: A B C D
chunk 2: D E F G
```

重叠 D 可以保留边界上下文，但代价是：

- 索引变大；
- embedding 计算增加；
- 相邻 chunk 高度相似；
- top-k 多样性下降。

第一次实验用两个方案比较，不寻找“万能 overlap”。记录：

- 平均 chunks/document；
- top-k 中同源相邻 chunk 比例；
- Hit@k；
- 上下文完整度人工判断。

## 5. token 长度

模型限制通常以 token 计算，字符只是粗略近似。BGE-M3 支持较长输入不代表每个 chunk 都应接近上限：

- 长输入编码更慢；
- 检索粒度更粗；
- padding/batching 效率降低；
- 医学摘要通常无需超长 chunk。

应同时记录字符数和 tokenizer token 数。超长输入要明确截断或再切分，不能让库静默截断后仍以为全文被索引。

## 6. embedding 是什么

embedding 函数把文本映射到向量：

```text
f(text) -> [x1, x2, ..., xd]
```

语义相近文本希望在向量空间中更接近。注意：

- 向量不是事实数据库；
- 相似不等于蕴含；
- 高相似度不保证来源可靠；
- 模型无法自动理解你的许可和白名单；
- 分数只在相同模型、相同处理和相同度量下比较。

## 7. 真实模型候选示例：BGE-M3

- dense：每段文本形成一个稠密向量，适合语义检索；
- lexical：生成词项权重，适合稀疏词法匹配；
- multi-vector：保留 token 级多向量交互。

如果后续选择 BGE-M3，第一步也只使用 dense，原因：

- 容易建立最小闭环；
- 能与独立 BM25 baseline 清楚比较；
- 避免把三种模式、融合权重和 rerank 一次混入；
- 失败时可定位是数据、chunk、dense 表示还是检索问题。

## 8. 编码 smoke test

教学思路：

```python
sentences = [
    "Exercise may improve glycemic control in adults with type 2 diabetes.",
    "Physical activity can support blood glucose management in type 2 diabetes.",
    "Astronomers observed a distant galaxy.",
]

output = model.encode(sentences)
vectors = output["dense_vecs"]

assert vectors.shape[0] == 3
assert vectors.shape[1] > 0
assert all_finite(vectors)
```

再计算：

```text
similarity(sentence 1, sentence 2)
  >
similarity(sentence 1, sentence 3)
```

这只是 smoke，不是模型质量评估。三句话通过不能证明医学检索准确。

## 9. 向量归一化

向量 `x` 的 L2 norm：

```text
||x|| = sqrt(x1² + x2² + ... + xd²)
```

归一化：

```text
x_normalized = x / ||x||
```

对于单位向量，cosine similarity 与 inner product 等价。是否由模型库自动归一化必须查 API 与实际输出，不能凭经验
假设。索引和 query 要使用相同处理。

## 10. cosine similarity

公式：

```text
cosine_similarity(a, b) = (a · b) / (||a|| ||b||)
```

它比较方向，不直接受向量长度影响。

pgvector 的 `<=>` 返回 cosine distance：

```text
cosine_distance = 1 - cosine_similarity
```

因此：

- distance 越小越相似；
- similarity 越大越相似；
- SQL 使用 `ORDER BY embedding <=> query LIMIT k`；
- 不要一会儿把 distance 当 score，一会儿把 similarity 当 score。

建议 API 返回：

```json
{
  "distance_metric": "cosine",
  "distance": 0.18
}
```

或明确返回 `similarity`，不要用含糊字段 `score`。

## 11. L2 与 inner product

### L2 distance

欧氏距离：

```text
sqrt(sum((ai - bi)²))
```

### Inner product

```text
a · b = sum(ai * bi)
```

不同模型训练目标可能匹配不同度量。选择依据是模型说明和评估，不是“cosine 最流行”。

## 12. batch

批量编码提高吞吐，但 batch 过大可能耗尽内存。记录：

- batch size；
- 最大 token 长度；
- device；
- dtype；
- 文档数；
- 总耗时与每 chunk 耗时；
- 冷启动是否包含模型下载。

Apple Silicon/CPU 环境对 FP16 支持和性能表现不同。先用 FP32 小 batch 验证正确性，再用实测决定优化。

## 13. embedding cache

cache key 至少包括：

```text
text checksum
  + model/revision
  + preprocessing version
  + normalization setting
```

只按文本 hash 缓存会在模型升级后错误复用旧向量。

cache 中不应出现未经授权的敏感文本；本项目根本不允许真实患者资料进入流程。

## 14. chunk 去重与结果多样性

索引前可用 checksum 去除完全重复 chunk。查询后还可以：

- 每个 source 限制返回数量；
- 合并相邻 chunk；
- 检测高重叠；
- 后续使用 MMR 等策略。

第 6 周先记录问题，不提前实现复杂 rerank。最小规则可以是 top-k 结果同时报告 `source_id` 分布。

## 15. 停下来想一想

1. 一个 embedding 模型支持长输入，为什么仍要 chunk？
2. 两个向量维度相同，为什么不一定能比较？
3. cosine distance 0.1 与 0.7 哪个更相似？
4. overlap 提高上下文后为什么可能降低 top-k 多样性？
5. embedding cache 为什么必须包含模型 revision？

## 本课掌握标准

能解释并手算小向量的 cosine；能设计确定性 chunk baseline、两组参数对比和 embedding smoke；能明确记录模型、
revision、预处理、维度、距离与 batch 配置。
