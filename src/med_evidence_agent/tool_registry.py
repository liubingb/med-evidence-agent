"""只执行白名单工具且在执行前校验参数的最小异步注册表。"""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from med_evidence_agent.tool_errors import (
    InvalidToolArgumentsError,
    ToolTimeoutError,
    UnknownToolError,
)

ToolOutput = dict[str, Any]
ToolHandler = Callable[[Any], Awaitable[ToolOutput]]


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    """一个本地白名单工具的名称、参数合同和可执行 handler。"""

    name: str
    arguments_model: type[BaseModel]
    handler: ToolHandler
    timeout_seconds: float = 1.0

    def __post_init__(self) -> None:
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds 必须大于 0")


class ToolRegistry:
    """根据精确名称查找工具，校验 JSON 参数后执行对应 handler。"""

    def __init__(self) -> None:
        self._definitions: dict[str, ToolDefinition] = {}

    @property
    def registered_names(self) -> tuple[str, ...]:
        """返回稳定排序的工具名称，便于 CLI 展示和测试。"""
        return tuple(sorted(self._definitions))

    def register(self, definition: ToolDefinition) -> None:
        """注册一个工具；禁止空名称和静默覆盖已有工具。"""
        if not definition.name or definition.name != definition.name.strip():
            raise ValueError("工具名称不能为空或包含首尾空白")
        if definition.name in self._definitions:
            raise ValueError(f"工具 {definition.name!r} 已注册")
        self._definitions[definition.name] = definition

    def get(self, tool_name: str) -> ToolDefinition:
        """按精确名称查找白名单工具。"""
        try:
            return self._definitions[tool_name]
        except KeyError as error:
            raise UnknownToolError(tool_name) from error

    async def execute(self, tool_name: str, arguments: str) -> ToolOutput:
        """查找工具、校验模型生成的 JSON 参数，然后执行异步 handler。"""
        definition = self.get(tool_name)
        try:
            validated_arguments = definition.arguments_model.model_validate_json(arguments)
        except ValidationError as error:
            raise InvalidToolArgumentsError(
                tool_name,
                error_count=error.error_count(),
            ) from error

        try:
            return await asyncio.wait_for(
                definition.handler(validated_arguments),
                timeout=definition.timeout_seconds,
            )
        except TimeoutError as error:
            raise ToolTimeoutError(
                tool_name,
                timeout_seconds=definition.timeout_seconds,
            ) from error
