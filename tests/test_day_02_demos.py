import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def run_module(module: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", module, *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("scenario", "terminal_status", "observation_status", "execution_count"),
    [
        ("invalid", "clarify", "invalid_tool_arguments", 0),
        ("unknown", "refuse", "unknown_tool", 0),
        ("timeout", "refuse", "tool_timeout", 1),
    ],
)
def test_day_02_agent_scenarios_return_safe_observations(
    scenario: str,
    terminal_status: str,
    observation_status: str,
    execution_count: int,
) -> None:
    result = run_module(
        "labs.sprint_02.day_02_agent_loop_demo",
        "--scenario",
        scenario,
    )
    output = json.loads(result.stdout)

    assert result.returncode == 0
    assert output["status"] == terminal_status
    assert output["steps_used"] == 2
    assert output["model_call_count"] == 2
    assert output["tool_execution_count"] == execution_count
    assert output["message_roles"] == ["user", "assistant", "tool", "assistant"]
    assert output["tool_observations"][0]["status"] == observation_status
    assert [step["status"] for step in output["step_logs"]] == [
        observation_status,
        terminal_status,
    ]
    assert output["selection_source"] == "scripted_fake_model"
    assert output["network_request_sent"] is False

    safe_output = json.dumps(
        {
            "tool_observations": output["tool_observations"],
            "step_logs": output["step_logs"],
        },
        ensure_ascii=False,
    )
    assert "diabetes exercise" not in safe_output
    assert '"limit"' not in safe_output


def test_day_02_stream_demo_aggregates_without_network() -> None:
    result = run_module("labs.sprint_02.day_02_stream_demo")
    output = json.loads(result.stdout)

    assert result.returncode == 0
    assert output == {
        "content": "公开证据不足",
        "reasoning_content": "需要检查来源。",
        "finish_reason": "stop",
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 4,
            "total_tokens": 14,
        },
        "chunk_count": 5,
        "network_request_sent": False,
    }
