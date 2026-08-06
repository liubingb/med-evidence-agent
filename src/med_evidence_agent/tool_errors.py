"""工具注册、参数校验和执行阶段使用的稳定错误类型。"""

from typing import Any, ClassVar


class ToolRegistryError(RuntimeError):
    """工具注册表错误的父类，可转换为不含参数正文的安全记录。"""

    status: ClassVar[str] = "tool_registry_error"

    def __init__(self, message: str, *, tool_name: str) -> None:
        super().__init__(message)
        self.tool_name = tool_name

    def to_record(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "error_type": type(self).__name__,
            "tool_name": self.tool_name,
        }


class UnknownToolError(ToolRegistryError):
    """模型请求了未进入本地白名单的工具。"""

    status = "unknown_tool"

    def __init__(self, tool_name: str) -> None:
        super().__init__("请求的工具未注册", tool_name=tool_name)


class InvalidToolArgumentsError(ToolRegistryError):
    """工具参数不是合法 JSON 或未通过对应 Pydantic 模型校验。"""

    status = "invalid_tool_arguments"

    def __init__(self, tool_name: str, *, error_count: int) -> None:
        super().__init__("工具参数未通过校验", tool_name=tool_name)
        self.error_count = error_count

    def to_record(self) -> dict[str, Any]:
        return {**super().to_record(), "error_count": self.error_count}


class ToolTimeoutError(ToolRegistryError):
    """工具 handler 未在注册时声明的时间内完成。"""

    status = "tool_timeout"

    def __init__(self, tool_name: str, *, timeout_seconds: float) -> None:
        super().__init__("工具执行超时", tool_name=tool_name)
        self.timeout_seconds = timeout_seconds

    def to_record(self) -> dict[str, Any]:
        return {**super().to_record(), "timeout_seconds": self.timeout_seconds}


class ToolUnavailableError(ToolRegistryError):
    """工具合同已启用，但对应公开数据后端尚未配置。"""

    status = "tool_unavailable"

    def __init__(self, tool_name: str) -> None:
        super().__init__("工具数据后端尚未配置", tool_name=tool_name)


class SourceNotFoundError(ToolRegistryError):
    """已校验的公开来源 ID 在对应数据源中不存在。"""

    status = "source_not_found"

    def __init__(self, tool_name: str) -> None:
        super().__init__("公开来源不存在", tool_name=tool_name)


class LocalEvidenceRetrievalError(ToolRegistryError):
    """把本地语料或索引故障转换为 Agent 可处理的安全工具错误。"""

    def __init__(self, retrieval_status: str, *, tool_name: str) -> None:
        super().__init__("本地证据检索失败", tool_name=tool_name)
        self.status = retrieval_status


class OnlineEvidenceRetrievalError(ToolRegistryError):
    """把请求级 Online RAG 故障转换为不泄漏查询内容的安全工具错误。"""

    def __init__(self, retrieval_status: str, *, tool_name: str) -> None:
        super().__init__("请求级在线证据检索失败", tool_name=tool_name)
        self.status = retrieval_status


class InvalidToolCallError(RuntimeError):
    """模拟或真实模型响应中没有合法的第一个 Function Tool Call。"""

    status = "invalid_tool_call"

    def __init__(self, response_error_code: str, *, error_count: int | None = None) -> None:
        super().__init__("模型工具调用响应无效")
        self.response_error_code = response_error_code
        self.error_count = error_count

    def to_record(self) -> dict[str, Any]:
        record: dict[str, Any] = {
            "status": self.status,
            "error_type": type(self).__name__,
            "response_error_code": self.response_error_code,
        }
        if self.error_count is not None:
            record["error_count"] = self.error_count
        return record
