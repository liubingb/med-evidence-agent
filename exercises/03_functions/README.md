# 03 函数

目标：掌握参数、返回值、类型标注、默认值、`*args`、函数作为参数、闭包和简单 `lambda`。

## 运行

```bash
uv run python exercises/03_functions/practice.py
```

## 重点

- 一个函数只解决一个清晰问题。
- 参数和返回值都写类型标注。
- `*validators` 接收任意数量的校验函数。
- `make_min_year_validator()` 返回函数并记住年份，是闭包。
- `Callable[[Source], bool]` 表示“接收 Source、返回 bool 的函数”。
- 复杂逻辑写普通函数；`lambda` 只用于短小的一次性表达式。

## 自己再练一下

1. 编写 `has_keyword(keyword)`，返回一个标题关键词校验函数。
2. 让 `filter_sources()` 支持最多返回多少条。
3. 使用 `**options` 接收格式化配置，然后解释它和普通字典的区别。

验收：能组合公开性、来源类型和年份三个校验函数得到正确结果。
