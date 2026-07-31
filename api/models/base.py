"""Declarative base for every ORM model in api/models/.

All tables live in the `retailiq` schema (Sprint 2) — set once here via
metadata's schema default rather than repeated on every model.
"""

from __future__ import annotations

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    metadata = MetaData(schema="retailiq")
