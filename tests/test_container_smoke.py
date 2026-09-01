import json
import subprocess
from collections.abc import Sequence
from pathlib import Path

import pytest
from pydantic import ValidationError

from med_evidence_agent.container_smoke import (
    CONTAINER_CORPUS_PATH,
    CONTAINER_RUN_LEDGER_PATH,
    CONTAINER_SMOKE_IMAGE_TAG,
    CommandResult,
    ContainerSmokeConfig,
    ContainerSmokeError,
    ContainerSmokeReport,
    RuntimeImageContentAuditReport,
    RuntimeImageContentCheck,
    RuntimeImageContentCheckId,
    RuntimeImageContentCheckStatus,
    run_container_smoke,
    run_runtime_image_content_audit,
)
from scripts import smoke_container

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONTAINER_NAME = "med-evidence-agent-smoke-test"


class FakeClock:
    def __init__(self) -> None:
        self.current = 0.0

    def monotonic(self) -> float:
        return self.current

    def sleep(self, seconds: float) -> None:
        self.current += seconds


class SuccessfulRunner:
    def __init__(self, *, uid: str = "10001", gid: str = "10001") -> None:
        self.commands: list[tuple[str, ...]] = []
        self.healthz_probe_attempts = 0
        self.openapi_probe_attempts = 0
        self.health_inspect_attempts = 0
        self.uid = uid
        self.gid = gid

    def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult:
        del timeout_seconds
        normalized = tuple(command)
        self.commands.append(normalized)
        if normalized[-2:] == ("id", "-u"):
            return CommandResult(returncode=0, stdout=f"{self.uid}\n")
        if normalized[-2:] == ("id", "-g"):
            return CommandResult(returncode=0, stdout=f"{self.gid}\n")
        if normalized[:3] == ("docker", "inspect", "--format"):
            if normalized[-2] == "{{.State.Status}} {{.State.ExitCode}}":
                return CommandResult(returncode=0, stdout="exited 0\n")
            self.health_inspect_attempts += 1
            status = "starting" if self.health_inspect_attempts == 1 else "healthy"
            return CommandResult(returncode=0, stdout=f"{status}\n")
        if (
            normalized[:3] == ("docker", "exec", CONTAINER_NAME)
            and "python" in normalized
            and "/healthz" in normalized[-1]
        ):
            self.healthz_probe_attempts += 1
            if self.healthz_probe_attempts == 1:
                return CommandResult(returncode=1)
            return CommandResult(returncode=0, stdout="200\n")
        if (
            normalized[:3] == ("docker", "exec", CONTAINER_NAME)
            and "python" in normalized
            and "/openapi.json" in normalized[-1]
        ):
            self.openapi_probe_attempts += 1
            return CommandResult(returncode=0, stdout="200\n")
        return CommandResult(returncode=0)


def _audit_report(
    *failed: RuntimeImageContentCheckId,
) -> RuntimeImageContentAuditReport:
    failed_ids = set(failed)
    return RuntimeImageContentAuditReport(
        checks=tuple(
            RuntimeImageContentCheck(
                check_id=check_id,
                status=(
                    RuntimeImageContentCheckStatus.FAIL
                    if check_id in failed_ids
                    else RuntimeImageContentCheckStatus.PASS
                ),
            )
            for check_id in RuntimeImageContentCheckId
        )
    )


def _smoke_report(
    *failed: RuntimeImageContentCheckId,
) -> ContainerSmokeReport:
    audit = _audit_report(*failed)
    return ContainerSmokeReport(
        corpus_present=(
            audit.status_for(RuntimeImageContentCheckId.COMMITTED_CORPUS_PRESENT)
            is RuntimeImageContentCheckStatus.PASS
        ),
        run_ledger_absent=(
            audit.status_for(RuntimeImageContentCheckId.RUN_LEDGERS_ABSENT)
            is RuntimeImageContentCheckStatus.PASS
        ),
        image_content_audit=audit,
        passed=audit.passed,
    )


def _run_with(runner, *, clock: FakeClock | None = None, timeout: float = 2.0):
    active_clock = clock or FakeClock()
    return run_container_smoke(
        ContainerSmokeConfig(
            project_root=PROJECT_ROOT,
            startup_timeout_seconds=timeout,
            poll_interval_seconds=0.25,
        ),
        runner=runner,
        monotonic=active_clock.monotonic,
        sleep=active_clock.sleep,
        container_name_factory=lambda: CONTAINER_NAME,
    )


