from med_evidence_agent.settings import Settings


def test_default_settings() -> None:
    settings = Settings.from_env()

    assert settings.deepseek_base_url.startswith("https://")
    assert settings.deepseek_model
