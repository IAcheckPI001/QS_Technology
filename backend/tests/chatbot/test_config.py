
import pytest
from app.core.config import Settings


def test_settings_parse_comma_separated_origins(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@host/db")
    monkeypatch.setenv(
        "CORS_ORIGINS",
        " http://localhost:5173/ , https://example.com ",
    )
    monkeypatch.setenv("LOG_LEVEL", " debug ")

    settings = Settings(_env_file=None)

    assert settings.cors_origins == [
        "http://localhost:5173",
        "https://example.com",
    ]
    assert settings.log_level == "DEBUG"


def test_settings_default_model(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@host/db")
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.openai_model == "gpt-4o-mini"


def test_openai_reasoning_effort_and_api(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@host/db")
    for name in ("OPENAI_MODEL", "OPENAI_REASONING_EFFORT", "OPENAI_API"):
        monkeypatch.delenv(name, raising=False)
    settings = Settings(_env_file=None)
    assert (settings.openai_reasoning_effort, settings.openai_api) == ("", "chat_completions")

    monkeypatch.setenv("OPENAI_MODEL", "gpt-6-luna")
    monkeypatch.setenv("OPENAI_REASONING_EFFORT", " medium ")
    with pytest.raises(ValueError, match="requires OPENAI_API=responses"):
        Settings(_env_file=None)

    monkeypatch.setenv("OPENAI_API", "responses")
    settings = Settings(_env_file=None)
    assert (settings.openai_model, settings.openai_reasoning_effort, settings.openai_api) == (
        "gpt-6-luna", "medium", "responses")

    monkeypatch.setenv("OPENAI_REASONING_EFFORT", "max")
    with pytest.raises(ValueError, match="OPENAI_REASONING_EFFORT must be one of"):
        Settings(_env_file=None)


def test_crm_report_requires_base_url_and_valid_timezone(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@host/db")
    monkeypatch.setenv("CRM_REPORT_ENABLED", "true")
    monkeypatch.delenv("CRM_API_BASE_URL", raising=False)

    with pytest.raises(ValueError, match="CRM_REPORT_ENABLED requires CRM_API_BASE_URL"):
        Settings(_env_file=None)

    monkeypatch.setenv("CRM_API_BASE_URL", " https://crm.test ")
    monkeypatch.setenv("CRM_REPORT_TIMEZONE", "Mars/Base")
    with pytest.raises(ValueError, match="IANA timezone"):
        Settings(_env_file=None)

    monkeypatch.setenv("CRM_REPORT_TIMEZONE", "Asia/Ho_Chi_Minh")
    settings = Settings(_env_file=None)
    assert settings.crm_api_base_url == "https://crm.test"
