import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO_PATH = ROOT / "labs" / "sprint_01" / "search_pubmed_tool_call_demo.py"


def test_cli_prints_validated_offline_request() -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(DEMO_PATH),
            "--topic",
            "公开哮喘依从性研究",
            "--query",
            "asthma adherence",
            "--limit",
            "3",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    output = json.loads(result.stdout)
    assert result.returncode == 0
    assert output["request_payload"]["tools"][0]["function"]["name"] == "search_pubmed"
    assert output["validated_arguments"] == {
        "query": "asthma adherence",
        "limit": 3,
    }
    assert output["network_request_sent"] is False


def test_cli_rejects_invalid_arguments_before_any_request() -> None:
    result = subprocess.run(
        [sys.executable, str(DEMO_PATH), "--limit", "0"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 2
    assert "SearchPubMedArgs" in result.stderr
