"""Sprint 01 使用的确定性模拟公开医学资料工具。"""

import asyncio
from typing import Any

from med_evidence_agent.tool_calling import (
    GET_SOURCE_METADATA_TOOL_NAME,
    SEARCH_PUBMED_TOOL_NAME,
    SEARCH_TRIALS_TOOL_NAME,
    GetSourceMetadataArgs,
    SearchPubMedArgs,
    SearchTrialsArgs,
)
from med_evidence_agent.tool_registry import ToolDefinition, ToolRegistry


async def mock_search_pubmed(arguments: SearchPubMedArgs) -> dict[str, Any]:
    """返回自行编写的模拟 PubMed 记录，不访问任何外部服务。"""
    records = [
        {
            "source_id": "PMID-DEMO-001",
            "title": f"Simulated public evidence for {arguments.query}",
        },
        {
            "source_id": "PMID-DEMO-002",
            "title": f"Simulated review for {arguments.query}",
        },
    ]
    return {
        "query": arguments.query,
        "records": records[: arguments.limit],
        "is_mock": True,
    }


async def mock_search_trials(arguments: SearchTrialsArgs) -> dict[str, Any]:
    """返回自行编写的模拟临床试验登记，不访问任何外部服务。"""
    records = [
        {
            "source_id": "NCT-DEMO-001",
            "title": f"Simulated trial for {arguments.condition}",
            "status": arguments.status.value,
        },
        {
            "source_id": "NCT-DEMO-002",
            "title": f"Simulated registry study for {arguments.condition}",
            "status": arguments.status.value,
        },
    ]
    return {
        "condition": arguments.condition,
        "records": records[: arguments.limit],
        "is_mock": True,
    }


async def mock_get_source_metadata(arguments: GetSourceMetadataArgs) -> dict[str, Any]:
    """返回自行编写的模拟来源元数据，不查询真实 PMID 或 NCT。"""
    source_type = "pubmed" if arguments.source_id.startswith("PMID-") else "trial_registry"
    return {
        "source_id": arguments.source_id,
        "source_type": source_type,
        "title": f"Simulated metadata for {arguments.source_id}",
        "is_mock": True,
    }


async def mock_slow_search_pubmed(arguments: SearchPubMedArgs) -> dict[str, Any]:
    """故意等待，用于验证注册表能取消超时 handler。"""
    await asyncio.sleep(0.05)
    return await mock_search_pubmed(arguments)


def build_demo_tool_registry(*, simulate_pubmed_timeout: bool = False) -> ToolRegistry:
    """创建包含三个模拟公开医学资料工具的学习用注册表。"""
    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name=SEARCH_PUBMED_TOOL_NAME,
            arguments_model=SearchPubMedArgs,
            handler=(mock_slow_search_pubmed if simulate_pubmed_timeout else mock_search_pubmed),
            timeout_seconds=0.001 if simulate_pubmed_timeout else 1.0,
        )
    )
    registry.register(
        ToolDefinition(
            name=SEARCH_TRIALS_TOOL_NAME,
            arguments_model=SearchTrialsArgs,
            handler=mock_search_trials,
        )
    )
    registry.register(
        ToolDefinition(
            name=GET_SOURCE_METADATA_TOOL_NAME,
            arguments_model=GetSourceMetadataArgs,
            handler=mock_get_source_metadata,
        )
    )
    return registry
