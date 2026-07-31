"""Pydantic schemas for the Customer API contract.

gender/loyalty_tier validation reuses the SAME allowed-value sets ETL's
validators already define (etl/validators.py) — one source of truth for
"what counts as a valid loyalty_tier" across the whole codebase, rather
than a second hand-maintained copy that could quietly drift out of sync.
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from etl.validators import GENDER_VALUES, LOYALTY_TIER_VALUES


class CustomerBase(BaseModel):
    customer_id: str = Field(min_length=1, max_length=20)
    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)
    gender: str | None = None
    birth_date: date | None = None
    loyalty_tier: str = "STANDARD"
    address_line1: str | None = Field(default=None, max_length=150)
    city: str | None = Field(default=None, max_length=50)
    state: str | None = Field(default=None, max_length=50)
    postal_code: str | None = Field(default=None, max_length=20)
    country: str = "India"
    registration_date: date

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.upper()
        if value not in GENDER_VALUES:
            raise ValueError(f"gender must be one of {sorted(GENDER_VALUES)}, got {value!r}")
        return value

    @field_validator("loyalty_tier")
    @classmethod
    def validate_loyalty_tier(cls, value: str) -> str:
        value = value.upper()
        if value not in LOYALTY_TIER_VALUES:
            raise ValueError(
                f"loyalty_tier must be one of {sorted(LOYALTY_TIER_VALUES)}, got {value!r}"
            )
        return value


class CustomerCreate(CustomerBase):
    pass


class CustomerUpdate(BaseModel):
    """All optional — applied via exclude_unset (see ProductUpdate for why).
    Deliberately does NOT accept is_current/effective_date/expiry_date —
    those are SCD2 machinery this API doesn't manage (see api/models/customer.py).
    """

    first_name: str | None = Field(default=None, min_length=1, max_length=50)
    last_name: str | None = Field(default=None, min_length=1, max_length=50)
    email: EmailStr | None = None
    phone: str | None = None
    gender: str | None = None
    loyalty_tier: str | None = None
    address_line1: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    is_active: bool | None = None


class CustomerRead(CustomerBase):
    model_config = ConfigDict(from_attributes=True)

    customer_key: int
    is_active: bool
    is_current: bool
    created_at: datetime
    updated_at: datetime
