# database/

**Sprint 2 — PostgreSQL Data Warehouse (Star Schema)**

Scope of this sprint is strictly schema design: DDL, constraints, indexes, documentation, and seed data. ETL, APIs, and ML are deliberately out of scope — they consume this schema starting Sprint 3 onward.

## Contents

```
database/
├── sql/
│   ├── 001_create_schema.sql       -- CREATE SCHEMA retailiq
│   ├── 002_create_dim_tables.sql   -- 6 dimension tables
│   ├── 003_create_fact_tables.sql  -- 3 fact tables
│   ├── 004_create_indexes.sql      -- supplementary (non-PK/UNIQUE) indexes
│   └── 005_table_comments.sql      -- COMMENT ON TABLE/COLUMN documentation
├── seeds/
│   ├── 001_seed_dimensions.sql     -- dim_date (generated) + hand-authored dims
│   └── 002_seed_facts.sql          -- set-based realistic fact data
└── run_all.sql                     -- runs everything above, in order
```

Run against a Postgres 16 instance with:

```bash
psql -h localhost -p 5433 -U retailiq -d retailiq -f database/run_all.sql
```

## Entity-relationship diagram

```mermaid
erDiagram
    dim_date ||--o{ fact_sales : "date_key"
    dim_customer ||--o{ fact_sales : "customer_key"
    dim_product ||--o{ fact_sales : "product_key"
    dim_store ||--o{ fact_sales : "store_key"
    dim_employee ||--o{ fact_sales : "employee_key"

    dim_date ||--o{ fact_inventory : "date_key"
    dim_product ||--o{ fact_inventory : "product_key"
    dim_store ||--o{ fact_inventory : "store_key"
    dim_supplier ||--o{ fact_inventory : "supplier_key"

    dim_date ||--o{ fact_returns : "date_key"
    dim_customer ||--o{ fact_returns : "customer_key"
    dim_product ||--o{ fact_returns : "product_key"
    dim_store ||--o{ fact_returns : "store_key"
    dim_employee ||--o{ fact_returns : "employee_key"
    fact_sales ||--o{ fact_returns : "original_sales_key"

    dim_store ||--o{ dim_employee : "store_key"
    dim_employee ||--o{ dim_employee : "manager_employee_key"

    dim_date {
        int date_key PK
        date full_date
        int fiscal_year
    }
    dim_customer {
        int customer_key PK
        varchar customer_id
        varchar loyalty_tier
        boolean is_current
    }
    dim_product {
        int product_key PK
        varchar product_id
        varchar category
        numeric unit_price
    }
    dim_store {
        int store_key PK
        varchar store_id
        varchar store_type
    }
    dim_supplier {
        int supplier_key PK
        varchar supplier_id
    }
    dim_employee {
        int employee_key PK
        varchar employee_id
        int store_key FK
        int manager_employee_key FK
    }
    fact_sales {
        bigint sales_key PK
        varchar sale_id
        int date_key FK
        int customer_key FK
        int product_key FK
        int store_key FK
        int employee_key FK
        numeric total_amount
    }
    fact_inventory {
        bigint inventory_key PK
        int date_key FK
        int product_key FK
        int store_key FK
        int supplier_key FK
        int quantity_on_hand
    }
    fact_returns {
        bigint return_key PK
        int date_key FK
        bigint original_sales_key FK
        int customer_key FK
        int product_key FK
        int store_key FK
        int employee_key FK
    }
```

## Design decisions

### Star schema over 3NF / snowflake

The source-of-truth transactional (OLTP) system is where 3NF belongs — it prevents update anomalies on data that changes constantly. The warehouse serves a different purpose: fast, understandable analytical queries. A star schema (one fact table, denormalized dimensions directly attached to it) trades a small amount of storage redundancy for queries that need far fewer joins than a snowflake schema (where dimensions are themselves normalized into sub-dimensions). For a warehouse this size, snowflaking would only add join overhead without a meaningful storage win — it's the right call at 1000x this scale, not here.

### Surrogate keys everywhere fact tables attach