class IndexedAuditRunner:
    def __init__(self, *failed_indices: int) -> None:
        self.failed_indices = set(failed_indices)
        self.commands: list[tuple[str, ...]] = []

    def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult:
        del timeout_seconds
        index = len(self.commands)
        self.commands.append(tuple(command))
        return CommandResult(returncode=1 if index in self.failed_indices else 0)


def test_runtime_image_content_audit_uses_fixed_order_and_redacted_output() -> None:
    runner = IndexedAuditRunner()

    report = run_runtime_image_content_audit(runner, CONTAINER_NAME)

    assert report == _audit_report()
    assert report.passed is True
    assert [check.check_id for check in report.checks] == list(RuntimeImageContentCheckId)
    assert len(runner.commands) == 10
    assert all(command[:3] == ("docker", "exec", CONTAINER_NAME) for command in runner.commands)
    payload = report.model_dump(mode="json")
    assert set(payload) == {"schema_version", "checks"}
    assert all(set(check) == {"check_id", "status"} for check in payload["checks"])

    serialized = report.model_dump_json()
    for prohibited in (
        CONTAINER_NAME,
        str(PROJECT_ROOT),
        "/app",
        ".env",
        "runs.jsonl",
        "pytest",
        "ruff",
        "med_evidence_agent",
    ):
        assert prohibited not in serialized


def test_runtime_image_content_audit_reports_missing_package_and_corpus() -> None:
    runner = IndexedAuditRunner(0, 1)

    report = run_runtime_image_content_audit(runner, CONTAINER_NAME)

    assert report == _audit_report(
        RuntimeImageContentCheckId.FORMAL_PACKAGE_PRESENT,
        RuntimeImageContentCheckId.COMMITTED_CORPUS_PRESENT,
    )
    assert report.passed is False
    assert len(runner.commands) == 10


def test_runtime_image_content_audit_reports_all_prohibited_content_groups() -> None:
    prohibited_indices = tuple(range(2, 9))
    runner = IndexedAuditRunner(*prohibited_indices)

    report = run_runtime_image_content_audit(runner, CONTAINER_NAME)

    assert [check.status for check in report.checks[2:9]] == [
        RuntimeImageContentCheckStatus.FAIL
    ] * 7
    assert report.checks[0].status is RuntimeImageContentCheckStatus.PASS
    assert report.checks[1].status is RuntimeImageContentCheckStatus.PASS
    assert report.checks[-1].status is RuntimeImageContentCheckStatus.PASS
    assert report.passed is False
    assert len(runner.commands) == 10


def test_runtime_image_content_audit_reports_dev_dependencies_and_continues() -> None:
    runner = IndexedAuditRunner(9)

    report = run_runtime_image_content_audit(runner, CONTAINER_NAME)

    assert report == _audit_report(RuntimeImageContentCheckId.DEV_DEPENDENCIES_ABSENT)
    assert report.passed is False
    assert len(runner.commands) == 10
    assert all(name in runner.commands[-1][-1] for name in ("ruff", "pytest", "pytest_asyncio"))


def test_runtime_image_content_contract_rejects_extra_fields_and_wrong_order() -> None:
    with pytest.raises(ValidationError):
        RuntimeImageContentCheck.model_validate(
            {
                "check_id": "formal_package_present",
                "status": "pass",
                "path": "/must-not-be-stored",
            }
        )

    with pytest.raises(ValidationError, match="固定顺序"):
        RuntimeImageContentAuditReport(checks=tuple(reversed(_audit_report().checks)))


