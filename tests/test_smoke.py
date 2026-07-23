from med_evidence_agent.settings import Settings


def test_default_settings() -> None:
    settings = Settings(_env_file=None)

    assert settings.deepseek_base_url.startswith("https://")
    assert settings.deepseek_tool_base_url.endswith("/beta")
    assert settings.deepseek_model
    assert settings.deepseek_daily_token_budget == 50_000
