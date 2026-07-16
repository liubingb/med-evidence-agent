# 08 Pydantic v2

目标：使用 `BaseModel`、`Field`、`Literal`、嵌套模型、校验器、错误处理和序列化验证模型输出。

## 运行

```bash
uv run python exercises/08_pydantic/practice.py
```

## 重点

- `json.loads()` 只检查 JSON 语法；Pydantic 继续检查业务字段。
- `extra="forbid"` 防止模型偷偷多返回未定义字段。
- `Literal` 限制允许值。
- `Field` 限制长度和数值范围。
- `model_validate_json()` 直接验证 JSON 字符串。
- `ValidationError.errors()` 提供字段位置和错误类型。
- `model_dump(mode="json")` 生成可安全 JSON 序列化的数据。

更完整的中文笔记见 [`docs/learning-log/2026-07/2026-07-15-pydantic-v2.md`](../../docs/learning-log/2026-07/2026-07-15-pydantic-v2.md)。

## 自己再练一下

1. 删除一个必填字段，观察错误类型。
2. 把 `year` 改成字符串，并比较 `strict=True/False`。
3. 增加一个跨字段规则：`trial_search` 必须至少有一个 trial 来源。

验收：合法 JSON 变成模型对象；非法允许值、空数组和额外字段都会失败。
