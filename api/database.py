"""SQLAlchemy ORM engine/session setup for the API.

Deliberately separate from etl/loader.py's engine, even though both point at
the same database — etl/loader.py is built around SQLAlchemy Core (reflected
Table objects, bulk upsert) for batch loading; this module is built around
the ORM (a Session per request, declarative models) for one-row-at-a-time
app code. Sharing an engine factory across two genuinely different usage
patterns would couple two modules that have no real reason to depend on
each other.
"""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from configs.settings import get_settings

settings = get_settings()

# In production (Vercel + a managed Postgres provider — see
# docs/VERCEL_DEPLOYMENT.md) this engine is constructed fresh on every cold
# start, and the real connection pooling happens one layer down at the
# provider's own proxy (Neon's PgBouncer-based pooler, etc.). Layering
# SQLAlchemy's own QueuePool on top of that in a short-lived serverless
# process mostly just holds idle connections against the provider's
# concurrent-connection cap for no benefit — NullPool (open on checkout,
# close on return) is the recommended pairing. Local/dev keeps the default
# QueuePool, where a long-lived `uvicorn --reload` process actually benefits
# from reusing connections.
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    poolclass=NullPool if settings.is_production else None,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: yields a Session, always closed after the request
    — even if the request handler raised. One session per request, never
    shared across requests (Session objects are not thread-safe).
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
