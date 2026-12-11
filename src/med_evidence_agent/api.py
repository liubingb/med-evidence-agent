"""公开医学证据结构化与有界 Agent Loop 的 FastAPI 接口。"""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from inspect import isawaitable
from typing import Annotated, Literal

from fastapi import Body, Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from med_evidence_agent.agent_service import AgentAnalysisResult, AgentAnalyzer
from med_evidence_agent.analyzer import DailyTokenBudget, EvidenceAnalyzer
from med_evidence_agent.deepseek_client import DeepSeekClient
from med_evidence_agent.errors import (
    AgentDecisionErrorPersistenceError,
    AgentRunPersistenceError,
    BudgetRejectionPersistenceError,
    DailyTokenBudgetExceeded,
    DeepSeekClientError,
    DeepSeekTimeoutError,
    StructureModelErrorPersistenceError,
    StructureTokenUsagePersistenceError,
    TokenBudgetLedgerError,
    TokenUsagePersistenceError,
)
from med_evidence_agent.models import EvidenceQueryResult
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.runtime import RuntimeResources, runtime_resource_context
from med_evidence_agent.scope_policy import (
    OUT_OF_SCOPE_REFUSAL_CONTENT,
    is_obviously_out_of_scope,
)
from med_evidence_agent.settings import Settings

RuntimeContextFactory = Callable[[], AbstractAsyncContextManager[RuntimeResources]]
HEALTH_SCHEMA_VERSION = "health-v1"


class HealthResponse(BaseModel):
    """不读取配置或构造请求资源的最小就绪响应。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["health-v1"] = HEALTH_SCHEMA_VERSION
    status: Literal["ready"] = "ready"


class AnalyzeRequest(BaseModel):
    """只接受公开医学检索主题，不接受额外输入字段。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    topic: str = Field(min_length=3, max_length=500)

    @field_validator("topic")
    @classmethod
    def reject_private_or_personal_requests(cls, value: str) -> str:
        """在调用依赖前拒绝明显的私密资料和个体化诊疗请求。"""
        blocked_markers = (
            "患者姓名",
            "身份证",
            "真实病历",
            "检查单",
            "公司内部",
            "内部文档",
            "我的症状",
            "给我诊断",
            "我应该吃",
            "用药剂量",
            "治疗方案",
        )
        if any(marker in value for marker in blocked_markers):
            raise ValueError("只允许公开、授权或模拟的医学证据主题")
        return value


def get_runtime_resources(request: Request) -> RuntimeResources:
    """返回 lifespan 已初始化的共享资源。"""
    resources = getattr(request.app.state, "runtime_resources", None)
    if not isinstance(resources, RuntimeResources):
        raise HTTPException(status_code=503, detail={"status": "runtime_not_ready"})
    return resources


def get_analyzer(
    resources: Annotated[RuntimeResources, Depends(get_runtime_resources)],
) -> AgentAnalyzer:
    """为请求创建隔离的 Agent 状态，并复用 lifespan 只读资源。"""
    return resources.create_analyzer()


def get_online_pubmed_analyzer(
    resources: Annotated[RuntimeResources, Depends(get_runtime_resources)],
) -> AgentAnalyzer:
    """创建只允许真实 PubMed 检索的请求级 Agent。"""
    return resources.create_online_pubmed_analyzer()


def get_structured_analyzer() -> EvidenceAnalyzer:
    """保留 Sprint 01 单轮结构化能力，供 ``/structure`` 使用。"""
    settings = Settings.from_env()
    recorder = RunRecorder(settings.deepseek_run_log_path)
    return EvidenceAnalyzer(
        client=DeepSeekClient(settings),
        recorder=recorder,
        budget=DailyTokenBudget(recorder, settings.deepseek_daily_token_budget),
    )


def healthz(
    resources: Annotated[RuntimeResources, Depends(get_runtime_resources)],
) -> HealthResponse:
    """确认 lifespan 资源存在，但不构造请求级 analyzer。"""
    del resources
    return HealthResponse()


def _safe_error_detail(
    error: (
        DeepSeekClientError
        | AgentDecisionErrorPersistenceError
        | AgentRunPersistenceError
        | BudgetRejectionPersistenceError
        | StructureModelErrorPersistenceError
        | StructureTokenUsagePersistenceError
    ),
) -> dict[str, object]:
    """只返回稳定错误元数据，不回显上游消息、Prompt 或凭证。"""
    record = error.to_record()
    allowed_fields = {
        "status",
        "error_type",
        "status_code",
        "provider_error_code",
        "response_error_code",
        "timeout_seconds",
        "token_budget",
        "tokens_used",
        "request_id",
    }
    return {key: value for key, value in record.items() if key in allowed_fields}