def test_container_smoke_builds_fixed_image_and_checks_isolated_runtime() -> None:
    runner = SuccessfulRunner()

    report = _run_with(runner)

    assert report == _smoke_report()
    build_command = runner.commands[0]
    run_command = runner.commands[1]
    assert build_command[:4] == ("docker", "build", "--tag", CONTAINER_SMOKE_IMAGE_TAG)
    assert build_command.count(CONTAINER_SMOKE_IMAGE_TAG) == 1
    assert run_command[0:3] == ("docker", "run", "--detach")
    assert run_command[-1] == CONTAINER_SMOKE_IMAGE_TAG
    assert ("--network", "none") == run_command[
        run_command.index("--network") : run_command.index("--network") + 2
    ]
    assert "DEEPSEEK_API_KEY=" in run_command
    assert "--env-file" not in run_command
    assert all("/analyze" not in item for command in runner.commands for item in command)
    assert sum(command[:2] == ("docker", "build") for command in runner.commands) == 1
    assert sum(command[:2] == ("docker", "run") for command in runner.commands) == 1

    ledger_checks = [
        command
        for command in runner.commands
        if command[-4:] == ("test", "!", "-e", CONTAINER_RUN_LEDGER_PATH)
    ]
    assert len(ledger_checks) == 1
    assert any(command[-3:] == ("test", "-s", CONTAINER_CORPUS_PATH) for command in runner.commands)
    assert runner.healthz_probe_attempts == 2
    assert runner.openapi_probe_attempts == 1
    assert runner.health_inspect_attempts == 2
    healthz_index = next(
        index for index, command in enumerate(runner.commands) if "/healthz" in command[-1]
    )
    openapi_index = next(
        index for index, command in enumerate(runner.commands) if "/openapi.json" in command[-1]
    )
    inspect_index = next(
        index
        for index, command in enumerate(runner.commands)
        if command[:3] == ("docker", "inspect", "--format")
    )
    assert healthz_index < openapi_index < inspect_index
    assert runner.commands[-3] == ("docker", "stop", "--time", "10", CONTAINER_NAME)
    assert runner.commands[-2] == (
        "docker",
        "inspect",
        "--format",
        "{{.State.Status}} {{.State.ExitCode}}",
        CONTAINER_NAME,
    )
    assert runner.commands[-1] == ("docker", "rm", "--force", CONTAINER_NAME)
    gid_index = next(
        index for index, command in enumerate(runner.commands) if command[-2:] == ("id", "-g")
    )
    audit_commands = runner.commands[gid_index + 1 : inspect_index]
    assert len(audit_commands) == len(RuntimeImageContentCheckId)
    assert all(command[:3] == ("docker", "exec", CONTAINER_NAME) for command in audit_commands)

    payload = report.model_dump(mode="json")
    assert payload == {
        "schema_version": "container-smoke-v4",
        "image_tag": "med-evidence-agent:ci-smoke",
        "network_mode": "none",
        "health_schema_version": "health-v1",
        "health_status": "ready",
        "health_http_status": 200,
        "openapi_status": 200,
        "docker_health_status": "healthy",
        "shutdown_signal": "SIGTERM",
        "shutdown_status": "graceful",
        "shutdown_exit_code": 0,
        "runtime_uid": 10001,
        "runtime_gid": 10001,
        "corpus_present": True,
        "run_ledger_absent": True,
        "image_content_audit": {
            "schema_version": "runtime-image-content-v1",
            "checks": [
                {"check_id": check_id.value, "status": "pass"}
                for check_id in RuntimeImageContentCheckId
            ],
        },
        "passed": True,
    }
    serialized = report.model_dump_json()
    assert CONTAINER_NAME not in serialized
    assert str(PROJECT_ROOT) not in serialized
    assert "api_key" not in serialized.lower()


def test_container_smoke_cleans_up_after_identity_failure() -> None:
    runner = SuccessfulRunner(uid="0", gid="0")

    with pytest.raises(ContainerSmokeError) as caught:
        _run_with(runner)

    assert caught.value.stage == "runtime_identity_mismatch"
    assert runner.commands[-1] == ("docker", "rm", "--force", CONTAINER_NAME)
    assert all(CONTAINER_CORPUS_PATH not in command for command in runner.commands)


def test_container_smoke_returns_failed_audit_and_still_cleans_up() -> None:
    class DevDependencyRunner(SuccessfulRunner):
        def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult:
            normalized = tuple(command)
            if (
                normalized[:3] == ("docker", "exec", CONTAINER_NAME)
                and "python" in normalized
                and "pytest_asyncio" in normalized[-1]
            ):
                self.commands.append(normalized)
                return CommandResult(returncode=1)
            return super().__call__(command, timeout_seconds)

    runner = DevDependencyRunner()

    report = _run_with(runner)

    assert report == _smoke_report(RuntimeImageContentCheckId.DEV_DEPENDENCIES_ABSENT)
    assert report.passed is False
    assert runner.commands[-1] == ("docker", "rm", "--force", CONTAINER_NAME)


def test_container_smoke_attempts_cleanup_when_container_start_fails() -> None:
    class StartFailureRunner(SuccessfulRunner):
        def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult:
            normalized = tuple(command)
            if normalized[:3] == ("docker", "run", "--detach"):
                self.commands.append(normalized)
                return CommandResult(returncode=1)
            if normalized == ("docker", "rm", "--force", CONTAINER_NAME):
                self.commands.append(normalized)
                return CommandResult(returncode=1)
            return super().__call__(command, timeout_seconds)

    runner = StartFailureRunner()

    with pytest.raises(ContainerSmokeError) as caught:
        _run_with(runner)

    assert caught.value.stage == "container_start_failed"
    assert runner.commands[-1] == ("docker", "rm", "--force", CONTAINER_NAME)


