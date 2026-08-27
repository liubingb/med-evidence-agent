"""锁定镜像的无密钥、无外网容器启动 smoke。"""

from __future__ import annotations

import subprocess
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import ClassVar, Literal, Protocol
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

CONTAINER_SMOKE_SCHEMA_VERSION = "container-smoke-v1"
CONTAINER_SMOKE_IMAGE_TAG = "med-evidence-agent:ci-smoke"
CONTAINER_NAME_PREFIX = "med-evidence-agent-smoke-"
EXPECTED_RUNTIME_UID = 10001
EXPECTED_RUNTIME_GID = 10001
CONTAINER_CORPUS_PATH = "/app/data/corpus/pubmed_evidence.jsonl"
CONTAINER_RUN_LEDGER_PATH = "/app/runtime/runs.jsonl"
DEFAULT_BUILD_TIMEOUT_SECONDS = 600.0
DEFAULT_STARTUP_TIMEOUT_SECONDS = 60.0
DEFAULT_POLL_INTERVAL_SECONDS = 0.5
COMMAND_TIMEOUT_SECONDS = 10.0

_OPENAPI_PROBE_CODE = (
    "import http.client,sys;"
    "connection=http.client.HTTPConnection('127.0.0.1',8000,timeout=1);"
    "connection.request('GET','/openapi.json');"
    "response=connection.getresponse();"
    "print(response.status);"
    "sys.exit(response.status != 200)"
)


class CommandResult(BaseModel):
    """Docker 子进程的最小可测试结果。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    returncode: int
    stdout: str = ""


class CommandRunner(Protocol):
    """可替换的 Docker 命令执行边界。"""

    def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult: ...


class ContainerSmokeConfig(BaseModel):
    """有界且不允许覆盖镜像标签的 smoke 配置。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    project_root: Path = Path(".")
    build_timeout_seconds: float = Field(
        default=DEFAULT_BUILD_TIMEOUT_SECONDS,
        ge=60.0,
        le=900.0,
    )
    startup_timeout_seconds: float = Field(
        default=DEFAULT_STARTUP_TIMEOUT_SECONDS,
        ge=1.0,
        le=120.0,
    )
    poll_interval_seconds: float = Field(
        default=DEFAULT_POLL_INTERVAL_SECONDS,
        ge=0.1,
        le=5.0,
    )


