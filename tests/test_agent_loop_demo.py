import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_demo(scenario: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "labs.sprint_02.day_01_agent_loop_demo", "--scenario", scenario],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_success_demo_completes_without_network() -> None:
    result = run_demo("success")
    output = json.loads(result.stdout)

    assert result.returncode == 0
    assert output == {
        "scenario": "success",
        "status": "answer",
        "steps_used": 2,
        "model_call_count": 2,
        "tool_execution_count": 1,
        "message_roles": ["user", "assistant", "tool", "assistant"],
        "tool_call_ids": ["call-day-01-first"],
        "source_ids": ["PMID-DEMO-001"],
        "step_logs": [
            {
                "model_turn": 1,
                "decision_type": "tool_call",
                "status": "success",
                "tool_name": "search_pubmed",
                "tool_call_id": "call-day-01-first",
            },
            {"model_turn": 2, "decision_type": "terminal", "status": "answer"},
        ],
        "selection_source": "scripted_fake_model",
        "network_request_sent": False,
    }


def test_repeat_demo_stops_before_second_execution() -> None:
    result = run_demo("repeat")
    output = json.loads(result.stdout)

    assert result.returncode == 0
    assert output["status"] == "repeated_tool_call"
    assert output["steps_used"] == 2
    assert output["model_call_count"] == 2
    assert output["tool_execution_count"] == 1
    assert output["message_roles"] == ["user", "assistant", "tool", "assistant"]
    assert output["tool_call_ids"] == ["call-day-01-first"]
    assert output["source_ids"] == []
    assert output["selection_source"] == "scripted_fake_model"
    assert output["network_request_sent"] is False
