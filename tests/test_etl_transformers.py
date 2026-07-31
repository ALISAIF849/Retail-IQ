"""Unit tests for etl.transformers — pure mapping/derivation logic.

Fact transforms need a KeyResolver but not a database: the resolver's
internal caches are populated directly, exactly as test_etl_key_resolver.py
does, so these stay fast, isolated unit tests.
"""

from datetime import date

from etl.key_resolver import KeyResolver
from etl.transformers import (
    transform_customer,
    transform_employee,
    transform_inventory_snapshot,
    transform_return,
    transform_sale,
    transform_store,
)


def test_transform_customer_maps_fields_one_to_one():
    record = {
        "customer_id": "CUS-001",
        "first_name": "Alice",
        "last_name": "Smith",
        "email": "alice@example.com",
        "phone": None,
        "gender": "FEMALE",
        "birth_date": date(1990, 1, 1),
        "loyalty_tier": "GOLD",
        "address_line1": "1 Main St",
        "city": "Mumbai",
        "state": "Maharashtra",
        "postal_code": "400001",
        "country": "India",
        "registration_date": date(2022, 1, 1),
        "updated_at": "2025-01-01T00:00:00Z",
    }
    result = transform_customer(record)
    assert result["customer_id"] == "CUS-001"
    assert result["loyalty_tier"] == "GOLD"
    assert "updated_at" not in result  # not a warehouse column


def test_transform_store_maps_fields():
    record = {
        "store_id": "STR-001",
        "store_name": "Test Store",
        "store_type": "STANDARD",
        "address_line1": None,
        "city": "Mumbai",
        "state": "Maharashtra",
        "postal_code": None,
        "country": "India",
        "region": "West",
        "open_date": date(2020, 1, 1),
        "is_active": True,
        "updated_at": "2025-01-01T00:00:00Z",
    }
    result = transform_store(record)
    assert result["store_id"] == "STR-001"
    assert "updated_at" not in result


def _resolver() -> KeyResolver:
    resolver = KeyResolver(engine=None)
    resolver._caches = {
        "store": {"STR-001": 1},
        "customer": {"CUS-001": 10},
        "product": {"PRD-001": 20},
        "employee": {"EMP-001": 30},
        "supplier": {"SUP-001": 40},
    }
    return resolver


def test_transform_employee_resolves_store_key_and_defers_manager_key():
    record = {
        "employee_id": "EMP-002",
        "first_name": "Bob",
        "last_name": "Jones",
        "email": None,
        "phone": None,
        "job_title": "Associate",
        "department": "Sales",
        "store_id": "STR-001",
        "manager_employee_id": "EMP-001",
        "hire_date": date(2022, 1, 1),
        "is_active": True,
        "updated_at": "2025-01-01T00:00:00Z",
    }
    result = transform_employee(record, _resolver())
    assert result["store_key"] == 1
    assert result["manager_employee_key"] is None  # resolved in a later pass


def test_transform_sale_computes_total_amount_and_date_key():
    record = {
        "sale_id": "SO-0001",
        "sale_line_number": 1,
        "sale_date": date(2025, 6, 15),
        "customer_id": "CUS-001",
        "product_id": "PRD-001",
        "store_id": "STR-001",
        "employee_id": "EMP-001",
        "quantity_sold": 2,
        "unit_price": 100.0,
        "discount_amount": 10.0,
        "tax_amount": 18.0,
        "payment_method": "CASH",
        "updated_at": "2025-06-15T00:00:00Z",
    }
    result = transform_sale(record, _resolver())
    assert result["date_key"] == 20250615
    assert result["customer_key"] == 10
    assert result["total_amount"] == 2 * 100.0 - 10.0 + 18.0


def test_transform_inventory_snapshot_computes_stock_value():
    record = {
        "snapshot_date": date(2025, 7, 1),
        "product_id": "PRD-001",
        "store_id": "STR-001",
        "supplier_id": "SUP-001",
        "quantity_on_hand": 50,
        "quantity_on_order": 10,
        "reorder_level": 15,
        "unit_cost": 200.0,
        "updated_at": "2025-07-01T00:00:00Z",
    }
    result = transform_inventory_snapshot(record, _resolver())
    assert result["stock_value"] == 50 * 200.0
    assert result["date_key"] == 20250701


def test_transform_return_derives_dimensions_from_original_sale():
    resolver = _resolver()
    resolver._sales_cache = {
        ("SO-0001", 1): {
            "sales_key": 999,
            "customer_key": 10,
            "product_key": 20,
            "store_key": 1,
            "employee_key": 30,
            "unit_price": 100.0,
        }
    }
    record = {
        "return_id": "RET-001",
        "sale_id": "SO-0001",
        "sale_line_number": 1,
        "return_date": date(2025, 6, 20),
        "quantity_returned": 1,
        "return_reason": "DEFECTIVE",
        "updated_at": "2025-06-20T00:00:00Z",
    }
    result = transform_return(record, resolver)
    assert result["original_sales_key"] == 999
    assert result["customer_key"] == 10
    assert result["refund_amount"] == 100.0
