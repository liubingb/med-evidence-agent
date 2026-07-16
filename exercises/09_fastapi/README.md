# 09 FastAPI

目标：理解路由、请求与响应模型、依赖注入、异常映射和异步接口。

## 直接运行本地演示

```bash
uv run python exercises/09_fastapi/practice.py
```

脚本使用 `ASGITransport` 在进程内请求接口，不监听端口。

## 启动开发服务器

```bash
uv run uvicorn practice:app --app-dir exercises/09_fastapi --reload
```

然后访问 `http://127.0.0.1:8000/docs` 查看自动生成的接口页面。

## 重点

- 路由函数只处理 HTTP 边界，业务逻辑放到服务类。
- 请求与响应都使用 Pydantic 模型。
- `Depends` 让服务可替换、可测试。
- 业务异常转换为明确 HTTP 状态码。
- 当前示例只使用规则模拟分析，不调用模型。

## 自己再练一下

1. 增加 `/version` 接口。
2. 使用 `app.dependency_overrides` 注入一个失败 Analyzer。
3. 让空输入由 Pydantic 自动返回 422。

验收：`/health` 返回 200；公开主题返回结构化结果；模拟敏感输入返回 400。
