"""Dimension key resolution: natural key (source system id) -> surrogate key.

Fact source data references dimensions by natural key (``customer_id``,
``product_id``, ...); the warehouse's fact tables reference them by
surrogate key (``customer_key``, ``product_key``, ...). Resolving that
mapping is a core, unavoidable step of fact-table ETL — the alternative
(handing the database a natural key and hoping a FK constraint catches the
mismatch) turns a clear "this product doesn't exist yet" data-quality
message into an opaque constraint-violation crash mid-batch.
"""

from __future__ import annotations

import logging
from datetime import date

from sqlalchemy import text
from sqlalchemy.engine import Engine

from etl.exceptions import DataQualityError

logger = logging.getLogger(__name__)

# entity name -> (table, natural_key_column, surrogate_key_column, extra WHERE)
_DIMENSION_LOOKUPS: dict[str, tuple[str, str, str, str]] = {
    "customer": ("dim_customer", "customer_id", "customer_key", "WHERE is_current"),
    "product": ("dim_product", "product_id", "product_key", ""),
    "store": ("dim_store", "store_id", "store_key", ""),
    "supplier": ("dim_supplier", "supplier_id", "supplier_key", ""),
    "employee": ("dim_employee", "employee_id", "employee_key", ""),
}


class KeyResolver:
    """Caches natural-key -> surrogate-key maps for all dimensions, loaded once per run."""

    def __init__(self, engine: Engine):
        self._engine = engine
        self._caches: dict[str, dict[str, int]] = {}
        self._sales_cache: dict[tuple[str, int], dict] = {}

    def refresh(self, entities: list[str] | None = None) -> None:
        """(Re)load the natural->surrogate key cache for the given dimensions
        (or all of them). Call this after loading/updating a dimension so
        subsequent fact pipelines see the latest keys, including brand-new
        rows inserted earlier in the same run.
        """
        for entity in entities or list(_DIMENSION_LOOKUPS):
            table, natural_col, surrogate_col, extra_where = _DIMENSION_LOOKUPS[entity]
            query = text(
                f"SELECT {natural_col}, {surrogate_col} FROM retailiq.{table} {extra_where}"
            )
            with self._engine.connect() as conn:
                rows = conn.execute(query).all()
            self._caches[entity] = {row[0]: row[1] for row in rows}
            logger.debug("KeyResolver: cached %d %s key(s)", len(rows), entity)

    def resolve(self, entity: str, natural_key: str) -> int:
        """Look up a dimension's surrogate key. Raises DataQualityError if not found."""
        cache = self._caches.get(entity)
        if cache is None:
            raise RuntimeError(f"KeyResolver.refresh() was never called for '{entity}'")
        try:
            return cache[natural_key]
        except KeyError as exc:
            raise DataQualityError(
                f"No {entity} dimension row found for natural key {natural_key!r} "
                "(has that dimension been loaded yet?)"
            ) from exc

    def refresh_sales(self) -> None:
        """Cache fact_sales rows keyed by (sale_id, sale_line_number), so
        fact_returns can resolve its dimension keys from the *original sale*
        instead of duplicating them in the source return file.
        """
        query = text(
            "SELECT sale_id, sale_line_number, sales_key, customer_key, "
            "product_key, store_key, employee_key, unit_price "
            "FROM retailiq.fact_sales"
        )
        with self._engine.connect() as conn:
            rows = conn.execute(query).all()
        self._sales_cache = {
            (row.sale_id, row.sale_line_number): {
                "sales_key": row.sales_key,
                "customer_key": row.customer_key,
                "product_key": row.product_key,
                "store_key": row.store_key,
                "employee_key": row.employee_key,
                "unit_price": row.unit_price,
            }
            for row in rows
        }
        logger.debug("KeyResolver: cached %d fact_sales row(s)", len(rows))

    def resolve_sale(self, sale_id: str, sale_line_number: int) -> dict:
        """Look up the original sale a return refers to. Raises DataQualityError if not found."""
        try:
            return self._sales_cache[(sale_id, sale_line_number)]
        except KeyError as exc:
            raise DataQualityError(
                f"No fact_sales row found for (sale_id={sale_id!r}, "
                f"sale_line_number={sale_line_number}) — has that sale been loaded yet?"
            ) from exc

    @staticmethod
    def date_to_key(d: date) -> int:
        """Deterministic date surrogate key (YYYYMMDD) — matches dim_date's
        formula exactly (see database/seeds/001_seed_dimensions.sql), so this
        never needs a database round-trip.
        """
        return d.year * 10000 + d.month * 100 + d.day
