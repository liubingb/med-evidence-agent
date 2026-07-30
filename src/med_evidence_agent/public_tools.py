"""主项目公开资料工具注册入口。"""

from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import BaseModel

from med_evidence_agent.pubmed_client import PubMedClient
from med_evidence_agent.tool_calling import (
    GET_SOURCE_METADATA_TOOL_NAME,
    SEARCH_PUBMED_TOOL_NAME,
    SEARCH_TRIALS_TOOL_NAME,
    GetSourceMetadataArgs,
    SearchPubMedArgs,
    SearchTrialsArgs,
)
from med_evidence_agent.tool_errors import ToolUnavailableError
from med_evidence_agent.tool_registry import ToolDefinition, ToolRegistry


def build_public_tool_registry(
    *,
    pubmed_client: PubMedClient | None = None,
    pubmed_handler_timeout_seconds: float = 25.0,
) -> ToolRegistry:
    """注册真实 PubMed 搜索和仍待实现的其他公开资料工具。"""
    client = pubmed_client or PubMedClient()
    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name=SEARCH_PUBMED_TOOL_NAME,
            arguments_model=SearchPubMedArgs,
            handler=_search_pubmed_handler(client),
            timeout_seconds=pubmed_handler_timeout_seconds,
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


def _unavailable_handler(
    tool_name: str,
) -> Callable[[BaseModel], Awaitable[dict[str, Any]]]:
    async def handler(arguments: BaseModel) -> dict[str, Any]:
        del arguments
        raise ToolUnavailableError(tool_name)

    return handler
