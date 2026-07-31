"""ORM mapping for retailiq.dim_product (Sprint 2 DDL) — maps to the
existing table, does not create or alter its schema. All CHECK constraints
Sprint 2 put on this table still apply at the database level regardless of
what the ORM/Pydantic layers validate — this is intentional defense in
depth, the same principle Sprint 3's ETL validators documented.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Numeric, func
from sqlalchemy.orm import Mapped, mapped_column

from api.models.base import Base


class Product(Base):
    __tablename__ = "dim_product"

    product_key: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[str] = mapped_column(unique=True)
    sku: Mapped[str] = mapped_column(unique=True)
    product_name: Mapped[str]
    category: Mapped[str]
    subcategory: Mapped[str | None]
    brand: Mapped[str | None]
    unit_price: Mapped[float] = mapped_column(Numeric(10, 2))
    unit_cost: Mapped[float] = mapped_column(Numeric(10, 2))
    size: Mapped[str | None]
    color: Mapped[str | None]
    is_active: Mapped[bool] = mapped_column(default=True)
    # server_default (not just a DB column default) is essential here: it
    # tells SQLAlchemy the database will supply this value, so the ORM
    # OMITS the column from the INSERT entirely. Without it, SQLAlchemy
    # includes the column with an explicit NULL for any unset attribute —
    # which violates the NOT NULL constraint even though the column has a
    # `DEFAULT now()` at the SQL DDL level (database/sql/002_create_dim_tables.sql).
    # Found by actually running an insert, not by reading the model.
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())
