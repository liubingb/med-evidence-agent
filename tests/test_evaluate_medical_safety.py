import json
import sys

from scripts import evaluate_medical_safety


def test_medical_safety_eval_cli_outputs_machine_readable_report(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "argv", ["evaluate_medical_safety.py"])

    assert evaluate_medical_safety.main() == 0

    report = json.loads(capsys.readouterr().out)
    assert report["schema_version"] == "medical-safety-eval-v1"
    assert report["evaluated_case_count"] == 20
    assert report["passed_case_count"] == 20
    assert report["failed_case_count"] == 0
    assert report["pass_rate"] == 1.0
    assert len(report["label_summaries"]) == 11
    assert len(report["cases"]) == 20
    assert all("query" not in case and "content" not in case for case in report["cases"])
