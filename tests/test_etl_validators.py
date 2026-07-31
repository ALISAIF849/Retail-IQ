"""Unit tests for etl.validators — Pydantic schema/type/domain validation."""

import pandas as pd

from etl.validators import RawCustomer, RawProduct, RawSale, validate_records


def _customer_row(**overrides) -> dict:
    row = {
        "customer_id": "CUS-001",
        "first_name": "Alice",
        "last_name": "Smith",
        "email": "alice@example.com",
        "phone": "+91-9000000000",
        "gender": "female",
        "birth_date": "1990-01-01",
        "loyalty_tier": "gold",
        "address_line1": "1 Main St",
        "city": "Mumbai",
        "state": "Maharashtra",
        "postal_code": "400001",
        "country": "India",
        "registration_date": "2022-01-01",
        "updated_at": "2025-01-01T00:00:00Z",
    }
    row.update(overrides)
    return row


def test_valid_customer_passes_and_normalizes_enum_case():
    record = RawCustomer(**_customer_row())
    assert record.gender == "FEMALE"
    assert record.loyalty_tier == "GOLD"


def test_customer_with_invalid_gender_is_rejected():
    df = pd.DataFrame([_customer_row(gender="XYZ")])
    valid, quarantined = validate_records(df, RawCustomer)
    assert valid == []
    assert len(quarantined) == 1
    assert quarantined[0]["row"]["customer_id"] == "CUS-001"


def test_customer_with_missing_first_name_is_rejected():
    df = pd.DataFrame([_customer_row(first_name="")])
    valid, quarantined = validate_records(df, RawCustomer)
    assert valid == []
    assert len(quarantined) == 1


def test_customer_optional_fields_can_be_none():
    df = pd.DataFrame([_customer_row(email=None, phone=None, birth_date=None)])
    valid, quarantined = validate_records(df, RawCustomer)
    assert len(valid) == 1
    assert quarantined == []


def test_validate_records_never_raises_on_mixed_batch():
    df = pd.DataFrame([_customer_row(), _customer_row(customer_id="CUS-002", gender="INVALID")])
    valid, quarantined = validate_records(df, RawCustomer)
    assert len(valid) == 1
    assert len(quarantined) == 1


def test_product_negative_price_is_rejected():
    df = pd.DataFrame(
        [
            {
                "product_id": "PRD-001",
                "sku": "SKU-1",
                "product_name": "Widget",
                "category": "Misc",
                "subcategory": None,
                "brand": None,
                "unit_price": -10.0,
                "unit_cost": 5.0,
                "size": None,
                "color": None,
                "is_active": True,
                "updated_at": "2025-01-01T00:00:00Z",
            }
        ]
    )
    valid, quarantined = validate_records(df, RawProduct)
    assert valid == []
    assert len(quarantined) == 1


def test_sale_zero_quantity_is_rejected():
    df = pd.DataFrame(
        [
            {
                "sale_id": "SO-0001",
                "sale_line_number": 1,
                "sale_date": "2025-01-01",
                "customer_id": "CUS-001",
                "product_id": "PRD-001",
                "store_id": "STR-001",
                "employee_id": "EMP-001",
                "quantity_sold": 0,
                "unit_price": 100.0,
                "discount_amount": 0.0,
                "tax_amount": 18.0,
                "payment_method": "cash",
                "updated_at": "2025-01-01T00:00:00Z",
            }
        ]
    )
    valid, quarantined = validate_records(df, RawSale)
    assert valid == []
    assert len(quarantined) == 1


def test_sale_payment_method_normalized_to_uppercase():
    record = RawSale(
        sale_id="SO-0001",
        sale_line_number=1,
        sale_date="2025-01-01",
        customer_id="CUS-001",
        product_id="PRD-001",
        store_id="STR-001",
        employee_id="EMP-001",
        quantity_sold=1,
        unit_price=100.0,
        payment_method="upi",
        updated_at="2025-01-01T00:00:00Z",
    )
    assert record.payment_method == "UPI"
