"""Application-wide settings, loaded and validated from environment variables.

Every module that needs configuration should call ``get_settings()`` rather
than reading ``os.environ`` directly. This keeps configuration validation in
one place and fails fast at startup if required variables are missing or
malformed, instead of failing deep inside unrelated code at runtime.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["development", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    """Base application settings.

    Database, API, and AI-provider settings are added in the sprints that
    introduce those components (Sprint 2, 7, 8) rather than stubbed out here
    ahead of need.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "RetailIQ"
    environment: Environment = "development"
    log_level: LogLevel = "INFO"

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    """Return a cached, process-wide Settings instance.

    Cached via ``lru_cache`` so the .env file is parsed once per process
    rather than on every call site.
    """
    return Settings()
