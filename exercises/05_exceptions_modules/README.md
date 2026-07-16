# 05 异常、模块与 JSON

目标：理解模块导入、自定义异常、异常链、文件上下文、JSON 读取与写入。

## 运行

```bash
uv run python exercises/05_exceptions_modules/practice.py
```

## 文件职责

- `evidence_io.py`：可复用的异常类型与 JSON 文件函数。
- `practice.py`：准备样例，调用模块并展示正常和异常路径。

## 异常处理原则

- 只捕获你能够处理的异常。
- 不写空的 `except:`，也不要静默吞掉错误。
- 自定义异常名称要表达业务含义。
- `raise NewError(...) from error` 保留根因。
- 日志不得包含密钥或敏感输入。

## 自己再练一下

1. 增加不允许的 `source_type` 校验。
2. 处理文件不存在，并给出友好提示。
3. 给每条记录增加可选的 `tags` 列表。

验收：合法 JSON 能读写；缺少字段和非法 JSON 会产生清晰、不同的错误。
