"""Pipeline orchestration: wires extract -> clean -> validate -> transform ->
load together per entity, via a small declarative EntityConfig, and defines
the dependency-ordered run across all 8 entities.

A config-driven design (one EntityConfig per entity, one generic
``run_pipeline`` function) was chosen over 8 bespoke per-entity scripts —
the extract/clean/validate/load mechanics are identical for every entity;
only the source file, the raw schema, and the transform differ, so those
are exactly the three things each EntityConfig varies.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Optional, Type

import pandas as pd
from pydantic import BaseModel
from sqlalchemy.engine import Engine

from configs.settings import get_settings
from etl import cleaners, loader, transformers, validators, watermark
from etl.exceptions import DataQualityError, ExtractionError
from etl.extract import extract_csv, filter_since_watermark
from etl.key_resolver import KeyResolver

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    entity: str
    status: str = "SUCCESS"
    extracted: int = 0
    quarantined_validation: int = 0
    quarantined_transform: int = 0
    loaded: int = 0
    duration_seconds: float = 0.0

    @property
    def quarantined_total(self) -> int:
        return self.quarantined_validation + self.quarantined_transform

    def __str__(self) -> str:
        return (
            f"{self.entity:<16} {self.status:<8} extracted={self.extracted:<5} "
            f"loaded={self.loaded:<5} quarantined={self.quarantined_total:<4} "
            f"({self.duration_seconds:.2f}s)"
        )


@dataclass
class EntityConfig:
    name: str  # also the watermark control-table key
    csv_filename: str
    raw_model: Type[BaseModel]
    required_columns: list[str]
    dedupe_subset: Optional[list[str]]
    transform: Callable
    needs_resolver: bool
    loader_fn: Callable[[Engine, list[dict]], int]


def run_pipeline(
    engine: Engine,
    config: EntityConfig,
    key_resolver: KeyResolver,
    full_refresh: bool = False,
) -> tuple[PipelineResult, list[dict]]:
    """Run one entity's full extract->clean->validate->transform->load cycle.

    Returns the result plus the list of *validated* (pre-transform) source
    records — dim_employee's manager-link resolution needs a second field
    (manager_employee_id) that doesn't belong in the warehouse-shaped
    transformed dict, so the pipeline hands the raw validated records back
    rather than each transform function smuggling extra fields through.
    """
    start = time.monotonic()
    result = PipelineResult(entity=config.name)
    settings = get_settings()
    csv_path = settings.etl_raw_data_dir / config.csv_filename

    try:
        df = extract_csv(csv_path)
    except ExtractionError as exc:
        logger.error("Extraction failed for %s: %s", config.name, exc)
        result.status = "FAILED"
        result.duration_seconds = time.monotonic() - start
        return result, []

    result.extracted = len(df)

    since = None if full_refresh else watermark.get_watermark(engine, config.name)
    df = filter_since_watermark(df, "updated_at", pd.Timestamp(since) if since else None)

    df = cleaners.clean(df, config.required_columns, config.dedupe_subset)

    valid_records, quarantined = validators.validate_records(df, config.raw_model)
    result.quarantined_validation = len(quarantined)

    transformed: list[dict] = []
    for record in valid_records:
        try:
            row = (
                config.transform(record, key_resolver)
                if config.needs_resolver
                else config.transform(record)
            )
            transformed.append(row)
        except DataQualityError as exc:
            logger.warning("Transform rejected a %s record: %s", config.name, exc)
            result.quarantined_transform += 1

    result.loaded = config.loader_fn(engine, transformed)

    if not df.empty:
        new_watermark = pd.to_datetime(df["updated_at"]).max().to_pydatetime()
    else:
        new_watermark = since or datetime.now(timezone.utc)
    watermark.set_watermark(
        engine, config.name, new_watermark, result.loaded, result.quarantined_total, result.status
    )

    result.duration_seconds = time.monotonic() - start
    logger.info(str(result))
    return result, valid_records


# ============================================================================
# Entity registry — extract/clean/validate/load mechanics are shared; only
# the source, schema, and transform vary per entity.
# ============================================================================

STORE = EntityConfig(
    name="dim_store",
    csv_filename="stores.csv",
    raw_model=validators.RawStore,
    required_columns=[
        "store_id",
        "store_name",
        "store_type",
        "city",
        "state",
        "region",
        "open_date",
    ],
    dedupe_subset=["store_id"],
    transform=transformers.transform_store,
    needs_resolver=False,
    loader_fn=lambda engine, records: loader.upsert_records(
        engine, "dim_store", records, ["store_id"]
    ),
)

SUPPLIER = EntityConfig(
    name="dim_supplier",
    csv_filename="suppliers.csv",
    raw_model=validators.RawSupplier,
    required_columns=["supplier_id", "supplier_name"],
    dedupe_subset=["supplier_id"],
    transform=transformers.transform_supplier,
    needs_resolver=False,
    loader_fn=lambda engine, records: loader.upsert_records(
        engine, "dim_supplier", records, ["supplier_id"]
    ),
)

PRODUCT = EntityConfig(
    name="dim_product",
    csv_filename="products.csv",
    raw_model=validators.RawProduct,
    required_columns=["product_id", "sku", "product_name", "category", "unit_price", "unit_cost"],
    dedupe_subset=["product_id"],
    transform=transformers.transform_product,
    needs_resolver=False,
    loader_fn=lambda engine, records: loader.upsert_records(
        engine, "dim_product", records, ["product_id"]
    ),
)

EMPLOYEE = EntityConfig(
    name="dim_employee",
    csv_filename="employees.csv",
    raw_model=validators.RawEmployee,
    required_columns=[
        "employee_id",
        "first_name",
        "last_name",
        "job_title",
        "department",
        "hire_date",
    ],
    dedupe_subset=["employee_id"],
    transform=transformers.transform_employee,
    needs_resolver=True,  # resolves store_id -> store_key
    loader_fn=lambda engine, records: loader.upsert_records(
        engine, "dim_employee", records, ["employee_id"]
    ),
)

CUSTOMER = EntityConfig(
    name="dim_customer",
    csv_filename="customers.csv",
    raw_model=validators.RawCustomer,
    required_columns=["customer_id", "first_name", "last_name", "registration_date"],
    dedupe_subset=["customer_id"],
    transform=transformers.transform_customer,
    needs_resolver=False,
    loader_fn=loader.load_customer_scd2,  # SCD2, not a plain upsert — see loader.py
)

SALES = EntityConfig(
    name="fact_sales",
    csv_filename="sales.csv",
    raw_model=validators.RawSale,
    required_columns=[
        "sale_id",
        "sale_line_number",
        "sale_date",
        "customer_id",
        "product_id",
        "store_id",
        "employee_id",
    ],
    dedupe_subset=["sale_id", "sale_line_number"],
    transform=transformers.transform_sale,
    needs_resolver=True,
    loader_fn=lambda engine, records: loader.upsert_records(
        engine, "fact_sales", records, ["sale_id", "sale_line_number"]
    ),
)

INVENTORY = EntityConfig(
    name="fact_inventory",
    csv_filename="inventory.csv",
    raw_model=validators.RawInventorySnapshot,
    required_columns=[
        "snapshot_date",
        "product_id",
        "store_id",
        "supplier_id",
        "quantity_on_hand",
        "unit_cost",
    ],
    dedupe_subset=["snapshot_date", "product_id", "store_id"],
    transform=transformers.transform_inventory_snapshot,
    needs_resolver=True,
    loader_fn=lambda engine, records: loader.upsert_records(
        engine, "fact_inventory", records, ["date_key", "product_key", "store_key"]
    ),
)

RETURNS = EntityConfig(
    name="fact_returns",
    csv_filename="returns.csv",
    raw_model=validators.RawReturn,
    required_columns=[
        "return_id",
        "sale_id",
        "sale_line_number",
        "return_date",
        "quantity_returned",
        "return_reason",
    ],
    dedupe_subset=["return_id"],
    transform=transformers.transform_return,
    needs_resolver=True,
    loader_fn=lambda engine, records: loader.upsert_records(
        engine, "fact_returns", records, ["return_id"]
    ),
)


def run_all(engine: Engine, full_refresh: bool = False) -> list[PipelineResult]:
    """Run every entity pipeline in dependency order.

    Order matters: dimensions before the facts that reference them,
    dim_store before dim_employee (home-store lookup), and fact_sales
    before fact_returns (a return resolves its dimensions from the sale
    it reverses — see transformers.transform_return).
    """
    key_resolver = KeyResolver(engine)
    results: list[PipelineResult] = []

    store_result, _ = run_pipeline(engine, STORE, key_resolver, full_refresh)
    results.append(store_result)
    key_resolver.refresh(["store"])

    for config in (SUPPLIER, PRODUCT):
        result, _ = run_pipeline(engine, config, key_resolver, full_refresh)
        results.append(result)

    employee_result, employee_records = run_pipeline(engine, EMPLOYEE, key_resolver, full_refresh)
    results.append(employee_result)
    # Self-referencing manager FK: only resolvable once every employee row
    # in this batch exists, hence the dedicated second pass (see loader.py).
    manager_links = [
        (r["employee_id"], r["manager_employee_id"])
        for r in employee_records
        if r.get("manager_employee_id")
    ]
    if manager_links:
        key_resolver.refresh(["employee"])
        loader.resolve_employee_managers(engine, manager_links)

    customer_result, _ = run_pipeline(engine, CUSTOMER, key_resolver, full_refresh)
    results.append(customer_result)

    key_resolver.refresh(["customer", "product", "store", "employee"])
    sales_result, _ = run_pipeline(engine, SALES, key_resolver, full_refresh)
    results.append(sales_result)

    key_resolver.refresh_sales()
    returns_result, _ = run_pipeline(engine, RETURNS, key_resolver, full_refresh)
    results.append(returns_result)

    key_resolver.refresh(["supplier"])
    inventory_result, _ = run_pipeline(engine, INVENTORY, key_resolver, full_refresh)
    results.append(inventory_result)

    return results
