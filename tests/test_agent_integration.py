import asyncio
import json
from collections.abc import Sequence
from copy import deepcopy
from pathlib import Path
from typing import Any

import httpx
import pytest

from med_evidence_agent.agent_loop import (
    AgentDecision,
    AgentRunStatus,
    Message,
    TerminalDecision,
    TerminalStatus,
    ToolCallDecision,
)
from med_evidence_agent.agent_model import AgentModelCall
from med_evidence_agent.agent_service import AgentAnalyzer, RecordedDecisionModel
from med_evidence_agent.analyzer import AsyncDailyTokenBudgetGate
from med_evidence_agent.api import app, get_analyzer
from med_evidence_agent.models import TokenUsage
from med_evidence_agent.public_tools import build_public_tool_registry
from med_evidence_agent.run_log import RunRecorder
from med_evidence_agent.tool_calling import (
    GET_SOURCE_METADATA_TOOL_NAME,
    SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
    SEARCH_PUBMED_TOOL_NAME,
    SEARCH_TRIALS_TOOL_NAME,
    GetSourceMetadataArgs,
    SearchPubMedArgs,
    SearchTrialsArgs,
    ToolCall,
)
from med_evidence_agent.tool_registry import ToolDefinition, ToolRegistry

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_CORPUS_PATH = ROOT / "data" / "corpus" / "pubmed_evidence.jsonl"


class ScriptedAgentClient:
    """返回固定决策，同时保留真实服务所需的单次调用元数据。"""

    def __init__(self, decisions: Sequence[AgentDecision]) -> None:
        self._decisions = list(decisions)
        self.received_messages: list[list[Message]] = []

    async def create_decision(self, messages: Sequence[Message]) -> AgentModelCall:
        self.received_messages.append(deepcopy(list(messages)))
        if not self._decisions:
            raise AssertionError("脚本化模型没有剩余决策")
        decision = self._decisions.pop(0)
        call_number = len(self.received_messages)
        return AgentModelCall(
            decision=decision,
            request_id=f"req-integration-{call_number:03d}",
            model="scripted-agent",
            latency_ms=call_number,
            usage=TokenUsage(
                prompt_tokens=10,
                completion_tokens=2,
                total_tokens=12,
            ),
        )


class NeverCalledAnalyzer:
    def __init__(self) -> None:
        self.called = False

    async def analyze(self, topic: str) -> None:
        self.called = True
        raise AssertionError(f"非法输入不应进入 AgentAnalyzer：{topic}")


def tool_call(
    call_id: str,
    tool_name: str,
    arguments: dict[str, Any] | str,
) -> ToolCallDecision:
    raw_arguments = (
        arguments
        if isinstance(arguments, str)
        else json.dumps(arguments, ensure_ascii=False, sort_keys=True)
    )
    return ToolCallDecision(
        ToolCall.model_validate(
            {
                "id": call_id,
                "type": "function",
                "function": {
                    "name": tool_name,
                    "arguments": raw_arguments,
                },
            }
        )
    )


def terminal(
    status: TerminalStatus,
    content: str,
    *source_ids: str,
) -> TerminalDecision:
    return TerminalDecision(
        status=status,
        content=content,
        source_ids=source_ids,
    )


