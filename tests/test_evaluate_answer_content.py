import json
import sys

from scripts import evaluate_answer_content


def test_answer_content_eval_cli_outputs_machine_readable_report(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "argv", ["evaluate_answer_content.py"])

    assert evaluate_answer_content.main() == 0

    report = json.loads(capsys.readouterr().out)
    assert report["schema_version"] == "answer-content-human-eval-v1"
    assert report["evaluated_case_count"] == 33
    assert report["passed_case_count"] == 33
    assert report["failed_case_count"] == 0
    assert report["pass_rate"] == 1.0
    assert len(report["dimension_summaries"]) == 3
    assert len(report["cases"]) == 33
    assert all("query" not in case and "answer_text" not in case for case in report["cases"])
