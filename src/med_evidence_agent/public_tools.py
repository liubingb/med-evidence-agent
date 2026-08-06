"""主项目公开资料工具注册入口。"""

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from med_evidence_agent.clinical_trials_client import ClinicalTrialsClient
from med_evidence_agent.online_rag import OnlinePubMedRagService, OnlineRagError
from med_evidence_agent.pubmed_client import PubMedClient
from med_evidence_agent.retrieval_service import (
    HybridRetrievalQuery,
    HybridRetrievalService,
    RetrievalServiceError,
)
from med_evidence_agent.tool_calling import (
    GET_SOURCE_METADATA_TOOL_NAME,
    SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
    SEARCH_PUBMED_RAG_TOOL_NAME,
    SEARCH_PUBMED_TOOL_NAME,
    SEARCH_TRIALS_TOOL_NAME,
    GetSourceMetadataArgs,
    SearchLocalEvidenceArgs,
    SearchPubMedArgs,
    SearchPubMedRagArgs,
    SearchTrialsArgs,
)
from med_evidence_agent.tool_errors import (
    LocalEvidenceRetrievalError,
    OnlineEvidenceRetrievalError,
    ToolUnavailableError,
)
from med_evidence_agent.tool_registry import ToolDefinition, ToolRegistry


def build_public_tool_registry(
    *,
    pubmed_client: PubMedClient | None = None,
    pubmed_handler_timeout_seconds: float = 25.0,
    clinical_trials_client: ClinicalTrialsClient | None = None,
    clinical_trials_handler_timeout_seconds: float = 12.0,
    source_metadata_handler_timeout_seconds: float = 12.0,
    local_corpus_path: str | Path | None = None,
    local_retrieval_service: HybridRetrievalService | None = None,
) -> ToolRegistry:
    """注册真实 PubMed、ClinicalTrials.gov、本地检索与来源详情工具。"""
    if local_corpus_path is not None and local_retrieval_service is not None:
        raise ValueError("local_corpus_path 与 local_retrieval_service 不能同时提供")

    client = pubmed_client or PubMedClient()
    trials_client = clinical_trials_client or ClinicalTrialsClient()
    local_retrieval_error: RetrievalServiceError | None = None
    if local_retrieval_service is None and local_corpus_path is not None:
        try:
            local_retrieval_service = HybridRetrievalService.from_corpus_jsonl(local_corpus_path)
        except RetrievalServiceError as error:
            local_retrieval_error = error

    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name=SEARCH_TRIALS_TOOL_NAME,
            arguments_model=SearchTrialsArgs,
            handler=_search_trials_handler(trials_client),
            timeout_seconds=clinical_trials_handler_timeout_seconds,
        )
    )
    registry.register(
        ToolDefinition(
            name=SEARCH_PUBMED_TOOL_NAME,
            arguments_model=SearchPubMedArgs,
            handler=_search_pubmed_handler(client),
            timeout_seconds=pubmed_handler_timeout_seconds,
        )
    )
    registry.register(
        ToolDefinition(
            name=SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
            arguments_model=SearchLocalEvidenceArgs,
            handler=_local_evidence_handler(
                local_retrieval_service,
                initialization_error=local_retrieval_error,
            ),
        )
    )

    registry.register(
        ToolDefinition(
            name=GET_SOURCE_METADATA_TOOL_NAME,
            arguments_model=GetSourceMetadataArgs,
            handler=_source_metadata_handler(client, trials_client),
            timeout_seconds=source_metadata_handler_timeout_seconds,
        )
    )
    return registry


def build_online_pubmed_rag_registry(
    service: OnlinePubMedRagService,
    *,
    handler_timeout_seconds: float = 25.0,
) -> ToolRegistry:
    """注册只供 ``/analyze/online`` 使用的请求级临时 Online RAG 工具。"""
    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name=SEARCH_PUBMED_RAG_TOOL_NAME,
            arguments_model=SearchPubMedRagArgs,
            handler=_online_pubmed_rag_handler(service),
            timeout_seconds=handler_timeout_seconds,
        )
    )
    return registry


def _online_pubmed_rag_handler(
    service: OnlinePubMedRagService,
) -> Callable[[SearchPubMedRagArgs], Awaitable[dict[str, Any]]]:
    async def handler(arguments: SearchPubMedRagArgs) -> dict[str, Any]:
        try:
            result = await service.search(arguments.query)
        except OnlineRagError as error:
            raise OnlineEvidenceRetrievalError(
                error.status,
                tool_name=SEARCH_PUBMED_RAG_TOOL_NAME,
            ) from error
        return result.model_dump(mode="json")

    return handler


def _search_pubmed_handler(
    client: PubMedClient,
) -> Callable[[SearchPubMedArgs], Awaitable[dict[str, Any]]]:
    async def handler(arguments: SearchPubMedArgs) -> dict[str, Any]:
        result = await client.search(arguments.query, limit=arguments.limit)
        return result.model_dump(mode="json")

    return handler


def _search_trials_handler(
    client: ClinicalTrialsClient,
) -> Callable[[SearchTrialsArgs], Awaitable[dict[str, Any]]]:
    async def handler(arguments: SearchTrialsArgs) -> dict[str, Any]:
        result = await client.search(
            arguments.condition,
            status=arguments.status,
            limit=arguments.limit,
        )
        return result.model_dump(mode="json")

    return handler


def _local_evidence_handler(
    service: HybridRetrievalService | None,
    *,
    initialization_error: RetrievalServiceError | None,
) -> Callable[[SearchLocalEvidenceArgs], Awaitable[dict[str, Any]]]:
    async def handler(arguments: SearchLocalEvidenceArgs) -> dict[str, Any]:
        if initialization_error is not None:
            raise LocalEvidenceRetrievalError(
                initialization_error.status,
                tool_name=SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
            )
        if service is None:
            raise ToolUnavailableError(SEARCH_LOCAL_EVIDENCE_TOOL_NAME)

        try:
            result = service.search(
                HybridRetrievalQuery(query=arguments.query, limit=arguments.limit)
            )
        except RetrievalServiceError as error:
            raise LocalEvidenceRetrievalError(
                error.status,
                tool_name=SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
            ) from error
        return result.model_dump(mode="json")

    return handler


def _source_metadata_handler(
    pubmed_client: PubMedClient,
    clinical_trials_client: ClinicalTrialsClient,
) -> Callable[[GetSourceMetadataArgs], Awaitable[dict[str, Any]]]:
    async def handler(arguments: GetSourceMetadataArgs) -> dict[str, Any]:
        if arguments.source_id.startswith("PMID-"):
            record = await pubmed_client.get_by_source_id(arguments.source_id)
        else:
            record = await clinical_trials_client.get_by_source_id(arguments.source_id)
        return record.model_dump(mode="json")

    return handler