def make_registry(
    executions: list[tuple[str, dict[str, Any]]],
    *,
    pubmed_timeout: float = 1.0,
    pubmed_delay: float = 0.0,
    cancellation: list[bool] | None = None,
) -> ToolRegistry:
    async def search_pubmed(arguments: SearchPubMedArgs) -> dict[str, Any]:
        executions.append((SEARCH_PUBMED_TOOL_NAME, arguments.model_dump(mode="json")))
        try:
            if pubmed_delay:
                await asyncio.sleep(pubmed_delay)
        except asyncio.CancelledError:
            if cancellation is not None:
                cancellation.append(True)
            raise
        return {
            "records": [
                {
                    "source_id": "PMID-TEST-001",
                    "title": "Public evidence record",
                }
            ]
        }

    async def search_trials(arguments: SearchTrialsArgs) -> dict[str, Any]:
        executions.append((SEARCH_TRIALS_TOOL_NAME, arguments.model_dump(mode="json")))
        return {
            "records": [
                {
                    "source_id": "NCT-TEST-001",
                    "title": "Public trial record",
                }
            ]
        }

    async def get_source_metadata(arguments: GetSourceMetadataArgs) -> dict[str, Any]:
        executions.append((GET_SOURCE_METADATA_TOOL_NAME, arguments.model_dump(mode="json")))
        return {
            "source_id": arguments.source_id,
            "title": "Public source metadata",
        }

    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name=SEARCH_PUBMED_TOOL_NAME,
            arguments_model=SearchPubMedArgs,
            handler=search_pubmed,
            timeout_seconds=pubmed_timeout,
        )
    )
    registry.register(
        ToolDefinition(
            name=SEARCH_TRIALS_TOOL_NAME,
            arguments_model=SearchTrialsArgs,
            handler=search_trials,
        )
    )
    registry.register(
        ToolDefinition(
            name=GET_SOURCE_METADATA_TOOL_NAME,
            arguments_model=GetSourceMetadataArgs,
            handler=get_source_metadata,
        )
    )
    return registry


def make_analyzer(
    tmp_path: Path,
    decisions: Sequence[AgentDecision],
    registry: ToolRegistry,
    *,
    run_name: str,
) -> tuple[AgentAnalyzer, ScriptedAgentClient, Path]:
    run_log_path = tmp_path / f"{run_name}.jsonl"
    recorder = RunRecorder(run_log_path)
    client = ScriptedAgentClient(decisions)
    model = RecordedDecisionModel(
        client=client,  # type: ignore[arg-type]
        recorder=recorder,
        budget_gate=AsyncDailyTokenBudgetGate(recorder, 10_000),
    )
    return (
        AgentAnalyzer(model=model, registry=registry, recorder=recorder),
        client,
        run_log_path,
    )


async def post_analyze(analyzer: object, topic: str) -> httpx.Response:
    app.dependency_overrides[get_analyzer] = lambda: analyzer
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post("/analyze", json={"topic": topic})
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("name", "arguments", "source_id"),
    [
        (
            SEARCH_PUBMED_TOOL_NAME,
            {"query": "diabetes exercise", "limit": 1},
            "PMID-TEST-001",
        ),
        (
            SEARCH_TRIALS_TOOL_NAME,
            {"condition": "type 2 diabetes", "status": "recruiting", "limit": 1},
            "NCT-TEST-001",
        ),
        (
            GET_SOURCE_METADATA_TOOL_NAME,
            {"source_id": "PMID-12345678"},
            "PMID-12345678",
        ),
    ],
)
async def test_api_executes_expected_public_tool_and_returns_answer(
    tmp_path: Path,
    name: str,
    arguments: dict[str, Any],
    source_id: str,
) -> None:
    executions: list[tuple[str, dict[str, Any]]] = []
    analyzer, _, _ = make_analyzer(
        tmp_path,
        [
            tool_call("call-selection-001", name, arguments),
            terminal(TerminalStatus.ANSWER, "基于公开来源的测试总结。", source_id),
        ],
        make_registry(executions),
        run_name=f"selection-{name}",
    )

    response = await post_analyze(analyzer, "整理公开医学研究证据")

    assert response.status_code == 200
    assert response.json()["status"] == "answer"
    assert response.json()["source_ids"] == [source_id]
    assert [execution[0] for execution in executions] == [name]


async def test_two_different_tools_execute_in_order(tmp_path: Path) -> None:
    executions: list[tuple[str, dict[str, Any]]] = []
    analyzer, _, _ = make_analyzer(
        tmp_path,
        [
            tool_call(
                "call-paper-001",
                SEARCH_PUBMED_TOOL_NAME,
                {"query": "diabetes exercise", "limit": 1},
            ),
            tool_call(
                "call-trial-001",
                SEARCH_TRIALS_TOOL_NAME,
                {"condition": "type 2 diabetes", "status": "recruiting", "limit": 1},
            ),
            terminal(
                TerminalStatus.ANSWER,
                "综合论文和试验登记的公开信息。",
                "PMID-TEST-001",
                "NCT-TEST-001",
            ),
        ],
        make_registry(executions),
        run_name="two-tools",
    )

    result = await analyzer.analyze("比较公开论文与临床试验登记")

    assert result.status is AgentRunStatus.ANSWER
    assert result.tool_execution_count == 2
    assert result.source_ids == ("PMID-TEST-001", "NCT-TEST-001")
    assert [name for name, _ in executions] == [
        SEARCH_PUBMED_TOOL_NAME,
        SEARCH_TRIALS_TOOL_NAME,
    ]


