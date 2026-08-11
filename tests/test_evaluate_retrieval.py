import json
import sys

from scripts import evaluate_retrieval


def test_eval_cli_outputs_machine_readable_report(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "argv", ["evaluate_retrieval.py"])

    assert evaluate_retrieval.main() == 0

    report = json.loads(capsys.readouterr().out)
    assert report["schema_version"] == "retrieval-eval-v1"
    assert report["evaluated_case_count"] == 33
    assert set(report["metrics"]) == {"bm25", "vector", "hybrid"}
    assert set(report["metrics"]["hybrid"]) == {"hit_at_1", "hit_at_3", "mrr"}
    assert len(report["cases"]) == 33
    assert all("query" not in case for case in report["cases"])
