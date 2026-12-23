"""Unit tests for configs.settings.

Covers: default values load correctly, environment variables override
defaults, and invalid values are rejected at construction time (fail-fast
validation) rather than silently accepted.
"""

import pytest
from pydantic import ValidationError

from configs.settings import Settings, get_settings


@pytest.fixture(autouse=True)
def _clean_settings_env(monkeypatch):
    """Start every test here from a clean environment.

    These tests assert on *defaults* and on specific overrides, so any
    ambient variable leaks straight into the result. CI exports several for
    the whole job (LOG_LEVEL, SECRET_KEY, POSTGRES_* — see
    .github/workflows/ci.yml), which made tests pass locally and fail there.
    Each test still sets whatever it needs via ``monkeypatch.setenv``.
    """
    for var in (
        "APP_NAME",
        "ENVIRONMENT",
        "LOG_LEVEL",
        "SECRET_KEY",
        "JWT_ALGORITHM",
        "ACCESS_TOKEN_EXPIRE_MINUTES",
        "POSTGRES_HOST",
        "POSTGRES_PORT",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_DB",
        "POSTGRES_SSLMODE",
        "DATABASE_URL",
        "GROQ_API_KEY",
        "AI_MODEL",
        "AI_MAX_TOKENS",
        "CORS_ALLOWED_ORIGINS",
    ):
        monkeypatch.delenv(var, raising=False)


def test_defaults_load_without_env_file(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # no .env file present here
    settings = Settings(_env_file=None)

    assert settings.app_name == "RetailIQ"
    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert settings.is_production is False


def test_env_vars_override_defaults(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    # Production also requires real secrets — see the dedicated tests below —
    # so this test supplies safe ones just to isolate what it's actually
    # checking (env vars overriding non-secret defaults).
    monkeypatch.setenv("SECRET_KEY", "a-real-production-secret")
    monkeypatch.setenv("POSTGRES_PASSWORD", "a-real-production-password")

    settings = Settings(_env_file=None)

    assert settings.environment == "production"
    assert settings.log_level == "WARNING"
    assert settings.is_production is True


def test_invalid_environment_value_is_rejected(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "not-a-real-environment")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_get_settings_is_cached():
    assert get_settings() is get_settings()


def test_database_url_builds_connection_string():
    settings = Settings(
        _env_file=None,
        postgres_host="db.example.com",
        postgres_port=5432,
        postgres_user="myuser",
        postgres_password="mypassword",
        postgres_db="mydb",
    )
    assert (
        settings.database_url == "postgresql+psycopg2://myuser:mypassword@db.example.com:5432/mydb"
    )


def test_database_url_appends_sslmode_when_set():
    settings = Settings(
        _env_file=None,
        postgres_host="ep-example.aws.neon.tech",
        postgres_port=5432,
        postgres_user="myuser",
        postgres_password="mypassword",
        postgres_db="mydb",
        postgres_sslmode="require",
    )
    assert settings.database_url == (
        "postgresql+psycopg2://myuser:mypassword@ep-example.aws.neon.tech:5432/mydb"
        "?sslmode=require"
    )


def test_database_url_env_override_takes_priority(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg2://neon-user:neon-pass@ep-x.neon.tech/db"
    )
    settings = Settings(_env_file=None, postgres_host="ignored-host")

    assert settings.database_url == "postgresql+psycopg2://neon-user:neon-pass@ep-x.neon.tech/db"


def test_production_with_database_url_override_skips_postgres_password_check(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "a-real-production-secret")
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg2://neon-user:neon-pass@ep-x.neon.tech/db"
    )
    # POSTGRES_PASSWORD deliberately left at its insecure development default
    # — irrelevant here since DATABASE_URL is what's actually used to connect.
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)

    settings = Settings(_env_file=None)

    assert settings.is_production is True
    assert settings.database_url == "postgresql+psycopg2://neon-user:neon-pass@ep-x.neon.tech/db"


def test_postgres_password_is_not_exposed_in_repr():
    settings = Settings(_env_file=None, postgres_password="super-secret")
    assert "super-secret" not in repr(settings.postgres_password)
    assert "super-secret" not in str(settings)


def test_ai_settings_default_to_no_key_and_a_groq_model(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    settings = Settings(_env_file=None)

    assert settings.groq_api_key is None
    assert settings.ai_model == "openai/gpt-oss-120b"
    assert settings.ai_max_tokens > 0


def test_production_rejects_default_secret_key(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("POSTGRES_PASSWORD", "a-real-production-password")
    # SECRET_KEY deliberately left at its insecure development default.

    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(_env_file=None)


def test_production_rejects_default_postgres_password(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "a-real-production-secret")
    monkeypatch.delenv("DATABASE_URL", raising=False)  # guard applies to the postgres_* path only
    # POSTGRES_PASSWORD deliberately left at its insecure development default.

    with pytest.raises(ValidationError, match="POSTGRES_PASSWORD"):
        Settings(_env_file=None)


def test_production_accepts_real_secrets(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "a-real-production-secret")
    monkeypatch.setenv("POSTGRES_PASSWORD", "a-real-production-password")

    settings = Settings(_env_file=None)

    assert settings.is_production is True


def test_development_allows_default_secrets(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)

    settings = Settings(_env_file=None)  # environment defaults to "development"

    assert settings.is_production is False