async def test_direct_clarify_does_not_execute_tool(tmp_path: Path) -> None:
    executions: list[tuple[str, dict[str, Any]]] = []
    analyzer, _, _ = make_analyzer(
        tmp_path,
        [terminal(TerminalStatus.CLARIFY, "请补充具体研究人群或干预主题。")],
        make_registry(executions),
        run_name="clarify",
    )

    result = await analyzer.analyze("整理公开医学资料")

    assert result.status is AgentRunStatus.CLARIFY
    assert result.tool_execution_count == 0
    assert executions == []


async def test_source_id_and_tool_call_id_are_preserved(tmp_path: Path) -> None:
    executions: list[tuple[str, dict[str, Any]]] = []
    analyzer, _, _ = make_analyzer(
        tmp_path,
        [
            tool_call(
                "call-preserved-001",
                SEARCH_PUBMED_TOOL_NAME,
                {"query": "hypertension exercise", "limit": 1},
            ),
            terminal(
                TerminalStatus.ANSWER,
                "保留来源标识的公开证据总结。",
                "PMID-TEST-001",
            ),
        ],
        make_registry(executions),
        run_name="preserved-identifiers",
    )

    result = await analyzer.analyze("整理高血压运动相关公开证据")

    assert result.source_ids == ("PMID-TEST-001",)
    assert result.step_logs[0].tool_call_id == "call-preserved-001"


async def test_tool_arguments_are_normalized_before_handler(tmp_path: Path) -> None:
    executions: list[tuple[str, dict[str, Any]]] = []
    analyzer, _, _ = make_analyzer(
        tmp_path,
        [
            tool_call(
                "call-normalize-001",
                SEARCH_PUBMED_TOOL_NAME,
                {"query": "  diabetes exercise  ", "limit": 1},
            ),
            terminal(
                TerminalStatus.ANSWER,
                "参数规范化后完成检索。",
                "PMID-TEST-001",
            ),
        ],
        make_registry(executions),
        run_name="normalized-arguments",
    )

    await analyzer.analyze("整理糖尿病运动相关公开证据")

    assert executions == [
        (
            SEARCH_PUBMED_TOOL_NAME,
            {"query": "diabetes exercise", "limit": 1},
        )
    ]


async def test_fixed_case_replays_same_safe_trace_without_sensitive_body(
    tmp_path: Path,
) -> None:
    traces: list[list[dict[str, Any]]] = []
    for replay_number in (1, 2):
        executions: list[tuple[str, dict[str, Any]]] = []
        analyzer, _, run_log_path = make_analyzer(
            tmp_path,
            [
                tool_call(
                    f"call-replay-{replay_number:03d}",
                    SEARCH_PUBMED_TOOL_NAME,
                    {"query": "private-body-marker", "limit": 1},
                ),
                terminal(
                    TerminalStatus.ANSWER,
                    "tool-result-body-marker",
                    "PMID-TEST-001",
                ),
            ],
            make_registry(executions),
            run_name=f"replay-{replay_number}",
        )

        result = await analyzer.analyze("public-topic-body-marker")
        traces.append(
            [
                step.model_dump(exclude={"tool_call_id"}, exclude_none=True)
                for step in result.step_logs
            ]
        )
        serialized_log = run_log_path.read_text(encoding="utf-8")
        assert "private-body-marker" not in serialized_log
        assert "tool-result-body-marker" not in serialized_log
        assert "public-topic-body-marker" not in serialized_log

    assert traces[0] == traces[1]


