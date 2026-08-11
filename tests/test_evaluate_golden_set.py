from scripts import evaluate_golden_set


def test_golden_set_eval_cli_outputs_machine_readable_report(capsys) -> None:
    assert evaluate_golden_set.main([]) == 0

    output = capsys.readouterr().out
    assert '"schema_version":"golden-set-coverage-eval-v1"' in output
    assert '"case_count":89' in output
    assert '"passed":true' in output
