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

from configs.settings import get_settings

settings = get_settings()
engine = create_engine(settings.database_url, pool_pre_ping=True)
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