def test_container_smoke_healthz_poll_is_bounded_and_cleans_up() -> None:
    clock = FakeClock()

    class NeverReadyRunner(SuccessfulRunner):
        def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult:
            normalized = tuple(command)
            if (
                normalized[:3] == ("docker", "exec", CONTAINER_NAME)
                and "python" in normalized
                and "/healthz" in normalized[-1]
            ):
                self.commands.append(normalized)
                self.healthz_probe_attempts += 1
                return CommandResult(returncode=1)
            return super().__call__(command, timeout_seconds)

    runner = NeverReadyRunner()

    with pytest.raises(ContainerSmokeError) as caught:
        _run_with(runner, clock=clock, timeout=1.0)

    assert caught.value.stage == "healthz_startup_timeout"
    assert clock.current == 1.0
    assert runner.healthz_probe_attempts == 4
    assert runner.commands[-1] == ("docker", "rm", "--force", CONTAINER_NAME)


def test_container_smoke_rejects_non_200_openapi_after_healthz() -> None:
    class OpenApiFailureRunner(SuccessfulRunner):
        def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult:
            normalized = tuple(command)
            if "/openapi.json" in normalized[-1]:
                self.commands.append(normalized)
                self.openapi_probe_attempts += 1
                return CommandResult(returncode=1, stdout="503\n")
            return super().__call__(command, timeout_seconds)

    runner = OpenApiFailureRunner()

    with pytest.raises(ContainerSmokeError) as caught:
        _run_with(runner)

    assert caught.value.stage == "openapi_check_failed"
    assert runner.healthz_probe_attempts == 2
    assert runner.openapi_probe_attempts == 1
    assert runner.health_inspect_attempts == 0
    assert runner.commands[-1] == ("docker", "rm", "--force", CONTAINER_NAME)


def test_container_smoke_docker_health_poll_is_bounded_and_cleans_up() -> None:
    clock = FakeClock()

    class NeverHealthyRunner(SuccessfulRunner):
        def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult:
            normalized = tuple(command)
            if normalized[:3] == ("docker", "inspect", "--format"):
                self.commands.append(normalized)
                self.health_inspect_attempts += 1
                return CommandResult(returncode=0, stdout="starting\n")
            return super().__call__(command, timeout_seconds)

    runner = NeverHealthyRunner()

    with pytest.raises(ContainerSmokeError) as caught:
        _run_with(runner, clock=clock, timeout=1.0)

    assert caught.value.stage == "container_health_timeout"
    assert clock.current == 1.0
    assert runner.healthz_probe_attempts == 2
    assert runner.openapi_probe_attempts == 1
    assert runner.health_inspect_attempts == 3
    assert runner.commands[-1] == ("docker", "rm", "--force", CONTAINER_NAME)


def test_container_smoke_rejects_unhealthy_docker_state_and_cleans_up() -> None:
    class UnhealthyRunner(SuccessfulRunner):
        def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult:
            normalized = tuple(command)
            if normalized[:3] == ("docker", "inspect", "--format"):
                self.commands.append(normalized)
                self.health_inspect_attempts += 1
                return CommandResult(returncode=0, stdout="unhealthy\n")
            return super().__call__(command, timeout_seconds)

    runner = UnhealthyRunner()

    with pytest.raises(ContainerSmokeError) as caught:
        _run_with(runner)

    assert caught.value.stage == "container_health_unhealthy"
    assert runner.commands[-1] == ("docker", "rm", "--force", CONTAINER_NAME)


def test_container_smoke_reports_stop_failure_and_still_cleans_up() -> None:
    class StopFailureRunner(SuccessfulRunner):
        def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult:
            normalized = tuple(command)
            if normalized[:2] == ("docker", "stop"):
                self.commands.append(normalized)
                return CommandResult(returncode=1, stdout="private docker output")
            return super().__call__(command, timeout_seconds)

    runner = StopFailureRunner()

    with pytest.raises(ContainerSmokeError) as caught:
        _run_with(runner)

    assert caught.value.stage == "container_stop_failed"
    assert runner.commands[-1] == ("docker", "rm", "--force", CONTAINER_NAME)
    serialized = json.dumps(caught.value.to_record())
    assert CONTAINER_NAME not in serialized
    assert "private docker output" not in serialized


def test_container_smoke_reports_stop_timeout_and_still_cleans_up() -> None:
    class StopTimeoutRunner(SuccessfulRunner):
        def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult:
            normalized = tuple(command)
            if normalized[:2] == ("docker", "stop"):
                self.commands.append(normalized)
                raise subprocess.TimeoutExpired(normalized, timeout_seconds)
            return super().__call__(command, timeout_seconds)

    runner = StopTimeoutRunner()

    with pytest.raises(ContainerSmokeError) as caught:
        _run_with(runner)

    assert caught.value.stage == "container_stop_failed"
    assert runner.commands[-1] == ("docker", "rm", "--force", CONTAINER_NAME)


