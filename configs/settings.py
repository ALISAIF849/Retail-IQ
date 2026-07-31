"""Application-wide settings, loaded and validated from environment variables.

Every module that needs configuration should call ``get_settings()`` rather
than reading ``os.environ`` directly. This keeps configuration validation in
one place and fails fast at startup if required variables are missing or
malformed, instead of failing deep inside unrelated code at runtime.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["development", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

REPO_ROOT = Path(__file__).resolve().parent.parent

# The literal dev-only defaults below — compared against at startup so a
# production deploy that forgot to override them fails immediately instead
# of running with a secret anyone can read straight out of this file.
_DEV_SECRET_KEY = "dev-only-insecure-secret-change-me"
_DEV_POSTGRES_PASSWORD = "retailiq_dev_password"


class Settings(BaseSettings):
    """Base application settings.

    API and AI-provider settings are added in the sprints that introduce
    those components (Sprint 7, 8) rather than stubbed out here ahead of need.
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

    # --- Database (Sprint 2/3) ---
    # Individual fields, not a single DATABASE_URL, because docker-compose.yml
    # already reads POSTGRES_USER/PASSWORD/DB directly — one set of env vars
    # configures both the container and the app that connects to it.
    postgres_host: str = "localhost"
    postgres_port: int = 5433
    postgres_user: str = "retailiq"
    postgres_password: SecretStr = SecretStr("retailiq_dev_password")
    postgres_db: str = "retailiq"
    # e.g. "require" for managed providers (Neon, Supabase, ...) that mandate
    # TLS. Empty means omit the query param entirely — local Postgres via
    # Docker Compose doesn't need or support it.
    postgres_sslmode: str = ""

    # Full connection string override (env: DATABASE_URL) for managed
    # Postgres providers that hand you one URL instead of separate
    # host/port/user/password fields (Neon, Supabase, Railway, ...) — see
    # docs/VERCEL_DEPLOYMENT.md. Takes priority over postgres_* above when
    # set; left unset, database_url is built from the individual fields as
    # before. A dedicated field (not named ``database_url``) because that
    # name is already the computed property below — Pydantic can't have a
    # settings field and a property share a name.
    database_url_env: str | None = Field(default=None, validation_alias="DATABASE_URL")

    # --- ETL (Sprint 3) ---
    etl_raw_data_dir: Path = REPO_ROOT / "etl" / "data" / "raw"

    # --- ML (Sprint 6) ---
    ml_artifact_dir: Path = REPO_ROOT / "ml" / "artifacts"

    # --- API / JWT auth (Sprint 7) ---
    # The default below is fine for local dev (matches .env.example) but MUST
    # be overridden via a real secret in any shared/deployed environment —
    # anyone with this value can forge valid access tokens.
    secret_key: SecretStr = SecretStr("dev-only-insecure-secret-change-me")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    # Comma-separated origins allowed to call this API cross-origin (the
    # frontend/ dashboard, deployed separately — see frontend/README.md).
    # "*" is fine here specifically because every endpoint that reads
    # cross-origin either requires no auth (reports, product/customer/store
    # GETs) or sends its JWT via the Authorization header rather than a
    # cookie — CORS's credentialed-request restrictions (which "*" cannot
    # satisfy) don't apply to header-based auth the way they do to cookies.
    cors_allowed_origins: str = "*"

    # --- AI assistant (Sprint 8; provider switched from Anthropic to Groq
    # after the sprint shipped — see ai/README.md's design-decision note) ---
    # No default: unlike the dev-only JWT secret above, there is no safe
    # placeholder for a real API key, so ai/llm_client.py fails fast with a
    # clear error at first use rather than silently trying "" against the API.
    groq_api_key: SecretStr | None = None
    # Configurable so a different Groq-hosted model can be swapped in
    # without touching code — that trade-off is the operator's call, not
    # something to hardcode here.
    ai_model: str = "llama-3.3-70b-versatile"
    ai_max_tokens: int = 4096

    @model_validator(mode="after")
    def _forbid_dev_secrets_in_production(self) -> "Settings":
        """Sprint 9 production-safety guard: refuse to even construct a
        Settings object with ENVIRONMENT=production while either secret is
        still its insecure development default. Every prior secret-bearing
        field in this file has a safe-for-local-dev default so the app runs
        out of the box — but "safe for local dev" and "safe once deployed"
        are different bars, and nothing else in the codebase would have
        caught someone deploying with the dev default still in place.
        """
        if self.environment == "production":
            if self.secret_key.get_secret_value() == _DEV_SECRET_KEY:
                raise ValueError(
                    "SECRET_KEY is still the insecure development default — set a real "
                    "secret via the environment before running with ENVIRONMENT=production."
                )
            # Skipped when a DATABASE_URL override is set: that override
            # carries its own (already-real) credentials, so postgres_password
            # is simply unused — flagging it would be a false positive that
            # would incorrectly block a legitimate managed-Postgres deploy
            # (e.g. Neon on Vercel) whose real secret lives in DATABASE_URL,
            # not POSTGRES_PASSWORD.
            if (
                self.database_url_env is None
                and self.postgres_password.get_secret_value() == _DEV_POSTGRES_PASSWORD
            ):
                raise ValueError(
                    "POSTGRES_PASSWORD is still the insecure development default — set a "
                    "real password via the environment before running with "
                    "ENVIRONMENT=production."
                )
        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def database_url(self) -> str:
        """SQLAlchemy connection URL.

        Returns ``DATABASE_URL`` verbatim if set (managed-provider path —
        see ``database_url_env`` above); otherwise builds one from the
        individual postgres_* fields, appending ``?sslmode=...`` only if
        ``postgres_sslmode`` is non-empty.

        Never logged or printed directly — SecretStr keeps the password out of
        repr()/str() output, so anyone tempted to `logger.info(settings)` for
        debugging doesn't accidentally leak it. (DATABASE_URL itself is a
        plain str, not a SecretStr, so avoid logging `settings.database_url`
        directly if that override is in use.)
        """
        if self.database_url_env:
            return self.database_url_env

        password = self.postgres_password.get_secret_value()
        url = (
            f"postgresql+psycopg2://{self.postgres_user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )
        if self.postgres_sslmode:
            url += f"?sslmode={self.postgres_sslmode}"
        return url


@lru_cache
def get_settings() -> Settings:
    """Return a cached, process-wide Settings instance.

    Cached via ``lru_cache`` so the .env file is parsed once per process
    rather than on every call site.
    """
    return Settings()
