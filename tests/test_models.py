import pytest
from pydantic import ValidationError

from med_evidence_agent.models import (
    CompletionTokenDetails,
    EvidenceQuery,
    EvidenceRecord,
    EvidenceSource,
    EvidenceSourceReference,
    QuestionType,
    TokenUsage,
    evidence_query_schema,
)


def test_token_usage_exposes_optional_reasoning_tokens() -> None:
    usage = TokenUsage(
        prompt_tokens=20,
        completion_tokens=12,
        total_tokens=32,
        completion_tokens_details=CompletionTokenDetails(reasoning_tokens=9),
    )

    assert usage.reasoning_tokens == 9
    assert TokenUsage(total_tokens=5).reasoning_tokens == 0


def test_evidence_query_normalizes_and_deduplicates_keywords() -> None:
    query = EvidenceQuery.model_validate(
        {
            "research_topic": "  2 型糖尿病运动干预公开证据  ",
            "question_type": "paper_search",
            "search_keywords": [" exercise ", "diabetes", "exercise", ""],
        }
    )

    assert query.research_topic == "2 型糖尿病运动干预公开证据"
    assert query.question_type is QuestionType.PAPER_SEARCH
    assert query.search_keywords == ["exercise", "diabetes"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("research_topic", " "),
        ("question_type", "diagnosis"),
        ("search_keywords", []),
    ],
)
def test_evidence_query_rejects_invalid_fields(field: str, value: object) -> None:
    payload = {
        "research_topic": "公开医学证据主题",
        "question_type": "guideline_search",
        "search_keywords": ["guideline"],
    }
    payload[field] = value

    with pytest.raises(ValidationError):
        EvidenceQuery.model_validate(payload)


def test_evidence_query_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError):
        EvidenceQuery.model_validate(
            {
                "research_topic": "公开医学证据主题",
                "question_type": "trial_search",
                "search_keywords": ["trial"],
                "diagnosis": "不应出现",
            }
        )


def test_evidence_query_rejects_missing_required_field() -> None:
    with pytest.raises(ValidationError):
        EvidenceQuery.model_validate(
            {
                "research_topic": "公开医学证据主题",
                "question_type": "trial_search",
            }
        )


def test_evidence_query_schema_contains_required_fields() -> None:
    schema = evidence_query_schema()

    assert set(schema["required"]) == {
        "research_topic",
        "question_type",
        "search_keywords",
    }
    assert schema["additionalProperties"] is False


def test_evidence_record_preserves_traceable_public_source_fields() -> None:
    record = EvidenceRecord.model_validate(
        {
            "source_id": "PMID-12345678",
            "source_url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
            "source": "pubmed",
            "title": "  Public evidence title  ",
            "abstract": "  Public abstract.  ",
            "published_date": "2026-Jul-30",
        }
    )

    assert record.source_id == "PMID-12345678"
    assert str(record.source_url) == "https://pubmed.ncbi.nlm.nih.gov/12345678/"
    assert record.source is EvidenceSource.PUBMED
    assert record.title == "Public evidence title"
    assert record.abstract == "Public abstract."


def test_source_reference_preserves_clickable_public_metadata() -> None:
    reference = EvidenceSourceReference.model_validate(
        {
            "source_id": "PMID-12345678",
            "source_url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
            "source": "pubmed",
            "title": "  Public evidence title  ",
            "published_date": "2026-Jul-30",
        }
    )

    assert reference.source_id == "PMID-12345678"
    assert str(reference.source_url) == "https://pubmed.ncbi.nlm.nih.gov/12345678/"
    assert reference.source is EvidenceSource.PUBMED
    assert reference.title == "Public evidence title"


@pytest.mark.parametrize(
    "payload",
    [
        {
            "source_id": "NCT01234567",
            "source_url": "https://clinicaltrials.gov/study/NCT01234567",
            "source": "pubmed",
            "title": "Mismatched public source",
        },
        {
            "source_id": "PMID-12345678",
            "source_url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
            "source": "clinical_trials",
            "title": "Mismatched public source",
        },
    ],
)
def test_source_reference_rejects_mismatched_source_type(payload: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        EvidenceSourceReference.model_validate(payload)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("source_id", "PRIVATE-123"),
        ("source_url", "file:///private/record"),
        ("title", " "),
        ("published_date", "26"),
    ],
)
def test_evidence_record_rejects_untraceable_or_invalid_fields(
    field: str,
    value: object,
) -> None:
    payload = {
        "source_id": "PMID-12345678",
        "source_url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
        "source": "pubmed",
        "title": "Public evidence title",
        "abstract": None,
        "published_date": None,
    }
    payload[field] = value

    with pytest.raises(ValidationError):
        EvidenceRecord.model_validate(payload)
