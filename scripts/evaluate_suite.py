"""运行九层确定性离线评估并输出单一版本化 suite 汇总。"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from med_evidence_agent.eval_suite import EvalSuitePaths, run_project_eval_suite


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path("."))
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_project_eval_suite(EvalSuitePaths.from_project_root(args.project_root))
    print(
        json.dumps(
            report.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
    )
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