def test_container_smoke_rejects_forced_or_nonzero_exit_and_cleans_up() -> None:
    class ForcedExitRunner(SuccessfulRunner):
        def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult:
            normalized = tuple(command)
            if normalized[-2:-1] == ("{{.State.Status}} {{.State.ExitCode}}",):
                self.commands.append(normalized)
                return CommandResult(returncode=0, stdout="exited 137\n")
            return super().__call__(command, timeout_seconds)

    runner = ForcedExitRunner()

    with pytest.raises(ContainerSmokeError) as caught:
        _run_with(runner)

    assert caught.value.stage == "container_exit_not_clean"
    assert runner.commands[-1] == ("docker", "rm", "--force", CONTAINER_NAME)


def test_container_smoke_reports_exit_inspection_failure_and_cleans_up() -> None:
    class ExitInspectFailureRunner(SuccessfulRunner):
        def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult:
            normalized = tuple(command)
            if normalized[-2:-1] == ("{{.State.Status}} {{.State.ExitCode}}",):
                self.commands.append(normalized)
                return CommandResult(returncode=1)
            return super().__call__(command, timeout_seconds)

    runner = ExitInspectFailureRunner()

    with pytest.raises(ContainerSmokeError) as caught:
        _run_with(runner)

    assert caught.value.stage == "container_exit_check_failed"
    assert runner.commands[-1] == ("docker", "rm", "--force", CONTAINER_NAME)


def test_container_smoke_reports_cleanup_failure() -> None:
    class CleanupFailureRunner(SuccessfulRunner):
        def __call__(self, command: Sequence[str], timeout_seconds: float) -> CommandResult:
            result = super().__call__(command, timeout_seconds)
            if tuple(command) == ("docker", "rm", "--force", CONTAINER_NAME):
                return CommandResult(returncode=1)
            return result

    with pytest.raises(ContainerSmokeError) as caught:
        _run_with(CleanupFailureRunner())

    assert caught.value.stage == "container_cleanup_failed"


def test_container_smoke_config_rejects_unbounded_timeouts() -> None:
    with pytest.raises(ValidationError):
        ContainerSmokeConfig(project_root=PROJECT_ROOT, startup_timeout_seconds=0)
    with pytest.raises(ValidationError):
        ContainerSmokeConfig(project_root=PROJECT_ROOT, startup_timeout_seconds=121)
    with pytest.raises(ValidationError):
        ContainerSmokeConfig(project_root=PROJECT_ROOT, build_timeout_seconds=901)
    with pytest.raises(ValidationError):
        ContainerSmokeConfig(project_root=PROJECT_ROOT, image_tag="mutable")


def test_container_smoke_cli_prints_report_and_returns_zero(
    monkeypatch: pytest.MonkeyPatch,
    capsys,
) -> None:
    monkeypatch.setattr(
        smoke_container,
        "run_container_smoke",
        lambda _config: _smoke_report(),
    )

    assert smoke_container.main(["--project-root", str(PROJECT_ROOT)]) == 0

    assert json.loads(capsys.readouterr().out) == _smoke_report().model_dump(mode="json")


def test_container_smoke_cli_returns_nonzero_for_content_regression(
    monkeypatch: pytest.MonkeyPatch,
    capsys,
) -> None:
    failed_report = _smoke_report(RuntimeImageContentCheckId.DEV_DEPENDENCIES_ABSENT)
    monkeypatch.setattr(smoke_container, "run_container_smoke", lambda _config: failed_report)

    assert smoke_container.main([]) == 1

    payload = json.loads(capsys.readouterr().out)
    assert payload["passed"] is False
    assert payload["image_content_audit"]["checks"][-1] == {
        "check_id": "dev_dependencies_absent",
        "status": "fail",
    }


def test_container_smoke_cli_prints_stable_failure_and_returns_nonzero(
    monkeypatch: pytest.MonkeyPatch,
    capsys,
) -> None:
    def fail(_config):
        raise ContainerSmokeError("image_build_failed")

    monkeypatch.setattr(smoke_container, "run_container_smoke", fail)

    assert smoke_container.main([]) == 1

    assert json.loads(capsys.readouterr().out) == {
        "schema_version": "container-smoke-v4",
        "status": "container_smoke_failed",
        "error_type": "ContainerSmokeError",
        "stage": "image_build_failed",
    }
