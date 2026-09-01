"""锁定镜像的无密钥、无外网容器启动 smoke。"""

from __future__ import annotations

import subprocess
import time
from collections.abc import Callable, Sequence
from enum import StrEnum
from pathlib import Path
from typing import ClassVar, Literal, Protocol
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

CONTAINER_SMOKE_SCHEMA_VERSION = "container-smoke-v4"
HEALTH_SCHEMA_VERSION = "health-v1"
RUNTIME_IMAGE_CONTENT_SCHEMA_VERSION = "runtime-image-content-v1"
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
CONTAINER_STOP_TIMEOUT_SECONDS = 10
CONTAINER_STOP_COMMAND_TIMEOUT_SECONDS = 15.0

_HEALTHZ_PROBE_CODE = (
    "import http.client,json,sys;"
    "connection=http.client.HTTPConnection('127.0.0.1',8000,timeout=1);"
    "connection.request('GET','/healthz');"
    "response=connection.getresponse();"
    "payload=response.read();"
    "print(response.status);"
    "sys.exit(response.status != 200 or "
    "json.loads(payload) != {'schema_version':'health-v1','status':'ready'})"
)
_OPENAPI_PROBE_CODE = (
    "import http.client,sys;"
    "connection=http.client.HTTPConnection('127.0.0.1',8000,timeout=1);"
    "connection.request('GET','/openapi.json');"
    "response=connection.getresponse();"
    "print(response.status);"
    "sys.exit(response.status != 200)"
)

