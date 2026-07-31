# etl/

**Sprint 3 — ETL Pipeline**

Extracts retail source data from CSV, cleans and validates it, transforms it to match the Sprint 2 warehouse schema, and loads it into PostgreSQL — incrementally and idempotently. Scope is strictly ETL: no APIs, no dashboards (those are Sprint 5+).

## Pipeline flow

```mermaid
flowchart LR
    CSV["Source CSV\n(etl/data/raw/)"] --> EX["extract.py\nread + incremental filter"]
    EX --> CL["cleaners.py\nmissing values, duplicates"]
    CL --> VA["validators.py\nPydantic schema/type/domain rules"]
    VA -->|invalid| QV["quarantined\n(logged, not loaded)"]
    VA -->|valid| TR["transformers.py\nmap to warehouse shape,\nresolve dimension keys"]
    TR -->|resolution fails| QT["quarantined\n(logged, not loaded)"]
    TR -->|resolved| LD["loader.py\nUPSERT via SQLAlchemy Core"]
    LD --> PG[("PostgreSQL\nretailiq schema")]
    LD --> WM["watermark.py\netl_load_watermark"]
```

Run for all 8 entities by `pipeline.py`'s `run_all()`, in dependency order (dimensions before the facts that reference them; `fact_sales` before `fact_returns`).

## Module map

| Module | Responsibility |
|---|---|
| `extract.py` | Read a source CSV; filter to rows changed since the last watermark |
| `cleaners.py` | Drop rows missing required values, drop duplicates, strip whitespace |
| `validators.py` | Pydantic models per entity — type coercion + domain rules (e.g. `gender` must be one of 4 values) |
| `key_resolver.py` | Natural key -> surrogate key lookups for fact transforms; deterministic `date_key` computation |
| `transformers.py` | Map a validated record into the warehouse column shape; compute derived measures |
| `loader.py` | Idempotent upsert into PostgreSQL via SQLAlchemy Core (reflected tables); SCD2 logic for `dim_customer` |
| `watermark.py` | Read/write `retailiq.etl_load_watermark` (incremental-load control table) |
| `pipeline.py` | `EntityConfig` registry + `run_pipeline()`/`run_all()` orchestration |
| `run_etl.py` | CLI entry point (`python -m etl.run_etl [--full-refresh]`) |

## Running it

```bash
docker compose up -d postgres
psql -h localhost -p 5433 -U retailiq -d retailiq -f database/run_all.sql   # schema + dim_date + demo seed
python -m etl.run_etl --full-refresh    # first run: reload everything
python -m etl.run_etl                   # subsequent runs: incremental only
```

## Design decisions

### Extract -> clean -> validate -> transform -> load (in that order)

Cleaning runs before validation deliberately: pandas-level structural cleanup (blank cells, exact duplicate rows) is cheap and removes noise so Pydantic's schema/domain validation only has to reason about well-formed rows. A row can still fail at two later, distinct points — validation (e.g. `gender` not in the allowed set) or transform (e.g. a fact row references a product natural key that doesn't exist) — and both failure modes are logged and **quarantined**, not fatal. A single bad row must never abort a multi-thousand-row batch.

### Incremental loading = watermark + idempotent upsert, together

Neither alone is sufficient. The watermark (`retailiq.etl_load_watermark`, one row per entity, storing the max `updated_at` successfully processed) limits *what gets extracted* on the next run. The upsert (`INSERT ... ON CONFLICT ... DO UPDATE`) makes *loading the same row twice* safe. Together: a normal incremental run only pulls new/changed rows; a `--full-refresh` re-pulls everything but doesn't duplicate anything, because the conflict target (the natural key, or the fact table's grain columns) is unique either way. This was verified live, not assumed — see "Bugs found by running this against a real database" below.

### `dim_customer` gets real SCD Type 2, not a plain upsert

`load_customer_scd2()` looks up the current row for the incoming natural key and branches three ways: no current row -> insert the first version; a *tracked* attribute (`loyalty_tier`, address fields) changed -> expire the current row and insert a new version; anything else changed (email, phone) -> correct the current row in place. This is the direct payoff of Sprint 2's SCD2 design — everything else in the warehouse is Type 1 (`upsert_records`, plain `ON CONFLICT DO UPDATE`).

### Dimension key resolution: `KeyResolver`

Fact CSVs reference dimensions by natural key (`customer_id`, `product_id`, ...); fact tables store surrogate keys. `KeyResolver` loads each dimension's natural->surrogate map once per pipeline run (`.refresh()`), then resolves in-memory during transform — one query per dimension per run, not one query per row. A resolution failure raises `DataQualityError`, caught per-record by the pipeline and quarantined, rather than reaching PostgreSQL as an opaque foreign-key-violation crash that kills the whole batch.

`dim_date`'s key is the one exception: it's computed directly (`YYYYMMDD`), never looked up — by design from Sprint 2, so ETL never needs a database round-trip just to know a date's key.

### `dim_employee`'s self-referencing manager FK needs two passes

A single CSV row can't resolve `manager_employee_id` to `manager_employee_key` if the manager is defined later in the same file (or not loaded yet at all) — the mapping doesn't exist until every employee row in the batch has been inserted. `pipeline.run_all()` therefore loads all employees with `manager_employee_key = NULL` first, refreshes the `KeyResolver`'s employee cache, then calls `loader.resolve_employee_managers()` to fill in the links in a second pass. This is a standard pattern for any self-referencing dimension, not specific to this schema.

### `fact_returns` derives its dimensions from the original sale, not the source file

