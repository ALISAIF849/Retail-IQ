"""Unit tests for api.schemas — Pydantic validation rules, no DB needed."""

import pytest
from pydantic import ValidationError

from api.schemas.customer import CustomerCreate
from api.schemas.product import ProductCreate, ProductUpdate
from api.schemas.store import StoreCreate


def _product_kwargs(**overrides) -> dict:
    kwargs = {
        "product_id": "PRD-999",
        "sku": "SKU-999",
        "product_name": "Test Widget",
        "category": "Misc",
        "unit_price": 100.0,
        "unit_cost": 40.0,
    }
    kwargs.update(overrides)
    return kwargs


def test_product_create_accepts_valid_data():
    product = ProductCreate(**_product_kwargs())
    assert product.sku == "SKU-999"


def test_product_create_rejects_negative_price():
    with pytest.raises(ValidationError):
        ProductCreate(**_product_kwargs(unit_price=-10.0))


def test_product_create_rejects_empty_product_name():
    with pytest.raises(ValidationError):
        ProductCreate(**_product_kwargs(product_name=""))


def test_product_update_all_fields_optional():
    update = ProductUpdate()
    assert update.model_dump(exclude_unset=True) == {}


def test_product_update_exclude_unset_only_includes_provided_fields():
    update = ProductUpdate(unit_price=199.0)
    dumped = update.model_dump(exclude_unset=True)
    assert dumped == {"unit_price": 199.0}
    assert "product_name" not in dumped


def _customer_kwargs(**overrides) -> dict:
    kwargs = {
        "customer_id": "CUS-999",
        "first_name": "Test",
        "last_name": "User",
        "registration_date": "2024-01-01",
    }
    kwargs.update(overrides)
    return kwargs


def test_customer_create_normalizes_loyalty_tier_case():
    customer = CustomerCreate(**_customer_kwargs(loyalty_tier="gold"))
    assert customer.loyalty_tier == "GOLD"


def test_customer_create_rejects_invalid_loyalty_tier():
    with pytest.raises(ValidationError):
        CustomerCreate(**_customer_kwargs(loyalty_tier="PLATINUM_PLUS"))


def test_customer_create_rejects_invalid_gender():
    with pytest.raises(ValidationError):
        CustomerCreate(**_customer_kwargs(gender="XYZ"))


def test_customer_create_rejects_malformed_email():
    with pytest.raises(ValidationError):
        CustomerCreate(**_customer_kwargs(email="not-an-email"))


def _store_kwargs(**overrides) -> dict:
    kwargs = {
        "store_id": "STR-999",
        "store_name": "Test Store",
        "store_type": "standard",
        "city": "Testville",
        "state": "Teststate",
        "region": "West",
        "open_date": "2024-01-01",
    }
    kwargs.update(overrides)
    return kwargs


def test_store_create_normalizes_store_type_case():
    store = StoreCreate(**_store_kwargs())
    assert store.store_type == "STANDARD"


def test_store_create_rejects_invalid_store_type():
    with pytest.raises(ValidationError):
        StoreCreate(**_store_kwargs(store_type="MEGA_STORE"))
