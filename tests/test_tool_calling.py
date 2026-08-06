import json
from typing import Any

import pytest
from pydantic import ValidationError

from med_evidence_agent.tool_calling import (
    FINALIZE_ANALYSIS_TOOL_NAME,
    GET_SOURCE_METADATA_TOOL_NAME,
    SEARCH_LOCAL_EVIDENCE_TOOL_NAME,
    SEARCH_PUBMED_RAG_TOOL_NAME,
    SEARCH_PUBMED_TOOL_NAME,
    SEARCH_TRIALS_TOOL_NAME,
    GetSourceMetadataArgs,
    SearchLocalEvidenceArgs,
    SearchPubMedArgs,
    SearchPubMedRagArgs,
    SearchTrialsArgs,
    TrialStatus,
    agent_tool_definitions,
    build_search_pubmed_tool_payload,
    build_tool_selection_payload,
    extract_first_tool_call,
    finalize_analysis_parameters_schema,
    finalize_analysis_tool_definition,
    get_source_metadata_tool_definition,
    online_search_pubmed_rag_tool_definition,
    search_local_evidence_parameters_schema,
    search_local_evidence_tool_definition,
    search_pubmed_parameters_schema,
    search_trials_tool_definition,
    validate_search_pubmed_arguments,
)
from med_evidence_agent.tool_errors import InvalidToolCallError


def test_build_payload_declares_one_strict_forced_tool() -> None:
    payload = build_search_pubmed_tool_payload(
        "  2 型糖尿病运动干预的公开论文  ",
        model="deepseek-v4-flash",
        max_tokens=256,
    )

    assert payload["model"] == "deepseek-v4-flash"
    assert payload["max_tokens"] == 256
    assert payload["messages"][-1]["content"].endswith("2 型糖尿病运动干预的公开论文")
    assert len(payload["tools"]) == 1
    assert payload["tools"][0]["function"]["name"] == SEARCH_PUBMED_TOOL_NAME
    assert payload["tools"][0]["function"]["strict"] is True
    assert payload["tool_choice"] == {
        "type": "function",
        "function": {"name": SEARCH_PUBMED_TOOL_NAME},
    }
    json.dumps(payload, ensure_ascii=False)


def test_transport_schema_is_strict_compatible_and_matches_local_model() -> None:
    schema = search_pubmed_parameters_schema()

    assert schema["type"] == "object"
    assert set(schema["properties"]) == set(SearchPubMedArgs.model_fields)
    assert set(schema["required"]) == set(SearchPubMedArgs.model_fields)
    assert schema["additionalProperties"] is False
    assert schema["properties"]["query"]["type"] == "string"
    assert schema["properties"]["limit"] == {
        "type": "integer",
        "description": "Maximum number of public PubMed records to request.",
        "minimum": 1,
        "maximum": 10,
    }

    unsupported_keywords = {"minLength", "maxLength", "minItems", "maxItems"}
    assert not unsupported_keywords.intersection(_nested_keys(schema))


def test_online_pubmed_rag_tool_has_fixed_application_limits() -> None:
    definition = online_search_pubmed_rag_tool_definition()
    schema = definition["function"]["parameters"]

    assert definition["function"]["name"] == SEARCH_PUBMED_RAG_TOOL_NAME
    assert definition["function"]["strict"] is True
    assert set(schema["properties"]) == set(SearchPubMedRagArgs.model_fields) == {"query"}
    assert schema["required"] == ["query"]
    assert schema["additionalProperties"] is False
    assert search_pubmed_parameters_schema()["properties"]["limit"]["maximum"] == 10

    assert SearchPubMedRagArgs.model_validate({"query": "  hypertension evidence  "}) == (
        SearchPubMedRagArgs(query="hypertension evidence")
    )
    for payload in (
        {"query": "---"},
        {"query": "public evidence", "limit": 5},
    ):
        with pytest.raises(ValidationError):
            SearchPubMedRagArgs.model_validate(payload)


