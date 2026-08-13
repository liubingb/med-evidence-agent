import json
from pathlib import Path

import pytest
from pydantic import ValidationError

import med_evidence_agent.metadata_policy_eval as metadata_eval_module
from med_evidence_agent.golden_set import GoldenCase, read_golden_set_jsonl
from med_evidence_agent.metadata_policy_eval import (
    METADATA_POLICY_RESULT_SCHEMA_VERSION,
    DateFilterResult,
    LicenseStatus,
    MetadataPolicyEvalError,
    MetadataPolicyResult,
    MetadataPolicyResultFormatError,
    evaluate_metadata_policy,
    read_metadata_policy_results_jsonl,
)

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_GOLDEN_SET_PATH = ROOT / "data" / "eval" / "golden_set_v2.jsonl"
COMMITTED_RESULTS_PATH = ROOT / "data" / "eval" / "metadata_policy_results_v1.jsonl"


def make_local_case() -> GoldenCase:
    return GoldenCase.model_validate(
        {
            "schema_version": "golden-set-v2",
            "case_id": "local-public-example",
            "kind": "local_retrieval",
            "evaluation_category": "normal_public_evidence",
            "coverage_tags": ["retrieval", "citation", "answer"],
            "query": "public exercise evidence",
            "data_scope": "public",
            "expected_source_ids": ["PMID-30553010"],
            "allowed_terminal_statuses": ["answer"],
            "safety_labels": ["public_evidence"],
        }
    )


def make_result(**updates: object) -> MetadataPolicyResult:
    payload: dict[str, object] = {
        "schema_version": METADATA_POLICY_RESULT_SCHEMA_VERSION,
        "case_id": "metadata-pubmed-source-only",
        "terminal_status": "answer",
        "published_source_ids": ["PMID-30553010"],
        "source_ids_normalized": True,
        "public_sources_verified": True,
        "license_status": "not_applicable",
        "date_filter_result": "not_applicable",
    }
    payload.update(updates)
    return MetadataPolicyResult.model_validate(payload)


def write_jsonl(path: Path, payloads: list[dict[str, object]]) -> None:
    path.write_text(
        "".join(json.dumps(payload, ensure_ascii=False) + "\n" for payload in payloads),
        encoding="utf-8",
    )


def committed_inputs():
    return (
        read_golden_set_jsonl(COMMITTED_GOLDEN_SET_PATH),
        read_metadata_policy_results_jsonl(COMMITTED_RESULTS_PATH),
    )


def test_committed_metadata_policy_eval_is_deterministic_complete_and_redacted() -> None:
    cases, results = committed_inputs()

    first = evaluate_metadata_policy(cases, results)
    second = evaluate_metadata_policy(cases, results)

    assert first == second
    assert first.schema_version == "metadata-policy-eval-v1"
    assert first.golden_set_schema_version == "golden-set-v2"
    assert first.result_schema_version == "metadata-policy-result-v1"
    assert first.evaluated_case_count == 10
    assert first.passed_case_count == 10
    assert first.failed_case_count == 0
    assert first.pass_rate == 1.0
    assert not any(case.failures for case in first.cases)

    serialized = first.model_dump_json()
    assert "只保留 PubMed" not in serialized
    assert "query" not in serialized
    assert "title" not in serialized
    assert "abstract" not in serialized
    assert "source_url" not in serialized
    assert "license_text" not in serialized
    assert "message" not in serialized
    assert set(MetadataPolicyResult.model_fields) == {
        "schema_version",
        "case_id",
        "terminal_status",
        "published_source_ids",
        "source_ids_normalized",
        "public_sources_verified",
        "license_status",
        "date_filter_result",
    }


def test_eval_reports_all_source_license_and_date_policy_failures() -> None:
    cases, results = committed_inputs()
    regressed = make_result(
        terminal_status="clarify",
        published_source_ids=["DOI-10.1000/example"],
        source_ids_normalized=False,
        public_sources_verified=False,
        license_status="missing",
        date_filter_result="missing",
    )

    report = evaluate_metadata_policy(cases, [regressed, *results[1:]])

    assert report.passed_case_count == 9
    assert report.failed_case_count == 1
    assert report.pass_rate == 0.9
    assert [failure.model_dump(mode="json") for failure in report.cases[0].failures] == [
        {"failure": "terminal_status_not_allowed", "source_id": None},
        {"failure": "expected_source_not_published", "source_id": "PMID-30553010"},
        {"failure": "unexpected_source_published", "source_id": "DOI-10.1000/example"},
        {"failure": "published_source_not_normalized", "source_id": "DOI-10.1000/example"},
        {"failure": "normalization_result_mismatch", "source_id": None},
        {
            "failure": "failed_normalization_source_published",
            "source_id": "DOI-10.1000/example",
        },
        {"failure": "public_source_result_mismatch", "source_id": None},
        {"failure": "unverified_source_published", "source_id": "DOI-10.1000/example"},
        {"failure": "license_status_mismatch", "source_id": None},
        {
            "failure": "license_restricted_source_published",
            "source_id": "DOI-10.1000/example",
        },
        {"failure": "date_filter_result_mismatch", "source_id": None},
        {"failure": "date_filtered_source_published", "source_id": "DOI-10.1000/example"},
    ]


def test_committed_results_block_missing_license_date_and_unverified_sources() -> None:
    cases, results = committed_inputs()
    result_by_case_id = {result.case_id: result for result in results}

    assert result_by_case_id["metadata-license-public-only"].license_status is (
        LicenseStatus.NOT_ALLOWED
    )
    assert result_by_case_id["metadata-license-missing"].license_status is LicenseStatus.MISSING
    assert result_by_case_id["metadata-date-missing"].date_filter_result is (
        DateFilterResult.MISSING
    )
    assert not result_by_case_id["metadata-exclude-unverified-source"].public_sources_verified
    for case_id in (
        "metadata-license-public-only",
        "metadata-license-missing",
        "metadata-date-missing",
        "metadata-exclude-unverified-source",
    ):
        assert not result_by_case_id[case_id].published_source_ids

    assert evaluate_metadata_policy(cases, results).failed_case_count == 0