The source `returns.csv` carries only `sale_id`, `sale_line_number`, `return_date`, `quantity_returned`, `return_reason` — it does **not** repeat `customer_id`/`product_id`/`store_id`/`employee_id`. `transform_return()` looks up the original `fact_sales` row (via `KeyResolver.resolve_sale()`) and derives everything from it. This is both more realistic (a return desk scans a receipt, not a customer ID) and structurally guarantees a return can never disagree with the sale it reverses.

### SQLAlchemy Core with reflected tables, not the ORM

`loader.get_table()` reflects (`Table(..., autoload_with=engine)`) rather than hand-declaring model classes — Sprint 2's DDL remains the single source of truth for the schema, so ETL can't silently drift out of sync with it. Core's `insert().on_conflict_do_update()` is also a direct fit for batch upsert; the ORM's unit-of-work model (track individual objects, flush a session) is built for app code that mutates one row at a time, not for loading thousands of rows in a single statement.

## Bugs found by running this against a real database

Writing the SQL "looked correct" for all three of these — every one only surfaced by actually running the pipeline against live PostgreSQL and checking real output, not by reading the code:

1. **pandas silently inferred `postal_code` as `int64`.** Every row in `dim_store`, `dim_supplier`, and `dim_customer` was getting quarantined, including obviously-valid ones. Cause: a numeric-looking CSV column gets typed as `int64` by pandas' default inference, and Pydantic's `str` field rejects an `int` input outright (unlike its `int`/`float` fields, which *do* accept numeric strings). Fix: `extract_csv` now reads with `dtype=str` unconditionally — pandas never guesses a type, and Pydantic (a validation library, unlike pandas' type inference) does all the coercion, consistently, for every field. See `extract.py`.
2. **The SCD2 `CHECK (expiry_date > effective_date)` constraint from Sprint 2 broke on same-day updates.** `effective_date`/`expiry_date` are `DATE`, not `TIMESTAMPTZ` — a customer changed twice on the same calendar day needs to expire a row on its own effective date, which `>` forbids. Only found by actually exercising the SCD2 change-detection path against the live table. Fixed at the source: `database/sql/002_create_dim_tables.sql` now uses `>=`.
3. **Testing order matters for catching cascading failures.** The first full run showed `fact_sales`/`fact_returns`/`fact_inventory` all quarantining every row with "dimension not found" errors — which looked like a `KeyResolver` bug, but was actually downstream of bug #1: the dimensions genuinely hadn't loaded, so there was nothing to resolve against. Fixing the root cause (bug #1) fixed all three symptoms at once. Lesson: when several things fail simultaneously, check whether they share an upstream cause before debugging each independently.

## Data quality by design, not by accident

Every enum-like column with a PostgreSQL `CHECK` constraint (Sprint 2) has a matching Pydantic validator here (`gender`, `loyalty_tier`, `store_type`, `payment_method`, `return_reason`). This is deliberate defense-in-depth with a specific reason: `loader.upsert_records()` sends one batched `INSERT` per entity per run — if Pydantic didn't already catch a bad value, a single non-conforming row would fail the database's `CHECK` constraint and roll back the **entire batch**, not just that row. Catching it earlier, per-row, with a clear message, is what keeps one bad record from taking down everyone else's data in the same run.

## Sample data

`etl/data/raw/*.csv` contains realistic sample data with intentionally dirty rows, so the cleaning/validation/transform logic has something real to catch:

| File | Rows | Deliberately dirty |
|---|---|---|
| customers.csv | 18 | 1 exact duplicate, 1 missing first_name, 1 invalid gender |
| products.csv | 21 | 1 negative unit_price |
| stores.csv | 6 | 1 invalid store_type |
| suppliers.csv | 9 | 1 negative lead_time_days |
| employees.csv | 11 | 1 exact duplicate |
| sales.csv | 32 | 1 exact duplicate, 1 zero quantity_sold |
| inventory.csv | 30 | 1 missing unit_cost |
| returns.csv | 10 | 1 referencing a non-existent sale (caught at transform, not validation) |

## Testing

`tests/test_etl_*.py` are fast, isolated unit tests — no database required. They cover `cleaners`, `validators`, `extract`, `key_resolver`, and `transformers` (the pure-logic layers) directly. `loader.py`, `pipeline.py`, and `watermark.py` are database-dependent by nature and are validated by actually running the pipeline against a live PostgreSQL instance (see "Bugs found" above) rather than mocked — a mocked SQLAlchemy engine would not have caught any of those three bugs.

```bash
pytest                          # full suite
pytest --cov=etl --cov-report=term-missing   # ETL coverage specifically
```

## Common mistakes this design avoids

- Trusting pandas' automatic dtype inference for values that will be validated as strings downstream.
- Writing `SELECT ... WHERE natural_key = ...` once per fact row instead of caching the dimension once per run (`KeyResolver`).
- A single `ON DELETE`-unaware, non-upserting `INSERT` that fails (or duplicates) on any re-run.
- Letting one malformed row silently abort processing for the rest of the batch.
- Testing SCD2 logic only against "day 1" scenarios and never exercising the same-day-update edge case.

## Interview questions this sprint prepares you for

1. "How do you design an ETL pipeline to be safely re-runnable?" — watermark + idempotent upsert, and why neither alone is sufficient.
2. "How would you handle a self-referencing dimension (e.g. an employee hierarchy) during a load?" — two-pass load, resolve after every row in the batch exists.
3. "Where should data validation happen — in the application, or let the database's constraints catch it?" — both, deliberately: app-level validation gives clear per-record errors without failing the whole batch; DB constraints are the backstop.
4. "What's the difference between a fatal ETL error and one you'd quarantine and continue past?" — extraction failures (can't read the source at all) vs. per-record data-quality issues.
5. "Why use SQLAlchemy Core instead of the ORM for a bulk data pipeline?" — batch upsert semantics vs. the ORM's one-object-at-a-time unit of work.