def test_auto_selection_payload_declares_all_three_tools() -> None:
    payload = build_tool_selection_payload(
        "公开临床试验登记",
        model="deepseek-v4-flash",
    )

    assert payload["tool_choice"] == "auto"
    assert {tool["function"]["name"] for tool in payload["tools"]} == {
        SEARCH_PUBMED_TOOL_NAME,
        SEARCH_TRIALS_TOOL_NAME,
        GET_SOURCE_METADATA_TOOL_NAME,
    }
    assert all(tool["function"]["strict"] is True for tool in payload["tools"])


def test_agent_declares_strict_local_evidence_and_terminal_tools() -> None:
    definitions = agent_tool_definitions()
    local_definition = search_local_evidence_tool_definition()
    terminal_definition = finalize_analysis_tool_definition()

    assert len(definitions) == 5
    assert local_definition in definitions
    assert terminal_definition in definitions
    assert local_definition["function"]["name"] == SEARCH_LOCAL_EVIDENCE_TOOL_NAME
    assert local_definition["function"]["strict"] is True
    assert terminal_definition["function"]["name"] == FINALIZE_ANALYSIS_TOOL_NAME
    assert terminal_definition["function"]["strict"] is True


def test_terminal_tool_schema_is_strict_compatible() -> None:
    schema = finalize_analysis_parameters_schema()

    assert set(schema["properties"]) == {"status", "content", "source_ids"}
    assert set(schema["required"]) == set(schema["properties"])
    assert schema["additionalProperties"] is False
    assert schema["properties"]["status"]["enum"] == ["answer", "clarify", "refuse"]
    assert not {"minLength", "maxLength", "minItems", "maxItems"}.intersection(_nested_keys(schema))


def test_local_evidence_schema_matches_bounded_local_arguments_model() -> None:
    schema = search_local_evidence_parameters_schema()

    assert set(schema["properties"]) == set(SearchLocalEvidenceArgs.model_fields)
    assert set(schema["required"]) == set(SearchLocalEvidenceArgs.model_fields)
    assert schema["additionalProperties"] is False
    assert schema["properties"]["limit"]["maximum"] == 10
    assert not {"minLength", "maxLength"}.intersection(_nested_keys(schema))

    assert SearchLocalEvidenceArgs.model_validate(
        {"query": "  structured exercise evidence  ", "limit": 3}
    ) == SearchLocalEvidenceArgs(query="structured exercise evidence", limit=3)

    for payload in (
        {"query": "---", "limit": 1},
        {"query": "public evidence", "limit": 11},
        {"query": "public evidence", "limit": 1, "private": True},
    ):
        with pytest.raises(ValidationError):
            SearchLocalEvidenceArgs.model_validate(payload)


@pytest.mark.parametrize(
    ("definition", "arguments_model", "expected_fields"),
    [
        (
            search_trials_tool_definition(),
            SearchTrialsArgs,
            {"condition", "status", "limit"},
        ),
        (
            get_source_metadata_tool_definition(),
            GetSourceMetadataArgs,
            {"source_id"},
        ),
    ],
)
def test_additional_tool_schemas_match_local_models_and_strict_rules(
    definition: dict[str, Any],
    arguments_model: type[SearchTrialsArgs] | type[GetSourceMetadataArgs],
    expected_fields: set[str],
) -> None:
    schema = definition["function"]["parameters"]

    assert set(schema["properties"]) == expected_fields
    assert set(schema["required"]) == expected_fields
    assert set(arguments_model.model_fields) == expected_fields
    assert schema["additionalProperties"] is False
    assert not {"minLength", "maxLength", "minItems", "maxItems"}.intersection(_nested_keys(schema))


@pytest.mark.parametrize("source_id", ["PMID-12345678", "NCT01234567"])
def test_source_metadata_arguments_accept_canonical_public_ids(source_id: str) -> None:
    assert (
        GetSourceMetadataArgs.model_validate({"source_id": f"  {source_id}  "}).source_id
        == source_id
    )


