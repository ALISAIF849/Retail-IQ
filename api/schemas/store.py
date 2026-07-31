"""Pydantic schemas for the Store API contract."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from etl.validators import STORE_TYPE_VALUES


class StoreBase(BaseModel):
    store_id: str = Field(min_length=1, max_length=20)
    store_name: str = Field(min_length=1, max_length=100)
    store_type: str
    address_line1: str | None = Field(default=None, max_length=150)
    city: str = Field(min_length=1, max_length=50)
    state: str = Field(min_length=1, max_length=50)
    postal_code: str | None = Field(default=None, max_length=20)
    country: str = "India"
    region: str = Field(min_length=1, max_length=50)
    open_date: date
    is_active: bool = True

    @field_validator("store_type")
    @classmethod
    def validate_store_type(cls, value: str) -> str:
        value = value.upper()
        if value not in STORE_TYPE_VALUES:
            raise ValueError(
                f"store_type must be one of {sorted(STORE_TYPE_VALUES)}, got {value!r}"
            )
        return value


class StoreCreate(StoreBase):
    pass


class StoreUpdate(BaseModel):
    store_name: str | None = Field(default=None, min_length=1, max_length=100)
    address_line1: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    region: str | None = None
    is_active: bool | None = None


class StoreRead(StoreBase):
    model_config = ConfigDict(from_attributes=True)

    store_key: int
    close_date: date | None
    created_at: datetime
