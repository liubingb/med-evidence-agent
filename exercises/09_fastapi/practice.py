"""09 FastAPI：健康检查、请求/响应模型、依赖注入和本地 ASGI 调用。"""

from __future__ import annotations

import asyncio
from typing import Annotated, Literal

import httpx
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="Medical Evidence Exercise API", version="0.1.0")


class HealthResponse(BaseModel):
    status: Literal["ok"]


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question: str = Field(min_length=4, max_length=500)


class AnalyzeResponse(BaseModel):
    research_topic: str
    question_type: Literal["guideline_search", "paper_search", "trial_search"]
    search_keywords: list[str]
    disclaimer: str


class UnsafeInputError(ValueError):
    """教学用的最小安全边界错误。"""


class Analyzer:
    """服务类使用模拟规则，不调用真实模型。"""

    async def analyze(self, question: str) -> AnalyzeResponse:
        if any(word in question for word in ("患者姓名", "身份证", "公司内部")):
            raise UnsafeInputError("只允许公开或模拟资料主题")

        question_type = "guideline_search" if "指南" in question else "paper_search"
        return AnalyzeResponse(
            research_topic=question,
            question_type=question_type,
            search_keywords=[question, "public evidence"],
            disclaimer="仅整理公开证据，不提供诊断或个体化治疗建议。",
        )


def get_analyzer() -> Analyzer:
    """依赖提供函数；测试时可以通过 app.dependency_overrides 替换。"""

    return Analyzer()


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(
    request: AnalyzeRequest,
    analyzer: Annotated[Analyzer, Depends(get_analyzer)],
) -> AnalyzeResponse:
    try:
        return await analyzer.analyze(request.question)
    except UnsafeInputError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


async def main() -> None:
    """通过 ASGITransport 在进程内调用应用，不启动端口。"""

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://exercise.test") as client:
        health_response = await client.get("/health")
        print("GET /health", health_response.status_code, health_response.json())

        valid_response = await client.post(
            "/analyze",
            json={"question": "2 型糖尿病运动干预公开指南"},
        )
        print("POST /analyze", valid_response.status_code, valid_response.json())

        rejected_response = await client.post(
            "/analyze",
            json={"question": "患者姓名 张三 的公司内部资料"},
        )
        print("POST /analyze unsafe", rejected_response.status_code, rejected_response.json())


if __name__ == "__main__":
    asyncio.run(main())
