"""ORM mapping for retailiq.dim_customer (Sprint 2 DDL, SCD Type 2).

The API only ever reads/writes the CURRENT row (is_current = TRUE) and
never creates a new SCD2 version on update — see
api/repositories/customer_repository.py and api/services/customer_service.py
for where that boundary is enforced. Full SCD2 version management remains
ETL's responsibility (etl/loader.py::load_customer_scd2), triggered by
source-system change detection, not by an admin editing a field through
this API.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import func
from sqlalchemy.orm import Mapped, mapped_column

from api.models.base import Base


class Customer(Base):
    __tablename__ = "dim_customer"

    customer_key: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str]
    first_name: Mapped[str]
    last_name: Mapped[str]
    email: Mapped[str | None]
    phone: Mapped[str | None]
    gender: Mapped[str | None]
    birth_date: Mapped[date | None]
    loyalty_tier: Mapped[str] = mapped_column(default="STANDARD")
    address_line1: Mapped[str | None]
    city: Mapped[str | None]
    state: Mapped[str | None]
    postal_code: Mapped[str | None]
    country: Mapped[str] = mapped_column(default="India")
    registration_date: Mapped[date]
    # server_default (not a plain Python default) — see api/models/product.py's
    # comment for why this matters: without it, SQLAlchemy sends an explicit
    # NULL instead of letting the database's own DEFAULT clause fire.
    effective_date: Mapped[date] = mapped_column(server_default=func.current_date())
    expiry_date: Mapped[date | None]
    is_current: Mapped[bool] = mapped_column(default=True)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())
