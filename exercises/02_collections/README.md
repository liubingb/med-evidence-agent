# 02 数据容器

目标：使用 `list`、`tuple`、`set`、`dict`、`Counter`、`defaultdict`、推导式和排序处理公开来源元数据。

## 运行

```bash
uv run python exercises/02_collections/practice.py
```

## 选择容器的简单原则

- `list`：有顺序、允许重复，适合搜索结果列表。
- `tuple`：固定且不希望修改，适合允许值集合。
- `set`：快速去重和成员判断，适合标签集合。
- `dict`：键值映射，适合 JSON 对象和按 ID 查询。
- `Counter`：计数。
- `defaultdict(list)`：分组。

## 自己再练一下

1. 统计每个标签出现次数。
2. 按 `source_type` 分组后，让每组内部按年份排序。
3. 同名来源重复时只保留年份更新的一条。

验收：能输出类型计数、去重标签、分组结果和最近来源列表。
