import json
from typing import Any

import pytest
from pydantic import ValidationError

from med_evidence_agent.tool_calling import (
    SEARCH_PUBMED_TOOL_NAME,
    SearchPubMedArgs,
    build_search_pubmed_tool_payload,
    search_pubmed_parameters_schema,
    validate_search_pubmed_arguments,
)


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
