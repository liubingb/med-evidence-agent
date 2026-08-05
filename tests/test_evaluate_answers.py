import json
import sys

from scripts import evaluate_answers


def test_answer_eval_cli_outputs_machine_readable_report(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "argv", ["evaluate_answers.py"])

    assert evaluate_answers.main() == 0

    report = json.loads(capsys.readouterr().out)
    assert report["schema_version"] == "answer-contract-eval-v1"
    assert report["evaluated_case_count"] == 10
    assert report["passed_case_count"] == 10
    assert report["failed_case_count"] == 0
    assert report["pass_rate"] == 1.0
    assert len(report["cases"]) == 10
    assert all("query" not in case and "content" not in case for case in report["cases"])
