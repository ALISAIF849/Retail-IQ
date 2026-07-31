"""Load: idempotent writes into the PostgreSQL warehouse via SQLAlchemy Core.

Table objects are *reflected* from the live database (autoload_with=engine)
rather than hand-declared here — Sprint 2's DDL is the single source of
truth for the schema, and reflection means this module can never silently
drift out of sync with it (the trade-off: building a Table object requires
a live DB connection, which is a non-issue since ETL always needs one anyway).

Every write goes through PostgreSQL's ``INSERT ... ON CONFLICT DO UPDATE``
(upsert), not a plain INSERT — this is what makes re-running a pipeline,
whether deliberately or after a crash, safe rather than something that
requires manually cleaning up partial data first.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone

from sqlalchemy import MetaData, Table, create_engine, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Engine

from configs.settings import get_settings

logger = logging.getLogger(__name__)

_metadata = MetaData(schema="retailiq")
# Keyed by (engine identity, table name) — not just table name — so tests
# that build a second engine against a different database never risk
# reusing a Table reflected from the wrong one.
_table_cache: dict[tuple[int, str], Table] = {}


def get_engine() -> Engine:
    """Create the SQLAlchemy engine from application settings.

    ``pool_pre_ping`` checks each pooled connection with a lightweight query
    before handing it out — without it, a connection that Postgres or a
    load balancer silently dropped while idle would surface as a confusing
    mid-transaction error instead of being transparently reconnected.
    """
    settings = get_settings()
    return create_engine(settings.database_url, pool_pre_ping=True)


def get_table(engine: Engine, table_name: str) -> Table:
    """Reflect (and cache) a warehouse table's structure from the live database."""
    cache_key = (id(engine), table_name)
    if cache_key not in _table_cache:
        _table_cache[cache_key] = Table(
            table_name, _metadata, autoload_with=engine, extend_existing=True
        )
    return _table_cache[cache_key]


def upsert_records(
    engine: Engine,
    table_name: str,
    records: list[dict],
    conflict_columns: list[str],
    index_where: str | None = None,
) -> int:
    """Insert records, updating on conflict. Returns the number of rows written.

    ``index_where`` is required when the conflict target is a partial unique
    index (e.g. dim_customer's "one current row per customer_id") rather than
    a plain UNIQUE constraint.
    """
    if not records:
        return 0

    table = get_table(engine, table_name)
    update_columns = [k for k in records[0].keys() if k not in conflict_columns]

    stmt = pg_insert(table).values(records)
    set_ = {col: getattr(stmt.excluded, col) for col in update_columns}
    conflict_kwargs = {"index_elements": conflict_columns, "set_": set_}
    if index_where is not None:
        conflict_kwargs["index_where"] = text(index_where)
    stmt = stmt.on_conflict_do_update(**conflict_kwargs)

    with engine.begin() as conn:
        result = conn.execute(stmt)

    logger.info("Upserted %d row(s) into %s", result.rowcount, table_name)
    return result.rowcount


# dim_customer attributes that trigger a new SCD2 version when changed.
# Anything not in this list (email, phone typo fixes, etc.) is treated as a
# correction to the current row, not a new "version" of the customer.
_SCD2_TRACKED_ATTRIBUTES = ("loyalty_tier", "address_line1", "city", "state", "postal_code")


def load_customer_scd2(engine: Engine, records: list[dict]) -> int:
    """SCD Type 2 upsert for dim_customer.

    For each incoming customer record:
      - no current row exists yet -> insert as the first version
      - current row exists, a tracked attribute changed -> expire the
        current row (is_current=FALSE, expiry_date=today) and insert a new
        version
      - current row exists, nothing tracked changed -> update the current
        row in place (Type 1 correction), no new version
    """
    if not records:
        return 0

    table = get_table(engine, "dim_customer")
    today = date.today()
    written = 0

    with engine.begin() as conn:
        for record in records:
            current = (
                conn.execute(
                    text(
                        "SELECT customer_key, loyalty_tier, address_line1, city, "
                        "state, postal_code "
                        "FROM retailiq.dim_customer WHERE customer_id = :cid AND is_current"
                    ),
                    {"cid": record["customer_id"]},
                )
                .mappings()
                .first()
            )

            if current is None:
                conn.execute(table.insert().values(**record))
                written += 1
                continue

            changed = any(current[attr] != record.get(attr) for attr in _SCD2_TRACKED_ATTRIBUTES)
            if not changed:
                non_tracked = {k: v for k, v in record.items() if k not in _SCD2_TRACKED_ATTRIBUTES}
                conn.execute(
                    table.update()
                    .where(table.c.customer_key == current["customer_key"])
                    .values(**non_tracked, updated_at=datetime.now(timezone.utc))
                )
                written += 1
                continue

            conn.execute(
                table.update()
                .where(table.c.customer_key == current["customer_key"])
                .values(is_current=False, expiry_date=today, updated_at=datetime.now(timezone.utc))
            )
            conn.execute(table.insert().values(**record))
            written += 1

    logger.info("SCD2 upsert into dim_customer: %d record(s) processed", written)
    return written


def resolve_employee_managers(engine: Engine, links: list[tuple[str, str]]) -> int:
    """Second pass for dim_employee's self-referencing manager FK.

    ``links`` is a list of (employee_id, manager_employee_id) natural-key
    pairs. Must run after every employee row in the batch has already been
    inserted (see etl/README.md for why a single-pass load can't resolve
    this for a self-referencing dimension).
    """
    if not links:
        return 0

    table = get_table(engine, "dim_employee")
    updated = 0
    with engine.begin() as conn:
        employee_keys = dict(
            conn.execute(text("SELECT employee_id, employee_key FROM retailiq.dim_employee")).all()
        )
        for employee_id, manager_employee_id in links:
            manager_key = employee_keys.get(manager_employee_id)
            if manager_key is None:
                logger.warning(
                    "Skipping manager link for %s: manager %s not found",
                    employee_id,
                    manager_employee_id,
                )
                continue
            conn.execute(
                table.update()
                .where(table.c.employee_id == employee_id)
                .values(manager_employee_key=manager_key)
            )
            updated += 1

    logger.info("Resolved %d employee manager link(s)", updated)
    return updated
