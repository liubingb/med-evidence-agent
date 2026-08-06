"""FastAPI lifespan 共享的检索索引、PubMed 限速与公开 HTTP 资源。"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from typing import Any, ClassVar

import httpx

from med_evidence_agent.agent_model import AgentModelWorkflow, DeepSeekAgentModel
from med_evidence_agent.agent_service import AgentAnalyzer, RecordedDecisionModel
from med_evidence_agent.analyzer import AsyncDailyTokenBudgetGate
from med_evidence_agent.clinical_trials_client import ClinicalTrialsClient
from med_evidence_agent.online_rag import OnlinePubMedRagService
from med_evidence_agent.public_tools import (
    build_online_pubmed_rag_registry,
    build_public_tool_registry,
)
from med_evidence_agent.pubmed_client import (
    NCBI_REQUESTS_PER_SECOND_WITHOUT_API_KEY,
    PubMedClient,
    PubMedRequestRateLimiter,
)
from med_evidence_agent.rate_limit import AsyncSlidingWindowRateLimiter
from med_evidence_agent.retrieval_service import HybridRetrievalService, RetrievalServiceError
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.settings import Settings
from med_evidence_agent.tool_registry import ToolRegistry


class RuntimeStartupError(RuntimeError):
    """应用共享资源无法安全初始化。"""

    status: ClassVar[str] = "runtime_startup_failed"

    def __init__(self, status: str | None = None) -> None:
        self.status = status or type(self).status
        super().__init__("应用运行资源初始化失败")

    def to_record(self) -> dict[str, Any]:
        return {"status": self.status, "error_type": type(self).__name__}


@dataclass(frozen=True, slots=True)
class RuntimeResources:
    """在 lifespan 内共享索引、注册表、限速器和 HTTP clients。"""

    settings: Settings
    registry: ToolRegistry
    online_pubmed_registry: ToolRegistry
    retrieval_service: HybridRetrievalService
    deepseek_budget_gate: AsyncDailyTokenBudgetGate
    pubmed_rate_limiter: PubMedRequestRateLimiter
    pubmed_http_client: httpx.AsyncClient
    clinical_trials_http_client: httpx.AsyncClient

    def create_analyzer(self) -> AgentAnalyzer:
        """为单个请求创建隔离的模型状态，并复用共享工具资源。"""
        recorder = RunRecorder(self.settings.deepseek_run_log_path)
        model = RecordedDecisionModel(
            client=DeepSeekAgentModel(self.settings),
            recorder=recorder,
            budget_gate=self.deepseek_budget_gate,
        )
        return AgentAnalyzer(model=model, registry=self.registry, recorder=recorder)

    def create_online_pubmed_analyzer(self) -> AgentAnalyzer:
        """创建固定执行一次在线 PubMed 检索后结束的请求级 Analyzer。"""
        recorder = RunRecorder(self.settings.deepseek_run_log_path)
        model = RecordedDecisionModel(
            client=DeepSeekAgentModel(
                self.settings,
                workflow=AgentModelWorkflow.ONLINE_PUBMED,
            ),
            recorder=recorder,
            budget_gate=self.deepseek_budget_gate,
        )
        return AgentAnalyzer(
            model=model,
            registry=self.online_pubmed_registry,
            recorder=recorder,
            max_model_turns=2,
        )


@asynccontextmanager
async def runtime_resource_context(
    *,
    settings: Settings | None = None,
    pubmed_http_client: httpx.AsyncClient | None = None,
    clinical_trials_http_client: httpx.AsyncClient | None = None,
    retrieval_service: HybridRetrievalService | None = None,
    pubmed_rate_limiter: PubMedRequestRateLimiter | None = None,
) -> AsyncIterator[RuntimeResources]:
    """构造一次共享资源；初始化失败或 shutdown 时可靠关闭 HTTP clients。"""
    configured = settings or Settings.from_env()
    async with AsyncExitStack() as stack:
        shared_pubmed_http_client = pubmed_http_client or httpx.AsyncClient(
            timeout=configured.pubmed_timeout_seconds
        )
        shared_trials_http_client = clinical_trials_http_client or httpx.AsyncClient(
            timeout=configured.clinical_trials_timeout_seconds
        )
        await stack.enter_async_context(shared_pubmed_http_client)
        await stack.enter_async_context(shared_trials_http_client)

        try:
            shared_retrieval_service = retrieval_service or (
                HybridRetrievalService.from_corpus_jsonl(configured.local_evidence_corpus_path)
            )
        except RetrievalServiceError as error:
            raise RuntimeStartupError(error.status) from None

        shared_pubmed_rate_limiter = pubmed_rate_limiter or AsyncSlidingWindowRateLimiter(
            max_requests=NCBI_REQUESTS_PER_SECOND_WITHOUT_API_KEY,
            window_seconds=1.0,
        )
        shared_deepseek_budget_gate = AsyncDailyTokenBudgetGate(
            recorder=RunRecorder(configured.deepseek_run_log_path),
            token_budget=configured.deepseek_daily_token_budget,
        )

        shared_pubmed_client = PubMedClient(
            http_client=shared_pubmed_http_client,
            base_url=configured.pubmed_base_url,
            timeout_seconds=configured.pubmed_timeout_seconds,
            tool_name=configured.pubmed_tool_name,
            email=configured.pubmed_email,
            rate_limiter=shared_pubmed_rate_limiter,
        )
        registry = build_public_tool_registry(
            pubmed_client=shared_pubmed_client,
            pubmed_handler_timeout_seconds=(configured.pubmed_timeout_seconds * 2) + 1,
            clinical_trials_client=ClinicalTrialsClient(
                http_client=shared_trials_http_client,
                base_url=configured.clinical_trials_base_url,
                timeout_seconds=configured.clinical_trials_timeout_seconds,
            ),
            clinical_trials_handler_timeout_seconds=(
                configured.clinical_trials_timeout_seconds + 1
            ),
            source_metadata_handler_timeout_seconds=(
                max(
                    configured.pubmed_timeout_seconds,
                    configured.clinical_trials_timeout_seconds,
                )
                + 1
            ),
            local_retrieval_service=shared_retrieval_service,
        )
        online_pubmed_registry = build_online_pubmed_rag_registry(
            OnlinePubMedRagService(shared_pubmed_client),
            handler_timeout_seconds=(configured.pubmed_timeout_seconds * 2) + 1,
        )
        yield RuntimeResources(
            settings=configured,
            registry=registry,
            online_pubmed_registry=online_pubmed_registry,
            retrieval_service=shared_retrieval_service,
            deepseek_budget_gate=shared_deepseek_budget_gate,
            pubmed_rate_limiter=shared_pubmed_rate_limiter,
            pubmed_http_client=shared_pubmed_http_client,
            clinical_trials_http_client=shared_trials_http_client,
        )
