"""Unit tests for configs.settings.

Covers: default values load correctly, environment variables override
defaults, and invalid values are rejected at construction time (fail-fast
validation) rather than silently accepted.
"""

import pytest
from pydantic import ValidationError

from configs.settings import Settings, get_settings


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