_FORMAL_PACKAGE_CHECK_CODE = (
    "import importlib.util,sys;sys.exit(importlib.util.find_spec('med_evidence_agent') is None)"
)
_SECRET_FILES_CHECK_CODE = (
    "import os,sys;"
    "sys.exit(any(name=='.env' or name.startswith('.env.') "
    "for _,dirs,files in os.walk('/app') for name in dirs+files))"
)
_GIT_METADATA_CHECK_CODE = (
    "from pathlib import Path;import sys;"
    "sys.exit(any(Path(path).exists() for path in "
    "('/app/.git','/app/.github','/app/.gitignore','/app/.gitattributes','/app/.gitmodules')))"
)
_PROJECT_TESTS_CHECK_CODE = (
    "from pathlib import Path;import sys;sys.exit(Path('/app/tests').exists())"
)
_HISTORICAL_MATERIAL_CHECK_CODE = (
    "from pathlib import Path;import sys;"
    "sys.exit(any(Path(path).exists() for path in "
    "('/app/exercises','/app/labs','/app/study_materials')))"
)
_LEARNING_LOGS_CHECK_CODE = (
    "from pathlib import Path;import sys;sys.exit(Path('/app/docs/learning-log').exists())"
)
_BUILD_CACHES_CHECK_CODE = (
    "import os,sys;"
    "blocked_dirs={'.pytest_cache','.ruff_cache','.mypy_cache','.cache','htmlcov'};"
    "blocked_files={'.coverage'};"
    "sys.exit(any(blocked_dirs.intersection(dirs) or blocked_files.intersection(files) "
    "for _,dirs,files in os.walk('/app')))"
)
_RUN_LEDGERS_CHECK_CODE = (
    "import os,sys;sys.exit(any('runs.jsonl' in files for _,_,files in os.walk('/app')))"
)
_DEV_DEPENDENCIES_CHECK_CODE = (
    "import importlib.util,shutil,sys;"
    "sys.exit(any(shutil.which(name) is not None for name in ('ruff','pytest')) or "
    "any(importlib.util.find_spec(name) is not None for name in ('pytest','pytest_asyncio')))"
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


class RuntimeImageContentCheckId(StrEnum):
    """运行镜像内容审计的固定检查顺序。"""

    FORMAL_PACKAGE_PRESENT = "formal_package_present"
    COMMITTED_CORPUS_PRESENT = "committed_corpus_present"
    SECRET_FILES_ABSENT = "secret_files_absent"
    GIT_METADATA_ABSENT = "git_metadata_absent"
    PROJECT_TESTS_ABSENT = "project_tests_absent"
    HISTORICAL_MATERIAL_ABSENT = "historical_material_absent"
    LEARNING_LOGS_ABSENT = "learning_logs_absent"
    BUILD_CACHES_ABSENT = "build_caches_absent"
    RUN_LEDGERS_ABSENT = "run_ledgers_absent"
    DEV_DEPENDENCIES_ABSENT = "dev_dependencies_absent"


class RuntimeImageContentCheckStatus(StrEnum):
    """单个镜像内容检查的门禁状态。"""

    PASS = "pass"
    FAIL = "fail"


class RuntimeImageContentCheck(BaseModel):
    """只公开固定检查 ID 和门禁状态。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    check_id: RuntimeImageContentCheckId
    status: RuntimeImageContentCheckStatus


class RuntimeImageContentAuditReport(BaseModel):
    """不包含镜像路径、文件内容、环境值或包详情的版本化审计。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["runtime-image-content-v1"] = RUNTIME_IMAGE_CONTENT_SCHEMA_VERSION
    checks: tuple[RuntimeImageContentCheck, ...] = Field(min_length=10, max_length=10)

    @model_validator(mode="after")
    def validate_fixed_order(self) -> RuntimeImageContentAuditReport:
        if tuple(check.check_id for check in self.checks) != tuple(RuntimeImageContentCheckId):
            raise ValueError("运行镜像内容检查必须保持固定顺序")
        return self

    @property
    def passed(self) -> bool:
        return all(check.status is RuntimeImageContentCheckStatus.PASS for check in self.checks)

    def status_for(
        self,
        check_id: RuntimeImageContentCheckId,
    ) -> RuntimeImageContentCheckStatus:
        return next(check.status for check in self.checks if check.check_id is check_id)


class ContainerSmokeReport(BaseModel):
    """不包含容器 ID、宿主路径或命令输出的 smoke 报告。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["container-smoke-v4"] = CONTAINER_SMOKE_SCHEMA_VERSION
    image_tag: Literal["med-evidence-agent:ci-smoke"] = CONTAINER_SMOKE_IMAGE_TAG
    network_mode: Literal["none"] = "none"
    health_schema_version: Literal["health-v1"] = HEALTH_SCHEMA_VERSION
    health_status: Literal["ready"] = "ready"
    health_http_status: Literal[200] = 200
    openapi_status: Literal[200] = 200
    docker_health_status: Literal["healthy"] = "healthy"
    shutdown_signal: Literal["SIGTERM"] = "SIGTERM"
    shutdown_status: Literal["graceful"] = "graceful"
    shutdown_exit_code: Literal[0] = 0
    runtime_uid: Literal[10001] = EXPECTED_RUNTIME_UID
    runtime_gid: Literal[10001] = EXPECTED_RUNTIME_GID
    corpus_present: bool
    run_ledger_absent: bool
    image_content_audit: RuntimeImageContentAuditReport
    passed: bool

    @model_validator(mode="after")
    def validate_derived_statuses(self) -> ContainerSmokeReport:
        corpus_present = (
            self.image_content_audit.status_for(RuntimeImageContentCheckId.COMMITTED_CORPUS_PRESENT)
            is RuntimeImageContentCheckStatus.PASS
        )
        run_ledger_absent = (
            self.image_content_audit.status_for(RuntimeImageContentCheckId.RUN_LEDGERS_ABSENT)
            is RuntimeImageContentCheckStatus.PASS
        )
        if self.corpus_present is not corpus_present:
            raise ValueError("语料状态必须来自运行镜像内容审计")
        if self.run_ledger_absent is not run_ledger_absent:
            raise ValueError("账本状态必须来自运行镜像内容审计")
        if self.passed is not self.image_content_audit.passed:
            raise ValueError("总体状态必须来自运行镜像内容审计")
        return self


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


def _wait_for_healthz(
    runner: CommandRunner,
    container_name: str,
    config: ContainerSmokeConfig,
    *,
    deadline: float,
    monotonic: Callable[[], float],
    sleep: Callable[[float], None],
) -> None:
    command = (
        "docker",
        "exec",
        container_name,
        "python",
        "-c",
        _HEALTHZ_PROBE_CODE,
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

    raise ContainerSmokeError("healthz_startup_timeout")


def _check_openapi(
    runner: CommandRunner,
    container_name: str,
    *,
    deadline: float,
    monotonic: Callable[[], float],
) -> None:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise ContainerSmokeError("openapi_check_timeout")
    result = _require_command(
        runner,
        ("docker", "exec", container_name, "python", "-c", _OPENAPI_PROBE_CODE),
        timeout_seconds=min(COMMAND_TIMEOUT_SECONDS, max(0.1, remaining)),
        failure_stage="openapi_check_failed",
    )
    if result.stdout.strip() != "200":
        raise ContainerSmokeError("openapi_check_failed")


def _wait_for_container_health(
    runner: CommandRunner,
    container_name: str,
    config: ContainerSmokeConfig,
    *,
    deadline: float,
    monotonic: Callable[[], float],
    sleep: Callable[[float], None],
) -> None:
    command = (
        "docker",
        "inspect",
        "--format",
        "{{.State.Health.Status}}",
        container_name,
    )
    while monotonic() < deadline:
        remaining = deadline - monotonic()
        try:
            result = runner(command, min(COMMAND_TIMEOUT_SECONDS, max(0.1, remaining)))
        except (OSError, subprocess.SubprocessError):
            result = CommandResult(returncode=1)
        health_status = result.stdout.strip()
        if result.returncode == 0 and health_status == "healthy":
            return
        if result.returncode == 0 and health_status == "unhealthy":
            raise ContainerSmokeError("container_health_unhealthy")
        remaining = deadline - monotonic()
        if remaining > 0:
            sleep(min(config.poll_interval_seconds, remaining))
    raise ContainerSmokeError("container_health_timeout")


def _stop_and_verify_container(
    runner: CommandRunner,
    container_name: str,
) -> None:
    """向 PID 1 发送有界 SIGTERM，并要求容器正常退出。"""
    _require_command(
        runner,
        (
            "docker",
            "stop",
            "--time",
            str(CONTAINER_STOP_TIMEOUT_SECONDS),
            container_name,
        ),
        timeout_seconds=CONTAINER_STOP_COMMAND_TIMEOUT_SECONDS,
        failure_stage="container_stop_failed",
    )
    result = _require_command(
        runner,
        (
            "docker",
            "inspect",
            "--format",
            "{{.State.Status}} {{.State.ExitCode}}",
            container_name,
        ),
        timeout_seconds=COMMAND_TIMEOUT_SECONDS,
        failure_stage="container_exit_check_failed",
    )
    if result.stdout.strip() != "exited 0":
        raise ContainerSmokeError("container_exit_not_clean")


def _python_audit_command(container_name: str, code: str) -> tuple[str, ...]:
    return ("docker", "exec", container_name, "python", "-c", code)


def _runtime_image_content_commands(
    container_name: str,
) -> tuple[tuple[RuntimeImageContentCheckId, tuple[str, ...]], ...]:
    return (
        (
            RuntimeImageContentCheckId.FORMAL_PACKAGE_PRESENT,
            _python_audit_command(container_name, _FORMAL_PACKAGE_CHECK_CODE),
        ),
        (
            RuntimeImageContentCheckId.COMMITTED_CORPUS_PRESENT,
            ("docker", "exec", container_name, "test", "-s", CONTAINER_CORPUS_PATH),
        ),
        (
            RuntimeImageContentCheckId.SECRET_FILES_ABSENT,
            _python_audit_command(container_name, _SECRET_FILES_CHECK_CODE),
        ),
        (
            RuntimeImageContentCheckId.GIT_METADATA_ABSENT,
            _python_audit_command(container_name, _GIT_METADATA_CHECK_CODE),
        ),
        (
            RuntimeImageContentCheckId.PROJECT_TESTS_ABSENT,
            _python_audit_command(container_name, _PROJECT_TESTS_CHECK_CODE),
        ),
        (
            RuntimeImageContentCheckId.HISTORICAL_MATERIAL_ABSENT,
            _python_audit_command(container_name, _HISTORICAL_MATERIAL_CHECK_CODE),
        ),
        (
            RuntimeImageContentCheckId.LEARNING_LOGS_ABSENT,
            _python_audit_command(container_name, _LEARNING_LOGS_CHECK_CODE),
        ),
        (
            RuntimeImageContentCheckId.BUILD_CACHES_ABSENT,
            _python_audit_command(container_name, _BUILD_CACHES_CHECK_CODE),
        ),
        (
            RuntimeImageContentCheckId.RUN_LEDGERS_ABSENT,
            _python_audit_command(container_name, _RUN_LEDGERS_CHECK_CODE),
        ),
        (
            RuntimeImageContentCheckId.DEV_DEPENDENCIES_ABSENT,
            _python_audit_command(container_name, _DEV_DEPENDENCIES_CHECK_CODE),
        ),
    )


def run_runtime_image_content_audit(
    runner: CommandRunner,
    container_name: str,
) -> RuntimeImageContentAuditReport:
    """在同一运行容器中执行固定、无正文输出的内容审计。"""
    checks: list[RuntimeImageContentCheck] = []
    for check_id, command in _runtime_image_content_commands(container_name):
        try:
            result = runner(command, COMMAND_TIMEOUT_SECONDS)
        except (OSError, subprocess.SubprocessError) as error:
            raise ContainerSmokeError("image_content_audit_unavailable") from error
        status = (
            RuntimeImageContentCheckStatus.PASS
            if result.returncode == 0
            else RuntimeImageContentCheckStatus.FAIL
        )
        checks.append(RuntimeImageContentCheck(check_id=check_id, status=status))
    return RuntimeImageContentAuditReport(checks=tuple(checks))


def run_container_smoke(
    config: ContainerSmokeConfig,
    *,
    runner: CommandRunner = _default_command_runner,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    container_name_factory: Callable[[], str] = _temporary_container_name,
) -> ContainerSmokeReport:
    """构建固定镜像并验证启动、内容边界和有界优雅关闭。"""
    project_root = config.project_root.resolve()
    if not (project_root / "Dockerfile").is_file():
        raise ContainerSmokeError("project_root_invalid")

    container_name = container_name_factory()
    container_start_attempted = False
    container_started = False

    try:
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
        container_start_attempted = True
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
        startup_deadline = monotonic() + config.startup_timeout_seconds
        _wait_for_healthz(
            runner,
            container_name,
            config,
            deadline=startup_deadline,
            monotonic=monotonic,
            sleep=sleep,
        )
        _check_openapi(
            runner,
            container_name,
            deadline=startup_deadline,
            monotonic=monotonic,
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

        image_content_audit = run_runtime_image_content_audit(runner, container_name)
        corpus_present = (
            image_content_audit.status_for(RuntimeImageContentCheckId.COMMITTED_CORPUS_PRESENT)
            is RuntimeImageContentCheckStatus.PASS
        )
        run_ledger_absent = (
            image_content_audit.status_for(RuntimeImageContentCheckId.RUN_LEDGERS_ABSENT)
            is RuntimeImageContentCheckStatus.PASS
        )
        _wait_for_container_health(
            runner,
            container_name,
            config,
            deadline=startup_deadline,
            monotonic=monotonic,
            sleep=sleep,
        )
        _stop_and_verify_container(runner, container_name)
        return ContainerSmokeReport(
            corpus_present=corpus_present,
            run_ledger_absent=run_ledger_absent,
            image_content_audit=image_content_audit,
            passed=image_content_audit.passed,
        )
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
