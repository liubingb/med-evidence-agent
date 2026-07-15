from med_evidence_agent.settings import Settings


def main() -> None:
    settings = Settings.from_env()
    print("med-evidence-agent workspace is ready")
    print(f"model={settings.deepseek_model}")
    print(f"base_url={settings.deepseek_base_url}")


if __name__ == "__main__":
    main()
