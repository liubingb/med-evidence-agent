"""构建并验证无密钥、无外网的锁定项目容器。"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from med_evidence_agent.container_smoke import (
    DEFAULT_BUILD_TIMEOUT_SECONDS,
    DEFAULT_STARTUP_TIMEOUT_SECONDS,
    ContainerSmokeConfig,
    ContainerSmokeError,
    run_container_smoke,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path("."))
    parser.add_argument(
        "--build-timeout-seconds",
        type=float,
        default=DEFAULT_BUILD_TIMEOUT_SECONDS,
    )
    parser.add_argument(
        "--startup-timeout-seconds",
        type=float,
        default=DEFAULT_STARTUP_TIMEOUT_SECONDS,
    )
    return parser


def _print_json(record: object) -> None:
    print(
        json.dumps(
            record,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = ContainerSmokeConfig(
        project_root=args.project_root,
        build_timeout_seconds=args.build_timeout_seconds,
        startup_timeout_seconds=args.startup_timeout_seconds,
    )
    try:
        report = run_container_smoke(config)
    except ContainerSmokeError as error:
        _print_json(error.to_record())
        return 1
    _print_json(report.model_dump(mode="json"))
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
