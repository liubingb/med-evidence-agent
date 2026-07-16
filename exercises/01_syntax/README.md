# 01 基础语法

目标：使用变量、字符串、条件、循环、函数、列表和 f-string，把原始公开医学检索主题清洗为统一格式。

## 运行

```bash
uv run python exercises/01_syntax/practice.py
```

## 代码中包含的例子

- `strip()`、`split()`、`join()`：清理连续空白。
- `if / elif / else`：按关键词判断问题类型。
- `for`、`continue`、`enumerate()`：批量处理并编号输出。
- `all()`：检查模拟敏感词是否都未出现。
- f-string：生成日志友好的检索表达式。
- `if __name__ == "__main__"`：区分“直接运行”和“被其他模块导入”。

## 自己再练一下

1. 给 `classify_topic()` 增加 `systematic_review` 类型。
2. 增加英文主题并传入 `language="en"`。
3. 统计被空值和安全规则分别过滤了多少条。

验收：运行脚本无错误；能够解释为什么患者信息样例不会进入结果。
