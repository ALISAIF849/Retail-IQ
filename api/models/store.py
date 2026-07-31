"""ORM mapping for retailiq.dim_store (Sprint 2 DDL)."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import func
from sqlalchemy.orm import Mapped, mapped_column

from api.models.base import Base


class Store(Base):
    __tablename__ = "dim_store"

    store_key: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[str] = mapped_column(unique=True)
    store_name: Mapped[str]
    store_type: Mapped[str]
    address_line1: Mapped[str | None]
    city: Mapped[str]
    state: Mapped[str]
    postal_code: Mapped[str | None]
    country: Mapped[str] = mapped_column(default="India")
    region: Mapped[str]
    open_date: Mapped[date]
    close_date: Mapped[date | None]
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
