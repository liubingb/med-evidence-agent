import json
from pathlib import Path

import pytest

from scripts import demo


def test_default_demo_cli_outputs_passing_offline_report(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert demo.main([]) == 0

    captured = capsys.readouterr()
    report = json.loads(captured.out)
    assert captured.err == ""
    assert report["schema_version"] == "project-demo-v1"
    assert report["mode"] == "offline"
    assert report["passed"] is True
    assert len(report["scenarios"]) == 3


def test_demo_cli_returns_safe_nonzero_error_for_missing_corpus(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    missing_path = tmp_path / "sensitive-name.jsonl"

    assert demo.main(["--corpus", str(missing_path)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert json.loads(captured.err) == {
        "error_type": "ProjectDemoError",
        "status": "corpus_unavailable",
    }
    assert str(missing_path) not in captured.err
    assert "sensitive-name" not in captured.err


def test_demo_cli_requires_live_flag_for_custom_topic() -> None:
    with pytest.raises(SystemExit) as exc_info:
        demo.parse_args(["--topic", "public medical evidence"])

    assert exc_info.value.code == 2
