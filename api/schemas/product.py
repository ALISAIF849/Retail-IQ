"""Pydantic schemas for the Product API contract.

Field constraints here (unit_price >= 0, etc.) deliberately mirror
dim_product's CHECK constraints (database/sql/002_create_dim_tables.sql) —
the same defense-in-depth principle Sprint 3's ETL validators used: catch a
bad request here with a clean 422 and a specific field error, instead of
letting it reach PostgreSQL and come back as an opaque IntegrityError.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProductBase(BaseModel):
    product_id: str = Field(min_length=1, max_length=20)
    sku: str = Field(min_length=1, max_length=30)
    product_name: str = Field(min_length=1, max_length=150)
    category: str = Field(min_length=1, max_length=50)
    subcategory: str | None = Field(default=None, max_length=50)
    brand: str | None = Field(default=None, max_length=50)
    unit_price: float = Field(ge=0)
    unit_cost: float = Field(ge=0)
    size: str | None = Field(default=None, max_length=20)
    color: str | None = Field(default=None, max_length=20)
    is_active: bool = True


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    """Every field optional — a PUT request only needs to include the
    fields it wants to change. The router applies this with
    ``model_dump(exclude_unset=True)``, so a field the client never
    mentioned is left untouched, distinct from a field explicitly sent as
    null. Getting this distinction wrong is a common REST API bug: without
    exclude_unset, any omitted field would be misread as "set this to
    None" and silently wipe it.
    """

    product_name: str | None = Field(default=None, min_length=1, max_length=150)
    category: str | None = Field(default=None, min_length=1, max_length=50)
    subcategory: str | None = None
    brand: str | None = None
    unit_price: float | None = Field(default=None, ge=0)
    unit_cost: float | None = Field(default=None, ge=0)
    size: str | None = None
    color: str | None = None
    is_active: bool | None = None


class ProductRead(ProductBase):
    model_config = ConfigDict(from_attributes=True)

    product_key: int
    created_at: datetime
    updated_at: datetime