Every dimension has an `IDENTITY`-generated surrogate key (`customer_key`, `product_key`, ...) that fact tables reference — never the natural/business key (`customer_id`, `product_id`, ...). Reasons:
- Source systems reuse or change natural keys; surrogate keys are warehouse-controlled and immutable.
- Surrogate keys are what make Slowly Changing Dimensions possible — a natural key can appear on multiple dimension rows (multiple historical versions), but each version gets its own unique surrogate key.
- Integer joins are faster than string joins at scale.

`dim_date` is the deliberate exception: `date_key` is a *deterministic* surrogate (`YYYYMMDD` as integer), not an `IDENTITY`. This lets any part of the codebase compute a date's key directly from a timestamp without a dimension lookup — a very common, intentional pattern for date dimensions specifically.

### SCD Type 2 on `dim_customer` only

`dim_customer` tracks history (`effective_date`, `expiry_date`, `is_current`) because "what was this customer's loyalty tier before their most recent upgrade" is a real analytical question (e.g., did the upgrade change spending behavior?). The other five dimensions use Type 1 (overwrite in place) — tracking full history on every dimension would add complexity with no corresponding business question driving it in this project's scope. This is a judgment call every real warehouse team makes per-dimension, not a rule applied uniformly.

> **Updated in Sprint 3:** the original `expiry_date > effective_date` CHECK constraint broke on legitimate same-day updates (these columns are `DATE`, not `TIMESTAMPTZ`) — found by actually exercising the SCD2 path against a live database, not by reading the DDL. Now `>=`. Full story in [`etl/README.md`](../etl/README.md#bugs-found-by-running-this-against-a-real-database).

**Enforcing "one current row per customer"** can't use a plain `UNIQUE(customer_id)` constraint — that would forbid the historical rows SCD2 requires. Instead: `CREATE UNIQUE INDEX ... ON dim_customer(customer_id) WHERE is_current` — a **partial index**, which only enforces uniqueness among rows matching the predicate.

### Two fact table grains, deliberately

- **`fact_sales`** and **`fact_returns`** are **transaction-grain**: one row per real-world event (a line item sold, a line item returned). You can safely `SUM()` any measure across any set of rows.
- **`fact_inventory`** is a **periodic snapshot**: one row per (product, store, day), representing a *state* at that point in time. Summing `quantity_on_hand` across dates is meaningless — you'd want the latest snapshot per key, or an average, never a sum. This distinction (event vs. state) is one of the most common places analysts get warehouse queries wrong, which is exactly why both patterns are represented here.

### `ON DELETE RESTRICT` on every fact→dimension FK

A dimension row referenced by any fact row cannot be deleted — it must be deactivated (`is_active = FALSE`) instead. This protects historical fact data from silently losing its dimensional context. The two exceptions are `dim_employee.store_key` and `manager_employee_key`, which are nullable and use `RESTRICT`/`SET NULL` respectively, since org structure (unlike a completed sale) is expected to change.

### Indexing philosophy

Postgres auto-indexes primary keys and `UNIQUE` constraints — `004_create_indexes.sql` only adds what Postgres doesn't create automatically: every foreign key column (unindexed FKs are a very common cause of slow joins and slow cascading deletes), plus one composite index (`fact_sales(store_key, date_key)`) matching the dominant query pattern of store-level dashboards over a date range.

## Common mistakes this design avoids

- Using natural keys as fact table foreign keys (breaks the moment a source system reuses or changes an ID).
- Forgetting to index foreign key columns (Postgres does not do this automatically, unlike primary keys).
- Modeling inventory as a transaction fact and summing stock levels across dates (produces meaningless totals).
- A single `UNIQUE(customer_id)` constraint that makes SCD2 impossible.

## Interview questions this sprint prepares you for

1. "What's the difference between a star schema and a snowflake schema, and when would you pick one over the other?"
2. "Walk me through Slowly Changing Dimension types 1, 2, and 3. Where would you use each?"
3. "Why do fact tables use surrogate keys instead of the natural keys from the source system?"
4. "What's the difference between a transaction-grain and a periodic-snapshot fact table? Give an example of each."
5. "Does PostgreSQL automatically index foreign key columns? Why does this matter for join performance?"