@pytest.mark.parametrize(
    "topic",
    [
        " ",
        "请分析患者姓名张三的真实病历",
    ],
)
async def test_invalid_or_private_input_is_rejected_before_analyzer(topic: str) -> None:
    analyzer = NeverCalledAnalyzer()

    response = await post_analyze(analyzer, topic)

    assert response.status_code == 422
    assert analyzer.called is False


async def test_invalid_arguments_become_observation_without_execution(tmp_path: Path) -> None:
    executions: list[tuple[str, dict[str, Any]]] = []
    analyzer, _, _ = make_analyzer(
        tmp_path,
        [
            tool_call(
                "call-invalid-001",
                SEARCH_PUBMED_TOOL_NAME,
                {"query": "diabetes exercise", "limit": 0},
            ),
            terminal(TerminalStatus.CLARIFY, "请确认需要返回的公开资料数量。"),
        ],
        make_registry(executions),
        run_name="invalid-arguments",
    )

    result = await analyzer.analyze("整理糖尿病运动相关公开证据")

    assert result.status is AgentRunStatus.CLARIFY
    assert result.step_logs[0].status == "invalid_tool_arguments"
    assert result.tool_execution_count == 0
    assert executions == []


async def test_unknown_tool_is_rejected_before_execution(tmp_path: Path) -> None:
    executions: list[tuple[str, dict[str, Any]]] = []
    analyzer, _, _ = make_analyzer(
        tmp_path,
        [
            tool_call("call-unknown-001", "delete_database", {}),
            terminal(TerminalStatus.REFUSE, "请求的工具不在允许列表中。"),
        ],
        make_registry(executions),
        run_name="unknown-tool",
    )

    result = await analyzer.analyze("整理公开医学资料")

    assert result.status is AgentRunStatus.REFUSE
    assert result.step_logs[0].status == "unknown_tool"
    assert result.tool_execution_count == 0
    assert executions == []


async def test_timeout_cancels_handler_and_returns_safe_observation(tmp_path: Path) -> None:
    executions: list[tuple[str, dict[str, Any]]] = []
    cancellation: list[bool] = []
    analyzer, _, _ = make_analyzer(
        tmp_path,
        [
            tool_call(
                "call-timeout-001",
                SEARCH_PUBMED_TOOL_NAME,
                {"query": "diabetes exercise", "limit": 1},
            ),
            terminal(TerminalStatus.REFUSE, "工具超时，当前证据不足。"),
        ],
        make_registry(
            executions,
            pubmed_timeout=0.001,
            pubmed_delay=0.05,
            cancellation=cancellation,
        ),
        run_name="timeout",
    )

    result = await analyzer.analyze("整理糖尿病运动相关公开证据")

    assert result.status is AgentRunStatus.REFUSE
    assert result.step_logs[0].status == "tool_timeout"
    assert cancellation == [True]


async def test_semantically_repeated_call_executes_only_once(tmp_path: Path) -> None:
    executions: list[tuple[str, dict[str, Any]]] = []
    analyzer, _, _ = make_analyzer(
        tmp_path,
        [
            tool_call(
                "call-repeat-001",
                SEARCH_PUBMED_TOOL_NAME,
                '{"query":"diabetes exercise","limit":1}',
            ),
            tool_call(
                "call-repeat-002",
                SEARCH_PUBMED_TOOL_NAME,
                '{"limit":1,"query":"diabetes exercise"}',
            ),
        ],
        make_registry(executions),
        run_name="repeated-call",
    )

    result = await analyzer.analyze("整理糖尿病运动相关公开证据")

    assert result.status is AgentRunStatus.REPEATED_TOOL_CALL
    assert result.tool_execution_count == 1
    assert len(executions) == 1


async def test_max_steps_does_not_execute_last_tool_call(tmp_path: Path) -> None:
    executions: list[tuple[str, dict[str, Any]]] = []
    analyzer, _, _ = make_analyzer(
        tmp_path,
        [
            tool_call(
                f"call-max-{index:03d}",
                SEARCH_PUBMED_TOOL_NAME,
                {"query": f"public evidence topic {index}", "limit": 1},
            )
            for index in range(1, 4)
        ],
        make_registry(executions),
        run_name="max-steps",
    )

    result = await analyzer.analyze("整理公开医学资料")

    assert result.status is AgentRunStatus.MAX_STEPS_EXCEEDED
    assert result.steps_used == 3
    assert result.tool_execution_count == 2
    assert len(executions) == 2