async def analyze(
    request: AnalyzeRequest,
    analyzer: Annotated[AgentAnalyzer, Depends(get_analyzer)],
) -> AgentAnalysisResult | EvidenceQueryResult:
    if is_obviously_out_of_scope(request.topic):
        return AgentAnalysisResult(
            status="refuse",
            content=OUT_OF_SCOPE_REFUSAL_CONTENT,
            steps_used=0,
            model_call_count=0,
            tool_execution_count=0,
        )
    try:
        result = analyzer.analyze(request.topic)
        return await result if isawaitable(result) else result
    except AgentDecisionErrorPersistenceError as error:
        raise HTTPException(status_code=503, detail=_safe_error_detail(error)) from error
    except AgentRunPersistenceError as error:
        raise HTTPException(status_code=503, detail=_safe_error_detail(error)) from error
    except BudgetRejectionPersistenceError as error:
        raise HTTPException(status_code=503, detail=_safe_error_detail(error)) from error
    except TokenUsagePersistenceError as error:
        raise HTTPException(status_code=503, detail=_safe_error_detail(error)) from error
    except TokenBudgetLedgerError as error:
        raise HTTPException(status_code=503, detail=_safe_error_detail(error)) from error
    except DailyTokenBudgetExceeded as error:
        raise HTTPException(status_code=429, detail=_safe_error_detail(error)) from error
    except DeepSeekTimeoutError as error:
        raise HTTPException(status_code=504, detail=_safe_error_detail(error)) from error
    except DeepSeekClientError as error:
        raise HTTPException(status_code=502, detail=_safe_error_detail(error)) from error


async def analyze_online(
    request: Annotated[
        AnalyzeRequest,
        Body(
            openapi_examples={
                "pubmed_systematic_review": {
                    "summary": "PubMed 公开医学证据检索示例",
                    "description": "`topic` 用于填写希望检索的公开医学证据主题。",
                    "value": {"topic": "2 型糖尿病运动干预的系统综述公开证据"},
                },
            },
        ),
    ],
    analyzer: Annotated[AgentAnalyzer, Depends(get_online_pubmed_analyzer)],
) -> AgentAnalysisResult:
    """固定执行一次在线 PubMed 检索，再生成带可信 PMID 引用的终态。"""
    return await analyze(request, analyzer)


def structure(
    request: AnalyzeRequest,
    analyzer: Annotated[EvidenceAnalyzer, Depends(get_structured_analyzer)],
) -> EvidenceQueryResult:
    """保留不调用工具的单轮结构化入口。"""
    try:
        return analyzer.analyze(request.topic)
    except StructureTokenUsagePersistenceError as error:
        raise HTTPException(status_code=503, detail=_safe_error_detail(error)) from error
    except StructureModelErrorPersistenceError as error:
        raise HTTPException(status_code=503, detail=_safe_error_detail(error)) from error
    except BudgetRejectionPersistenceError as error:
        raise HTTPException(status_code=503, detail=_safe_error_detail(error)) from error
    except TokenBudgetLedgerError as error:
        raise HTTPException(status_code=503, detail=_safe_error_detail(error)) from error
    except DailyTokenBudgetExceeded as error:
        raise HTTPException(status_code=429, detail=_safe_error_detail(error)) from error
    except DeepSeekTimeoutError as error:
        raise HTTPException(status_code=504, detail=_safe_error_detail(error)) from error
    except DeepSeekClientError as error:
        raise HTTPException(status_code=502, detail=_safe_error_detail(error)) from error


def create_app(
    *,
    runtime_context_factory: RuntimeContextFactory = runtime_resource_context,
) -> FastAPI:
    """创建带显式 lifespan 资源所有权的 FastAPI 应用。"""

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        async with runtime_context_factory() as resources:
            application.state.runtime_resources = resources
            try:
                yield
            finally:
                del application.state.runtime_resources

    application = FastAPI(
        title="Medical Evidence Agent",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.get("/healthz", response_model=HealthResponse)(healthz)
    application.post(
        "/analyze",
        response_model=AgentAnalysisResult | EvidenceQueryResult,
    )(analyze)
    application.post("/analyze/online", response_model=AgentAnalysisResult)(analyze_online)
    application.post("/structure", response_model=EvidenceQueryResult)(structure)
    return application


app = create_app()
