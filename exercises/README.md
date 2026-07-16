# Python 单项练习

这套练习不是完整 Python 语法百科，而是为后续 AI Agent 项目挑出的高频知识。示例全部使用公开或模拟医学主题；HTTP 示例不访问真实网络。

## 推荐顺序

| 序号 | 主题 | 主要能力 | 运行方式 |
| --- | --- | --- | --- |
| 01 | [基础语法](01_syntax/README.md) | 字符串、条件、循环、格式化 | `uv run python exercises/01_syntax/practice.py` |
| 02 | [数据容器](02_collections/README.md) | list、set、dict、统计、分组 | `uv run python exercises/02_collections/practice.py` |
| 03 | [函数](03_functions/README.md) | 类型标注、高阶函数、闭包 | `uv run python exercises/03_functions/practice.py` |
| 04 | [面向对象](04_oop/README.md) | dataclass、枚举、状态、继承 | `uv run python exercises/04_oop/practice.py` |
| 05 | [异常、模块与 JSON](05_exceptions_modules/README.md) | 自定义异常、文件、模块拆分 | `uv run python exercises/05_exceptions_modules/practice.py` |
| 06 | [asyncio](06_asyncio/README.md) | 并发、超时、TaskGroup、限流 | `uv run python exercises/06_asyncio/practice.py` |
| 07 | [HTTPX](07_http_api/README.md) | HTTP、超时、有限重试、MockTransport | `uv run python exercises/07_http_api/practice.py` |
| 08 | [Pydantic v2](08_pydantic/README.md) | 数据合同、JSON 校验、错误处理 | `uv run python exercises/08_pydantic/practice.py` |
| 09 | [FastAPI](09_fastapi/README.md) | 路由、模型、依赖注入、异常 | `uv run python exercises/09_fastapi/practice.py` |
| 10 | [pytest](10_pytest/README.md) | fixture、参数化、mock、异步测试 | `uv run pytest exercises/10_pytest -v` |

## 一键检查

运行前 9 个可执行示例：

```bash
uv run python exercises/run_all.py
```

运行 pytest 专项练习：

```bash
uv run pytest exercises/10_pytest -v
```

检查代码风格：

```bash
uv run ruff check exercises
uv run ruff format --check exercises
```

## 建议学习方法

1. 先直接运行，观察输入和输出。
2. 从 `main()` 开始读，再跳到它调用的函数，不需要第一遍从头逐行背。
3. 修改一个固定样例，预测输出后再运行。
4. 完成每个 README 的“自己再练一下”至少一题。
5. 看不懂的语法记到当月主题学习笔记，不把聊天当作唯一记录。
6. 单项练习可以留在这里；只有通过当前周提炼评审的可复用代码才进入 `src/med_evidence_agent/`。

## 目录约定

每个练习目录通常包含：

- `README.md`：学习重点、运行命令、加练题和验收标准。
- `practice.py`：带中文注释的可执行例子。
- `test_practice.py`：只有需要练 pytest 时才增加。

新增练习仍可使用：

```bash
uv run python scripts/new_exercise.py 11_new_topic "新主题"
```
