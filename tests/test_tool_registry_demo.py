import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO_PATH = ROOT / "labs" / "sprint_01" / "tool_registry_demo.py"


def run_demo(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(DEMO_PATH), *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_dispatches_registered_mock_tool() -> None:
    result = run_demo("--query", "asthma adherence", "--limit", "1")

    output = json.loads(result.stdout)
    assert result.returncode == 0
    assert output["status"] == "success"
    assert output["tool_name"] == "search_pubmed"
    assert output["result"]["records"][0]["source_id"] == "PMID-DEMO-001"
    assert output["network_request_sent"] is False


def test_cli_reports_invalid_arguments_safely() -> None:
    result = run_demo("--limit", "0")

    output = json.loads(result.stdout)
    assert result.returncode == 2
    assert output == {
        "status": "invalid_tool_arguments",
        "error_type": "InvalidToolArgumentsError",
        "tool_name": "search_pubmed",
        "error_count": 1,
        "network_request_sent": False,
    }


def test_cli_reports_unknown_tool_safely() -> None:
    result = run_demo("--tool", "delete_database")

    output = json.loads(result.stdout)
    assert result.returncode == 2
    assert output == {
        "status": "unknown_tool",
        "error_type": "UnknownToolError",
        "tool_name": "delete_database",
        "network_request_sent": False,
    }


def test_cli_reports_timeout_safely() -> None:
    result = run_demo("--scenario", "timeout")

    output = json.loads(result.stdout)
    assert result.returncode == 2
    assert output["status"] == "tool_timeout"
    assert output["tool_name"] == "search_pubmed"
    assert output["timeout_seconds"] > 0
    assert output["network_request_sent"] is False


def test_cli_simulates_search_tools_and_rejects_legacy_metadata_id() -> None:
    expected = {
        "paper": "search_pubmed",
        "trial": "search_trials",
    }

    for scenario, expected_tool in expected.items():
        result = run_demo("--scenario", scenario)
        output = json.loads(result.stdout)

        assert result.returncode == 0
        assert output["status"] == "success"
        assert output["tool_name"] == expected_tool
        assert output["selection_source"] == "simulated_model_response"
        assert output["network_request_sent"] is False

    result = run_demo("--scenario", "metadata")
    output = json.loads(result.stdout)

    assert result.returncode == 2
    assert output == {
        "status": "invalid_tool_arguments",
        "error_type": "InvalidToolArgumentsError",
        "tool_name": "get_source_metadata",
        "error_count": 1,
        "network_request_sent": False,
    }
