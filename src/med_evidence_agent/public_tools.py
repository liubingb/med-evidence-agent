"""主项目公开资料工具注册入口。"""

from typing import Any

from pydantic import BaseModel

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


def build_public_tool_registry() -> ToolRegistry:
    """注册当前工具合同；真实公开数据后端接入前返回稳定不可用状态。

    第 3 周只完成 Agent 控制流，不伪造真实 PubMed 或 ClinicalTrials 数据。
    后续数据源实现只需替换 handler，Loop 与 API 合同保持不变。
    """

    registry = ToolRegistry()
    for name, arguments_model in (
        (SEARCH_PUBMED_TOOL_NAME, SearchPubMedArgs),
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


def _unavailable_handler(tool_name: str):
    async def handler(arguments: BaseModel) -> dict[str, Any]:
        del arguments
        raise ToolUnavailableError(tool_name)

    return handler