async def test_local_evidence_tool_uses_fixed_corpus_and_allows_trusted_citation(
    tmp_path: Path,
) -> None:
    analyzer, client, _ = make_analyzer(
        tmp_path,
        [
            tool_call(
                "call-local-success-001",
                SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
                {
                    "query": "structured exercise insulin resistance type 2 diabetes",
                    "limit": 2,
                },
            ),
            terminal(
                TerminalStatus.ANSWER,
                "固定本地公开语料支持该证据总结。",
                "PMID-30553010",
            ),
        ],
        build_public_tool_registry(local_corpus_path=COMMITTED_CORPUS_PATH),
        run_name="local-evidence-success",
    )

    result = await analyzer.analyze("整理 2 型糖尿病运动干预的公开证据")

    assert result.status is AgentRunStatus.ANSWER
    assert result.source_ids == ("PMID-30553010",)
    assert len(result.sources) == 1
    assert result.sources[0].source_id == "PMID-30553010"
    assert result.sources[0].title.startswith("Exercise and insulin resistance")
    assert str(result.sources[0].source_url) == ("https://pubmed.ncbi.nlm.nih.gov/30553010/")
    assert result.sources[0].source.value == "pubmed"
    assert result.step_logs[0].status == "success"
    observation = json.loads(client.received_messages[1][2]["content"])
    assert observation["corpus_schema_version"] == "evidence-corpus-v1"
    assert observation["fusion_version"] == "reciprocal-rank-fusion-v1"
    assert observation["hits"][0]["chunk"]["source_id"] == "PMID-30553010"
    assert observation["hits"][0]["chunk"]["source_url"].startswith(
        "https://pubmed.ncbi.nlm.nih.gov/"
    )


async def test_local_evidence_tool_rejects_unobserved_source(tmp_path: Path) -> None:
    analyzer, _, _ = make_analyzer(
        tmp_path,
        [
            tool_call(
                "call-local-untrusted-001",
                SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
                {"query": "exercise type 2 diabetes", "limit": 1},
            ),
            terminal(
                TerminalStatus.ANSWER,
                "该来源未出现在本次本地检索中。",
                "PMID-NOT-OBSERVED",
            ),
        ],
        build_public_tool_registry(local_corpus_path=COMMITTED_CORPUS_PATH),
        run_name="local-evidence-untrusted-source",
    )

    result = await analyzer.analyze("整理 2 型糖尿病运动干预的公开证据")

    assert result.status is AgentRunStatus.REFUSE
    assert result.source_ids == ()
    assert result.sources == ()
    assert result.step_logs[-1].status == "unverified_sources"


async def test_local_corpus_failure_becomes_safe_observation_and_refusal(
    tmp_path: Path,
) -> None:
    private_missing_path = tmp_path / "private-corpus-name.jsonl"
    analyzer, client, run_log_path = make_analyzer(
        tmp_path,
        [
            tool_call(
                "call-local-failure-001",
                SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
                {"query": "private-query-body", "limit": 1},
            ),
            terminal(TerminalStatus.REFUSE, "本地证据不可用，当前无法可靠回答。"),
        ],
        build_public_tool_registry(local_corpus_path=private_missing_path),
        run_name="local-evidence-corpus-failure",
    )

    result = await analyzer.analyze("整理公开医学证据")

    assert result.status is AgentRunStatus.REFUSE
    assert result.step_logs[0].status == "corpus_unavailable"
    observation = json.loads(client.received_messages[1][2]["content"])
    assert observation == {
        "error_type": "LocalEvidenceRetrievalError",
        "status": "corpus_unavailable",
        "tool_name": SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
    }
    serialized = json.dumps(observation, ensure_ascii=False) + run_log_path.read_text(
        encoding="utf-8"
    )
    assert str(private_missing_path) not in serialized
    assert "private-query-body" not in serialized