class ContainerSmokeReport(BaseModel):
    """不包含容器 ID、宿主路径或命令输出的 smoke 报告。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["container-smoke-v1"] = CONTAINER_SMOKE_SCHEMA_VERSION
    image_tag: Literal["med-evidence-agent:ci-smoke"] = CONTAINER_SMOKE_IMAGE_TAG
    network_mode: Literal["none"] = "none"
    openapi_status: Literal[200] = 200
    runtime_uid: Literal[10001] = EXPECTED_RUNTIME_UID
    runtime_gid: Literal[10001] = EXPECTED_RUNTIME_GID
    corpus_present: Literal[True] = True
    run_ledger_absent: Literal[True] = True
    passed: Literal[True] = True


class ContainerSmokeError(RuntimeError):
    """不泄漏命令输出、容器 ID 或宿主路径的稳定 smoke 错误。"""

    status: ClassVar[str] = "container_smoke_failed"

    def __init__(self, stage: str) -> None:
        self.stage = stage
        super().__init__("容器 smoke 无法完成")

    def to_record(self) -> dict[str, str]:
        return {
            "schema_version": CONTAINER_SMOKE_SCHEMA_VERSION,
            "status": self.status,
            "error_type": type(self).__name__,
            "stage": self.stage,
        }


def _default_command_runner(
    command: Sequence[str],
    timeout_seconds: float,
) -> CommandResult:
    completed = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
    )
    return CommandResult(returncode=completed.returncode, stdout=completed.stdout)


def _temporary_container_name() -> str:
    return f"{CONTAINER_NAME_PREFIX}{uuid4().hex[:12]}"


def _require_command(
    runner: CommandRunner,
    command: Sequence[str],
    *,
    timeout_seconds: float,
    failure_stage: str,
) -> CommandResult:
    try:
        result = runner(command, timeout_seconds)
    except (OSError, subprocess.SubprocessError) as error:
        raise ContainerSmokeError(failure_stage) from error
    if result.returncode != 0:
        raise ContainerSmokeError(failure_stage)
    return result


def _wait_for_openapi(
    runner: CommandRunner,
    container_name: str,
    config: ContainerSmokeConfig,
    *,
    monotonic: Callable[[], float],
    sleep: Callable[[float], None],
) -> None:
    deadline = monotonic() + config.startup_timeout_seconds
    command = (
        "docker",
        "exec",
        container_name,
        "python",
        "-c",
        _OPENAPI_PROBE_CODE,
    )

    while monotonic() < deadline:
        remaining = deadline - monotonic()
        try:
            result = runner(command, min(COMMAND_TIMEOUT_SECONDS, max(0.1, remaining)))
        except (OSError, subprocess.SubprocessError):
            result = CommandResult(returncode=1)
        if result.returncode == 0 and result.stdout.strip() == "200":
            return
        remaining = deadline - monotonic()
        if remaining > 0:
            sleep(min(config.poll_interval_seconds, remaining))

    raise ContainerSmokeError("openapi_startup_timeout")


def run_container_smoke(
    config: ContainerSmokeConfig,
    *,
    runner: CommandRunner = _default_command_runner,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    container_name_factory: Callable[[], str] = _temporary_container_name,
) -> ContainerSmokeReport:
    """构建固定镜像并在隔离容器中验证启动、身份、语料和零账本。"""
    project_root = config.project_root.resolve()
    if not (project_root / "Dockerfile").is_file():
        raise ContainerSmokeError("project_root_invalid")

    container_name = container_name_factory()
    container_start_attempted = False
    container_started = False

    try:
        container_start_attempted = True
        _require_command(
            runner,
            (
                "docker",
                "build",
                "--tag",
                CONTAINER_SMOKE_IMAGE_TAG,
                "--file",
                str(project_root / "Dockerfile"),
                str(project_root),
            ),
            timeout_seconds=config.build_timeout_seconds,
            failure_stage="image_build_failed",
        )
        _require_command(
            runner,
            (
                "docker",
                "run",
                "--detach",
                "--name",
                container_name,
                "--network",
                "none",
                "--env",
                "DEEPSEEK_API_KEY=",
                "--env",
                "DEEPSEEK_BASE_URL=http://127.0.0.1:9",
                "--env",
                "DEEPSEEK_TOOL_BASE_URL=http://127.0.0.1:9",
                "--env",
                "PUBMED_BASE_URL=http://127.0.0.1:9",
                "--env",
                "PUBMED_EMAIL=",
                "--env",
                "CLINICAL_TRIALS_BASE_URL=http://127.0.0.1:9",
                CONTAINER_SMOKE_IMAGE_TAG,
            ),
            timeout_seconds=COMMAND_TIMEOUT_SECONDS,
            failure_stage="container_start_failed",
        )
        container_started = True

        _require_command(
            runner,
            ("docker", "exec", container_name, "test", "!", "-e", CONTAINER_RUN_LEDGER_PATH),
            timeout_seconds=COMMAND_TIMEOUT_SECONDS,
            failure_stage="run_ledger_precheck_failed",
        )
        _wait_for_openapi(
            runner,
            container_name,
            config,
            monotonic=monotonic,
            sleep=sleep,
        )
        uid = _require_command(
            runner,
            ("docker", "exec", container_name, "id", "-u"),
            timeout_seconds=COMMAND_TIMEOUT_SECONDS,
            failure_stage="runtime_identity_check_failed",
        ).stdout.strip()
        gid = _require_command(
            runner,
            ("docker", "exec", container_name, "id", "-g"),
            timeout_seconds=COMMAND_TIMEOUT_SECONDS,
            failure_stage="runtime_identity_check_failed",
        ).stdout.strip()
        if uid != str(EXPECTED_RUNTIME_UID) or gid != str(EXPECTED_RUNTIME_GID):
            raise ContainerSmokeError("runtime_identity_mismatch")

        _require_command(
            runner,
            ("docker", "exec", container_name, "test", "-s", CONTAINER_CORPUS_PATH),
            timeout_seconds=COMMAND_TIMEOUT_SECONDS,
            failure_stage="committed_corpus_missing",
        )
        _require_command(
            runner,
            ("docker", "exec", container_name, "test", "!", "-e", CONTAINER_RUN_LEDGER_PATH),
            timeout_seconds=COMMAND_TIMEOUT_SECONDS,
            failure_stage="run_ledger_created",
        )
        return ContainerSmokeReport()
    finally:
        if container_start_attempted:
            try:
                result = runner(
                    ("docker", "rm", "--force", container_name),
                    COMMAND_TIMEOUT_SECONDS,
                )
            except (OSError, subprocess.SubprocessError) as error:
                if container_started:
                    raise ContainerSmokeError("container_cleanup_failed") from error
            else:
                if container_started and result.returncode != 0:
                    raise ContainerSmokeError("container_cleanup_failed")