@pytest.mark.parametrize(
    "source_id",
    ["PMID-ABC", "PMID12345678", "NCT-01234567", "NCT123", "PMCID-12345678"],
)
def test_source_metadata_arguments_reject_noncanonical_ids(source_id: str) -> None:
    with pytest.raises(ValidationError):
        GetSourceMetadataArgs.model_validate({"source_id": source_id})


def test_extract_first_tool_call_validates_response_shape() -> None:
    call = extract_first_tool_call(
        {
            "choices": [
                {
                    "message": {
                        "tool_calls": [
                            {
                                "id": "call-trial-001",
                                "type": "function",
                                "function": {
                                    "name": SEARCH_TRIALS_TOOL_NAME,
                                    "arguments": json.dumps(
                                        {
                                            "condition": "Alzheimer disease",
                                            "status": "recruiting",
                                            "limit": 3,
                                        }
                                    ),
                                },
                            }
                        ]
                    }
                }
            ]
        }
    )

    assert call.id == "call-trial-001"
    assert call.function.name == SEARCH_TRIALS_TOOL_NAME
    assert SearchTrialsArgs.model_validate_json(call.function.arguments) == SearchTrialsArgs(
        condition="Alzheimer disease",
        status=TrialStatus.RECRUITING,
        limit=3,
    )


@pytest.mark.parametrize(
    "envelope",
    [
        {},
        {"choices": []},
        {"choices": [{"message": {"tool_calls": []}}]},
        {
            "choices": [
                {
                    "message": {
                        "tool_calls": [
                            {
                                "id": "call-invalid",
                                "type": "other",
                                "function": {"name": "x", "arguments": "{}"},
                            }
                        ]
                    }
                }
            ]
        },
    ],
)
def test_extract_first_tool_call_rejects_invalid_response(envelope: dict[str, Any]) -> None:
    with pytest.raises(InvalidToolCallError):
        extract_first_tool_call(envelope)


def test_validate_arguments_returns_normalized_model() -> None:
    arguments = json.dumps(
        {"query": "  type 2 diabetes exercise  ", "limit": 5},
        ensure_ascii=False,
    )

    validated = validate_search_pubmed_arguments(arguments)

    assert validated == SearchPubMedArgs(query="type 2 diabetes exercise", limit=5)


@pytest.mark.parametrize(
    "arguments",
    [
        "not-json",
        json.dumps({"query": " ", "limit": 5}),
        json.dumps({"query": "ab", "limit": 5}),
        json.dumps({"query": "x" * 301, "limit": 5}),
        json.dumps({"query": "diabetes", "limit": 0}),
        json.dumps({"query": "diabetes", "limit": 11}),
        json.dumps({"query": "diabetes", "limit": "5"}),
        json.dumps({"query": "diabetes", "limit": True}),
        json.dumps({"query": "diabetes"}),
        json.dumps({"query": "diabetes", "limit": 5, "diagnosis": "forbidden"}),
    ],
)
def test_validate_arguments_rejects_invalid_json_and_fields(arguments: str) -> None:
    with pytest.raises(ValidationError):
        validate_search_pubmed_arguments(arguments)


@pytest.mark.parametrize(
    ("topic", "model", "max_tokens"),
    [
        (" ", "deepseek-v4-flash", 256),
        ("公开医学主题", " ", 256),
        ("公开医学主题", "deepseek-v4-flash", 0),
    ],
)
def test_build_payload_rejects_invalid_local_inputs(
    topic: str,
    model: str,
    max_tokens: int,
) -> None:
    with pytest.raises(ValueError):
        build_search_pubmed_tool_payload(topic, model=model, max_tokens=max_tokens)


def _nested_keys(value: Any) -> set[str]:
    if isinstance(value, dict):
        keys = set(value)
        for nested_value in value.values():
            keys.update(_nested_keys(nested_value))
        return keys
    if isinstance(value, list):
        keys: set[str] = set()
        for nested_value in value:
            keys.update(_nested_keys(nested_value))
        return keys
    return set()
