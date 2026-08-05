from med_evidence_agent.settings import Settings


def test_default_settings() -> None:
    settings = Settings(_env_file=None)

    assert settings.deepseek_base_url.startswith("https://")
    assert settings.deepseek_tool_base_url.endswith("/beta")
    assert settings.deepseek_model
    assert settings.deepseek_thinking_enabled is True
    assert settings.deepseek_reasoning_effort == "high"
    assert settings.deepseek_daily_token_budget == 50_000
    assert settings.pubmed_base_url == "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
    assert settings.pubmed_timeout_seconds == 10
    assert settings.pubmed_tool_name == "med_evidence_agent"
    assert settings.pubmed_email is None
    assert settings.clinical_trials_base_url == "https://clinicaltrials.gov/api/v2"
    assert settings.clinical_trials_timeout_seconds == 10
