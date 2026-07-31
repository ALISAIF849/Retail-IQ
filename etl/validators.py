"""Validation: per-entity Pydantic models describing the RAW source schema.

These validate the shape of data coming out of the source CSVs (types,
required-ness, domain constraints like "gender must be one of these four
values") — a different concern from the *warehouse* schema constraints
enforced by PostgreSQL (Sprint 2's CHECK constraints), though they overlap
on purpose: catching a bad value here, with a clear per-field error message,
is far more useful than letting it reach the database and fail as an opaque
constraint violation.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Optional

import pandas as pd
from pydantic import BaseModel, EmailStr, Field, ValidationError, field_validator

logger = logging.getLogger(__name__)


GENDER_VALUES = {"MALE", "FEMALE", "OTHER", "UNDISCLOSED"}
LOYALTY_TIER_VALUES = {"STANDARD", "SILVER", "GOLD", "PLATINUM"}


class RawCustomer(BaseModel):
    customer_id: str
    first_name: str = Field(min_length=1)
    last_name: str = Field(min_length=1)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    loyalty_tier: str = "STANDARD"
    address_line1: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    country: str = "India"
    registration_date: date
    updated_at: datetime

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, value: Optional[str]) -> Optional[str]:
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


class RawProduct(BaseModel):
    product_id: str
    sku: str
    product_name: str = Field(min_length=1)
    category: str
    subcategory: Optional[str] = None
    brand: Optional[str] = None
    unit_price: float = Field(ge=0)
    unit_cost: float = Field(ge=0)
    size: Optional[str] = None
    color: Optional[str] = None
    is_active: bool = True
    updated_at: datetime


STORE_TYPE_VALUES = {"FLAGSHIP", "STANDARD", "OUTLET", "ONLINE"}


class RawStore(BaseModel):
    store_id: str
    store_name: str = Field(min_length=1)
    store_type: str
    address_line1: Optional[str] = None
    city: str
    state: str
    postal_code: Optional[str] = None
    country: str = "India"
    region: str
    open_date: date
    is_active: bool = True
    updated_at: datetime

    @field_validator("store_type")
    @classmethod
    def validate_store_type(cls, value: str) -> str:
        value = value.upper()
        if value not in STORE_TYPE_VALUES:
            raise ValueError(
                f"store_type must be one of {sorted(STORE_TYPE_VALUES)}, got {value!r}"
            )
        return value


class RawSupplier(BaseModel):
    supplier_id: str
    supplier_name: str = Field(min_length=1)
    contact_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    address_line1: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: str = "India"
    lead_time_days: Optional[int] = Field(default=None, ge=0)
    is_active: bool = True
    updated_at: datetime


class RawEmployee(BaseModel):
    employee_id: str
    first_name: str = Field(min_length=1)
    last_name: str = Field(min_length=1)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    job_title: str
    department: str
    store_id: Optional[str] = None
    manager_employee_id: Optional[str] = None
    hire_date: date
    is_active: bool = True
    updated_at: datetime


PAYMENT_METHOD_VALUES = {"CASH", "CARD", "UPI", "WALLET", "NET_BANKING"}
RETURN_REASON_VALUES = {
    "DEFECTIVE",
    "WRONG_ITEM",
    "SIZE_ISSUE",
    "CHANGED_MIND",
    "DAMAGED_IN_TRANSIT",
    "OTHER",
}


class RawSale(BaseModel):
    sale_id: str
    sale_line_number: int = Field(ge=1)
    sale_date: date
    customer_id: str
    product_id: str
    store_id: str
    employee_id: str
    quantity_sold: int = Field(gt=0)
    unit_price: float = Field(ge=0)
    discount_amount: float = Field(ge=0, default=0)
    tax_amount: float = Field(ge=0, default=0)
    payment_method: str
    updated_at: datetime

    @field_validator("payment_method")
    @classmethod
    def validate_payment_method(cls, value: str) -> str:
        value = value.upper()
        if value not in PAYMENT_METHOD_VALUES:
            raise ValueError(
                f"payment_method must be one of {sorted(PAYMENT_METHOD_VALUES)}, got {value!r}"
            )
        return value


class RawInventorySnapshot(BaseModel):
    snapshot_date: date
    product_id: str
    store_id: str
    supplier_id: str
    quantity_on_hand: int = Field(ge=0)
    quantity_on_order: int = Field(ge=0, default=0)
    reorder_level: int = Field(ge=0, default=0)
    unit_cost: float = Field(ge=0)
    updated_at: datetime


class RawReturn(BaseModel):
    return_id: str
    sale_id: str
    sale_line_number: int = Field(ge=1)
    return_date: date
    quantity_returned: int = Field(gt=0)
    return_reason: str
    updated_at: datetime

    @field_validator("return_reason")
    @classmethod
    def validate_return_reason(cls, value: str) -> str:
        value = value.upper()
        if value not in RETURN_REASON_VALUES:
            raise ValueError(
                f"return_reason must be one of {sorted(RETURN_REASON_VALUES)}, got {value!r}"
            )
        return value


def validate_records(df: pd.DataFrame, model: type[BaseModel]) -> tuple[list[dict], list[dict]]:
    """Validate every row of ``df`` against a Pydantic model.

    Returns (valid_records, quarantined) — quarantined entries carry the
    original row plus the Pydantic error list, so a human (or a future
    dead-letter-queue consumer) can see exactly why each row was rejected.
    Never raises: a single bad row must never abort the whole batch.
    """
    valid: list[dict] = []
    quarantined: list[dict] = []

    for row in df.to_dict("records"):
        try:
            record = model(**row)
        except ValidationError as exc:
            quarantined.append({"row": row, "errors": exc.errors()})
            continue
        valid.append(record.model_dump())

    if quarantined:
        logger.warning(
            "%s: %d/%d row(s) failed validation and were quarantined",
            model.__name__,
            len(quarantined),
            len(df),
        )
    return valid, quarantined
