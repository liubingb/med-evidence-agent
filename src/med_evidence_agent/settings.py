"""项目配置：从环境变量或根目录 .env 读取，不在日志中暴露密钥。"""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """DeepSeek 客户端配置。

    ``SecretStr`` 会让密钥在 repr/日志中显示为星号；真正发请求时才显式取值。
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    deepseek_api_key: SecretStr = SecretStr("")
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_tool_base_url: str = "https://api.deepseek.com/beta"
    deepseek_model: str = "deepseek-v4-flash"
    deepseek_timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    deepseek_max_tokens: int = Field(default=10_240, ge=64, le=10_240)
    deepseek_thinking_enabled: bool = True
    deepseek_reasoning_effort: Literal["high", "max"] = "high"
    deepseek_daily_token_budget: int = Field(default=50_000, ge=1)
    deepseek_run_log_path: Path = Path("labs/sprint_01/runs.jsonl")
    pubmed_base_url: str = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
    pubmed_timeout_seconds: float = Field(default=10.0, gt=0, le=60)
    pubmed_tool_name: str = "med_evidence_agent"
    pubmed_email: str | None = None
    clinical_trials_base_url: str = "https://clinicaltrials.gov/api/v2"
    clinical_trials_timeout_seconds: float = Field(default=10.0, gt=0, le=60)
    local_evidence_corpus_path: Path = Path("data/corpus/pubmed_evidence.jsonl")

    @field_validator(
        "deepseek_base_url",
        "deepseek_tool_base_url",
        "pubmed_base_url",
        "clinical_trials_base_url",
    )
    @classmethod
    def normalize_base_url(cls, value: str) -> str:
        """去掉末尾斜杠，避免拼 URL 时出现双斜杠。"""
        return value.rstrip("/")

    @field_validator("pubmed_tool_name")
    @classmethod
    def validate_pubmed_tool_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized or " " in normalized:
            raise ValueError("PUBMED_TOOL_NAME 不能为空或包含空格")
        return normalized

    @field_validator("pubmed_email")
    @classmethod
    def normalize_pubmed_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None

    @classmethod
    def from_env(cls) -> "Settings":
        """保留旧入口；BaseSettings 初始化时会自动读取环境变量和 .env。"""
        return cls()

    def require_api_key(self) -> str:
        """真实调用前检查密钥；返回值只允许传给 Authorization 请求头。"""
        api_key = self.deepseek_api_key.get_secret_value()
        if not api_key:
            raise ValueError("DEEPSEEK_API_KEY 为空，请在项目根目录 .env 中配置。")
        return api_key
