"""主项目公开资料工具注册入口。"""

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from med_evidence_agent.pubmed_client import PubMedClient
from med_evidence_agent.retrieval_service import (
    HybridRetrievalQuery,
    HybridRetrievalService,
    RetrievalServiceError,
)
from med_evidence_agent.tool_calling import (
    GET_SOURCE_METADATA_TOOL_NAME,
    SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
    SEARCH_PUBMED_TOOL_NAME,
    SEARCH_TRIALS_TOOL_NAME,
    GetSourceMetadataArgs,
    SearchLocalEvidenceArgs,
    SearchPubMedArgs,
    SearchTrialsArgs,
)
from med_evidence_agent.tool_errors import LocalEvidenceRetrievalError, ToolUnavailableError
from med_evidence_agent.tool_registry import ToolDefinition, ToolRegistry


def build_public_tool_registry(
    *,
    pubmed_client: PubMedClient | None = None,
    pubmed_handler_timeout_seconds: float = 25.0,
    local_corpus_path: str | Path | None = None,
    local_retrieval_service: HybridRetrievalService | None = None,
) -> ToolRegistry:
    """注册真实 PubMed、本地语料检索和仍待实现的公开资料工具。"""
    if local_corpus_path is not None and local_retrieval_service is not None:
        raise ValueError("local_corpus_path 与 local_retrieval_service 不能同时提供")

    client = pubmed_client or PubMedClient()
    local_retrieval_error: RetrievalServiceError | None = None
    if local_retrieval_service is None and local_corpus_path is not None:
        try:
            local_retrieval_service = HybridRetrievalService.from_corpus_jsonl(local_corpus_path)
        except RetrievalServiceError as error:
            local_retrieval_error = error

    registry = ToolRegistry()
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

    for name, arguments_model in (
        (SEARCH_TRIALS_TOOL_NAME, SearchTrialsArgs),
        (GET_SOURCE_METADATA_TOOL_NAME, GetSourceMetadataArgs),
    ):
        registry.register(
            ToolDefinition(
                name=name,
                arguments_model=arguments_model,
                handler=_unavailable_handler(name),
            )
        )
    return registry


def _search_pubmed_handler(
    client: PubMedClient,
) -> Callable[[SearchPubMedArgs], Awaitable[dict[str, Any]]]:
    async def handler(arguments: SearchPubMedArgs) -> dict[str, Any]:
        result = await client.search(arguments.query, limit=arguments.limit)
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


def _unavailable_handler(
    tool_name: str,
) -> Callable[[BaseModel], Awaitable[dict[str, Any]]]:
    async def handler(arguments: BaseModel) -> dict[str, Any]:
        del arguments
        raise ToolUnavailableError(tool_name)

    return handler
