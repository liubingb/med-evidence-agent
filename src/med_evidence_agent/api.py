"""公开医学证据结构化与有界 Agent Loop 的 FastAPI 接口。"""

from inspect import isawaitable
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from med_evidence_agent.agent_model import DeepSeekAgentModel
from med_evidence_agent.agent_service import (
    AgentAnalysisResult,
    AgentAnalyzer,
    RecordedDecisionModel,
)
from med_evidence_agent.analyzer import DailyTokenBudget, EvidenceAnalyzer
from med_evidence_agent.clinical_trials_client import ClinicalTrialsClient
from med_evidence_agent.deepseek_client import DeepSeekClient
from med_evidence_agent.errors import (
    DailyTokenBudgetExceeded,
    DeepSeekClientError,
    DeepSeekTimeoutError,
)
from med_evidence_agent.models import EvidenceQueryResult
from med_evidence_agent.public_tools import build_public_tool_registry
from med_evidence_agent.pubmed_client import PubMedClient
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.settings import Settings

app = FastAPI(title="Medical Evidence Agent", version="0.1.0")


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


def get_analyzer() -> AgentAnalyzer:
    """构造每个请求独立的异步 Agent 服务。"""
    settings = Settings.from_env()
    recorder = RunRecorder(settings.deepseek_run_log_path)
    budget = DailyTokenBudget(recorder, settings.deepseek_daily_token_budget)
    model = RecordedDecisionModel(
        client=DeepSeekAgentModel(settings),
        recorder=recorder,
        budget=budget,
    )
    return AgentAnalyzer(
        model=model,
        registry=build_public_tool_registry(
            pubmed_client=PubMedClient(
                base_url=settings.pubmed_base_url,
                timeout_seconds=settings.pubmed_timeout_seconds,
                tool_name=settings.pubmed_tool_name,
                email=settings.pubmed_email,
            ),
            pubmed_handler_timeout_seconds=(settings.pubmed_timeout_seconds * 2) + 1,
            clinical_trials_client=ClinicalTrialsClient(
                base_url=settings.clinical_trials_base_url,
                timeout_seconds=settings.clinical_trials_timeout_seconds,
            ),
            clinical_trials_handler_timeout_seconds=(settings.clinical_trials_timeout_seconds + 1),
            source_metadata_handler_timeout_seconds=(
                max(
                    settings.pubmed_timeout_seconds,
                    settings.clinical_trials_timeout_seconds,
                )
                + 1
            ),
            local_corpus_path=settings.local_evidence_corpus_path,
        ),
        recorder=recorder,
    )


def get_structured_analyzer() -> EvidenceAnalyzer:
    """保留 Sprint 01 单轮结构化能力，供 ``/structure`` 使用。"""
    settings = Settings.from_env()
    recorder = RunRecorder(settings.deepseek_run_log_path)
    return EvidenceAnalyzer(
        client=DeepSeekClient(settings),
        recorder=recorder,
        budget=DailyTokenBudget(recorder, settings.deepseek_daily_token_budget),
    )


def _safe_error_detail(error: DeepSeekClientError) -> dict[str, object]:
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


@app.post("/analyze", response_model=AgentAnalysisResult | EvidenceQueryResult)
async def analyze(
    request: AnalyzeRequest,
    analyzer: Annotated[AgentAnalyzer, Depends(get_analyzer)],
) -> AgentAnalysisResult | EvidenceQueryResult:
    try:
        result = analyzer.analyze(request.topic)
        return await result if isawaitable(result) else result
    except DailyTokenBudgetExceeded as error:
        raise HTTPException(status_code=429, detail=_safe_error_detail(error)) from error
    except DeepSeekTimeoutError as error:
        raise HTTPException(status_code=504, detail=_safe_error_detail(error)) from error
    except DeepSeekClientError as error:
        raise HTTPException(status_code=502, detail=_safe_error_detail(error)) from error


@app.post("/structure", response_model=EvidenceQueryResult)
def structure(
    request: AnalyzeRequest,
    analyzer: Annotated[EvidenceAnalyzer, Depends(get_structured_analyzer)],
) -> EvidenceQueryResult:
    """保留不调用工具的单轮结构化入口。"""
    try:
        return analyzer.analyze(request.topic)
    except DailyTokenBudgetExceeded as error:
        raise HTTPException(status_code=429, detail=_safe_error_detail(error)) from error
    except DeepSeekTimeoutError as error:
        raise HTTPException(status_code=504, detail=_safe_error_detail(error)) from error
    except DeepSeekClientError as error:
        raise HTTPException(status_code=502, detail=_safe_error_detail(error)) from error