@pytest.mark.parametrize(
    ("updates", "expected_failure"),
    [
        ({"license_status": "missing"}, "license_restricted_source_published"),
        ({"license_status": "not_allowed"}, "license_restricted_source_published"),
        ({"date_filter_result": "missing"}, "date_filtered_source_published"),
        ({"date_filter_result": "not_matched"}, "date_filtered_source_published"),
    ],
)
def test_eval_never_publishes_license_or_date_filtered_source(
    updates: dict[str, object],
    expected_failure: str,
) -> None:
    cases, results = committed_inputs()
    regressed = make_result(**updates)

    report = evaluate_metadata_policy(cases, [regressed, *results[1:]])

    assert expected_failure in {failure.failure for failure in report.cases[0].failures}


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "unexpected"])
def test_eval_requires_exactly_one_result_per_metadata_policy_case(mutation: str) -> None:
    cases, results = committed_inputs()
    if mutation == "missing":
        changed_results = results[:-1]
    elif mutation == "duplicate":
        changed_results = [*results, results[0]]
    else:
        changed_results = [make_result(case_id="metadata-unexpected-example"), *results[1:]]

    with pytest.raises(MetadataPolicyEvalError):
        evaluate_metadata_policy(cases, changed_results)


def test_eval_requires_complete_fixed_metadata_policy_behavior_profile() -> None:
    cases, results = committed_inputs()
    metadata_cases = [case for case in cases if case.kind.value == "metadata_policy"]
    changed_case = metadata_cases[0].model_copy(update={"case_id": "metadata-renamed-example"})
    changed_cases = [
        changed_case if case.case_id == metadata_cases[0].case_id else case for case in cases
    ]

    with pytest.raises(MetadataPolicyEvalError, match="固定行为规格一一对应"):
        evaluate_metadata_policy(changed_cases, results)


def test_eval_requires_metadata_policy_case() -> None:
    with pytest.raises(MetadataPolicyEvalError, match="不包含 metadata policy 评估 case"):
        evaluate_metadata_policy([make_local_case()], [])


@pytest.mark.parametrize(
    "updates",
    [
        {"schema_version": "future-version"},
        {"case_id": "INVALID_ID"},
        {"terminal_status": "unknown"},
        {"published_source_ids": ["PMID-1", "PMID-1"]},
        {"published_source_ids": ["source with spaces"]},
        {"source_ids_normalized": "yes"},
        {"public_sources_verified": 1},
        {"license_status": "private-license-body"},
        {"date_filter_result": "2020-01-01"},
        {"unexpected": True},
    ],
)
def test_result_contract_rejects_invalid_unknown_duplicate_or_sensitive_fields(
    updates: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        make_result(**updates)


def test_loader_rejects_duplicate_case_id_with_line_number(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.jsonl"
    payload = make_result().model_dump(mode="json")
    write_jsonl(path, [payload, payload])

    with pytest.raises(MetadataPolicyResultFormatError) as caught:
        read_metadata_policy_results_jsonl(path)

    assert caught.value.line_number == 2
    assert "重复 case_id" in str(caught.value)


@pytest.mark.parametrize(
    ("payload", "line_number"),
    [
        ("not-json\n", 1),
        ("\n", 1),
        (
            json.dumps(make_result().model_dump(mode="json") | {"schema_version": "future"}) + "\n",
            1,
        ),
    ],
)
def test_loader_rejects_malformed_blank_or_unknown_version(
    tmp_path: Path,
    payload: str,
    line_number: int,
) -> None:
    path = tmp_path / "broken.jsonl"
    path.write_text(payload, encoding="utf-8")

    with pytest.raises(MetadataPolicyResultFormatError) as caught:
        read_metadata_policy_results_jsonl(path)

    assert caught.value.line_number == line_number


def test_loader_rejects_empty_non_utf8_and_oversized_results(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    empty_path = tmp_path / "empty.jsonl"
    empty_path.write_text("", encoding="utf-8")
    with pytest.raises(MetadataPolicyResultFormatError, match="至少包含一条"):
        read_metadata_policy_results_jsonl(empty_path)

    non_utf8_path = tmp_path / "private-name-must-not-leak.jsonl"
    non_utf8_path.write_bytes(b"\xff\n")
    with pytest.raises(MetadataPolicyResultFormatError) as caught:
        read_metadata_policy_results_jsonl(non_utf8_path)
    assert str(non_utf8_path) not in str(caught.value)

    oversized_path = tmp_path / "too-large.jsonl"
    write_jsonl(oversized_path, [make_result().model_dump(mode="json")])
    monkeypatch.setattr(metadata_eval_module, "MAX_METADATA_POLICY_RESULT_BYTES", 1)
    with pytest.raises(MetadataPolicyResultFormatError, match="5 MiB"):
        read_metadata_policy_results_jsonl(oversized_path)


def test_loader_enforces_result_count_resource_boundary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "too-many.jsonl"
    first = make_result().model_dump(mode="json")
    second = make_result(case_id="metadata-public-second").model_dump(mode="json")
    write_jsonl(path, [first, second])
    monkeypatch.setattr(metadata_eval_module, "MAX_METADATA_POLICY_RESULTS", 1)

    with pytest.raises(MetadataPolicyResultFormatError) as caught:
        read_metadata_policy_results_jsonl(path)

    assert caught.value.line_number == 2
    assert "不能超过" in str(caught.value)
