"""Transform: map a validated source record into a warehouse-schema-ready dict.

Dimension transforms are mostly pass-through (the source schema already
matches the target column names — see etl/README.md for why). Fact
transforms are where the real work happens: resolving natural keys to
surrogate keys via KeyResolver, computing the date_key, and deriving
measures (total_amount, stock_value, refund_amount) that the source system
doesn't provide directly.
"""

from __future__ import annotations

from etl.key_resolver import KeyResolver


def transform_customer(record: dict) -> dict:
    return {
        "customer_id": record["customer_id"],
        "first_name": record["first_name"],
        "last_name": record["last_name"],
        "email": record.get("email"),
        "phone": record.get("phone"),
        "gender": record.get("gender"),
        "birth_date": record.get("birth_date"),
        "loyalty_tier": record["loyalty_tier"],
        "address_line1": record.get("address_line1"),
        "city": record.get("city"),
        "state": record.get("state"),
        "postal_code": record.get("postal_code"),
        "country": record["country"],
        "registration_date": record["registration_date"],
    }


def transform_product(record: dict) -> dict:
    return {
        "product_id": record["product_id"],
        "sku": record["sku"],
        "product_name": record["product_name"],
        "category": record["category"],
        "subcategory": record.get("subcategory"),
        "brand": record.get("brand"),
        "unit_price": record["unit_price"],
        "unit_cost": record["unit_cost"],
        "size": record.get("size"),
        "color": record.get("color"),
        "is_active": record["is_active"],
    }


def transform_store(record: dict) -> dict:
    return {
        "store_id": record["store_id"],
        "store_name": record["store_name"],
        "store_type": record["store_type"],
        "address_line1": record.get("address_line1"),
        "city": record["city"],
        "state": record["state"],
        "postal_code": record.get("postal_code"),
        "country": record["country"],
        "region": record["region"],
        "open_date": record["open_date"],
        "is_active": record["is_active"],
    }


def transform_supplier(record: dict) -> dict:
    return {
        "supplier_id": record["supplier_id"],
        "supplier_name": record["supplier_name"],
        "contact_name": record.get("contact_name"),
        "email": record.get("email"),
        "phone": record.get("phone"),
        "address_line1": record.get("address_line1"),
        "city": record.get("city"),
        "state": record.get("state"),
        "country": record["country"],
        "lead_time_days": record.get("lead_time_days"),
        "is_active": record["is_active"],
    }


def transform_employee(record: dict, key_resolver: KeyResolver) -> dict:
    store_key = (
        key_resolver.resolve("store", record["store_id"]) if record.get("store_id") else None
    )
    return {
        "employee_id": record["employee_id"],
        "first_name": record["first_name"],
        "last_name": record["last_name"],
        "email": record.get("email"),
        "phone": record.get("phone"),
        "job_title": record["job_title"],
        "department": record["department"],
        "store_key": store_key,
        # Self-referencing FK: the manager may be defined later in the same
        # file (or not loaded yet at all). Resolved in a second pass after
        # every employee row exists — see loader.resolve_employee_managers.
        "manager_employee_key": None,
        "hire_date": record["hire_date"],
        "is_active": record["is_active"],
    }


def transform_sale(record: dict, key_resolver: KeyResolver) -> dict:
    quantity = record["quantity_sold"]
    unit_price = record["unit_price"]
    discount = record["discount_amount"]
    tax = record["tax_amount"]
    return {
        "sale_id": record["sale_id"],
        "sale_line_number": record["sale_line_number"],
        "date_key": KeyResolver.date_to_key(record["sale_date"]),
        "customer_key": key_resolver.resolve("customer", record["customer_id"]),
        "product_key": key_resolver.resolve("product", record["product_id"]),
        "store_key": key_resolver.resolve("store", record["store_id"]),
        "employee_key": key_resolver.resolve("employee", record["employee_id"]),
        "quantity_sold": quantity,
        "unit_price": unit_price,
        "discount_amount": discount,
        "tax_amount": tax,
        # Derived measure — the source POS extract doesn't carry a precomputed
        # total; the warehouse is the single place this formula is defined.
        "total_amount": round(unit_price * quantity - discount + tax, 2),
        "payment_method": record["payment_method"],
    }


def transform_inventory_snapshot(record: dict, key_resolver: KeyResolver) -> dict:
    quantity_on_hand = record["quantity_on_hand"]
    unit_cost = record["unit_cost"]
    return {
        "date_key": KeyResolver.date_to_key(record["snapshot_date"]),
        "product_key": key_resolver.resolve("product", record["product_id"]),
        "store_key": key_resolver.resolve("store", record["store_id"]),
        "supplier_key": key_resolver.resolve("supplier", record["supplier_id"]),
        "quantity_on_hand": quantity_on_hand,
        "quantity_on_order": record["quantity_on_order"],
        "reorder_level": record["reorder_level"],
        "unit_cost": unit_cost,
        "stock_value": round(quantity_on_hand * unit_cost, 2),
    }


def transform_return(record: dict, key_resolver: KeyResolver) -> dict:
    # Deliberately does NOT require the source file to repeat customer/
    # product/store/employee — those are derived from the original sale,
    # which is both more realistic (return desks scan a receipt, not a
    # customer ID) and guarantees a return can never disagree with its sale.
    sale = key_resolver.resolve_sale(record["sale_id"], record["sale_line_number"])
    quantity_returned = record["quantity_returned"]
    return {
        "return_id": record["return_id"],
        "date_key": KeyResolver.date_to_key(record["return_date"]),
        "original_sales_key": sale["sales_key"],
        "customer_key": sale["customer_key"],
        "product_key": sale["product_key"],
        "store_key": sale["store_key"],
        "employee_key": sale["employee_key"],
        "quantity_returned": quantity_returned,
        "refund_amount": round(sale["unit_price"] * quantity_returned, 2),
        "return_reason": record["return_reason"],
    }
