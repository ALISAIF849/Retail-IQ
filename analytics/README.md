# analytics/

**Sprint 4 — SQL Analytics Layer**

Views, materialized views, functions/procedures, triggers, and 57 business queries sitting between the Sprint 2 warehouse and everything downstream (Power BI in Sprint 5, the API in Sprint 7, the AI SQL agent in Sprint 8). All objects live under `analytics/sql/`, applied in numeric order.

## Contents

```
analytics/sql/
├── 000_support_tables.sql            -- audit/log/alert tables backing the triggers & procedures below
├── 001_views.sql                     -- 6 views: denormalized detail grains + org chart
├── 002_materialized_views.sql        -- 4 MVs: expensive multi-join rollups (RFM, monthly, etc.)
├── 003_functions_and_procedures.sql  -- 3 functions (SELECT-able) + 3 procedures (CALL, side effects)
├── 004_triggers.sql                  -- 3 triggers: updated_at, price audit, low-stock alert
├── 005_index_optimization.sql        -- analytics-pattern indexes (covering, composite, partial)
├── run_all.sql                       -- applies everything above, in order
└── queries/                          -- 57 business queries, organized by theme (see below)
```

Run against a warehouse that already has Sprint 2's schema + Sprint 3's ETL output:

```bash
psql -h localhost -p 5433 -U retailiq -d retailiq -f analytics/sql/run_all.sql
```

## Views vs. materialized views — the rule I used

**Plain view** when the query is either row-level detail (no aggregation to avoid recomputing) or a single cheap `GROUP BY`. **Materialized view** when it aggregates across the full fact history with multiple joins — expensive enough that recomputing it on every dashboard load is wasteful, and where some staleness between refreshes is acceptable. Getting this backwards in either direction is a real mistake: materializing something cheap wastes refresh cycles and risks staleness for no reason; leaving something expensive as a plain view makes every page load pay the full aggregation cost.

| Object | Type | Why |
|---|---|---|
| `vw_sales_detail`, `vw_returns_detail`, `vw_inventory_detail` | View | Row-level detail — the join, not an aggregation, is the whole point |
| `vw_daily_sales_summary` | View | Single `GROUP BY` over one fact table — cheap |
| `vw_employee_hierarchy` | View | Recursive CTE, but over ~10 rows — trivial cost |
| `mv_monthly_sales_by_store` | Materialized | 3-way join aggregated over the full sales history |
| `mv_product_performance` | Materialized | Two independent aggregations (sales + returns) joined per product |
| `mv_customer_rfm` | Materialized | Aggregation + 3 window functions (`NTILE`) over every customer's full order history — reused by Sprint 6's ML models, so it's worth precomputing once |
| `mv_daily_inventory_valuation` | Materialized | Aggregated across every store/product/day combination |

Every materialized view has a `UNIQUE` index on its natural grain — **required** for `REFRESH MATERIALIZED VIEW CONCURRENTLY`, which refreshes without taking a lock that blocks concurrent readers. Without it, refreshing blocks every query trying to read the view at the same time.

## Functions vs. procedures

Functions return a value and compose inside `SELECT`; procedures perform an action with side effects and run via `CALL`, with their own transaction control.

| Object | Kind | Purpose |
|---|---|---|
| `fn_calculate_order_total` | Function | The exact `total_amount` formula from `etl/transformers.py` — one definition, not two |
| `fn_customer_summary` | Function | Customer-360 summary: orders, spend, AOV, favorite category |
| `fn_store_kpis` | Function | Store performance over a date range |
| `sp_refresh_all_materialized_views` | Procedure | Refreshes all 4 MVs, logs each to `mv_refresh_log`, one failure doesn't block the rest |
| `sp_apply_product_price_change` | Procedure | Validated price update (rejects >50% single-step swings) |
| `sp_close_store` | Procedure | Closes a store **and** deactivates its employees atomically |

### A real gotcha hit while testing these

Calling a procedure containing `COMMIT` from *inside a multi-statement query string* fails:

```
ERROR:  invalid transaction termination
CONTEXT:  PL/pgSQL function sp_apply_product_price_change(...) line 20 at COMMIT
```

This happens because PostgreSQL implicitly wraps multiple semicolon-separated statements sent in a single query string in one transaction block — and a procedure's internal `COMMIT`/`ROLLBACK` is only legal when the `CALL` itself is the top-level statement, not nested inside an existing transaction. **Practical rule: these three procedures must be invoked as standalone `CALL` statements** (one per query string/application round-trip), never batched with other statements or called from inside another transaction. `sp_refresh_all_materialized_views` relies on this deliberately — its per-view `COMMIT` is what makes "one MV refresh failure doesn't roll back the others" true.

## Triggers — used only where a CHECK constraint can't do the job

| Trigger | Fires on | Why not a CHECK constraint |
|---|---|---|
| `trg_dim_customer_set_updated_at`, `trg_dim_product_set_updated_at` | `BEFORE UPDATE` | Mechanical column maintenance, not a constraint |
| `trg_dim_product_price_change` | `AFTER UPDATE` | Needs to **record** history, not just validate a value |
| `trg_fact_inventory_low_stock` | `AFTER INSERT OR UPDATE` | Needs to compare two columns *and* write a new row elsewhere — a CHECK can only validate the row being written |

Verified live: updating `dim_product.unit_price` writes a `product_price_audit` row automatically; updating `fact_inventory` rows with `quantity_on_hand < reorder_level` writes to `low_stock_alert` automatically. Triggers only fire on *future* DML — rows already in the table when a trigger is created don't retroactively raise alerts, confirmed by testing against Sprint 3's already-loaded data (0 alerts existed until the first post-trigger `UPDATE`).

## Query optimization — real `EXPLAIN` output, not a guess

`005_index_optimization.sql` adds a covering index (`fact_sales(product_key, date_key) INCLUDE (...)`), a composite index, and a partial index. Here's what actually happened running `EXPLAIN ANALYZE` against them on the current ~30-row `fact_sales` table:

```
EXPLAIN ANALYZE SELECT product_key, date_key, quantity_sold, total_amount
FROM fact_sales WHERE product_key = 1 AND date_key >= 20250101;

 Seq Scan on fact_sales  (cost=0.00..1.45 rows=1 width=28) (actual time=0.010..0.013 rows=2 loops=1)
   Filter: ((date_key >= 20250101) AND (product_key = 1))
```

The planner **ignored the new covering index entirely** and chose a sequential scan. Forcing the alternative (`SET enable_seqscan = off`) to see what the index plan would have cost:

```
 Index Only Scan using ix_fact_sales_product_date_covering on fact_sales
   (cost=0.14..8.16 rows=1 width=28) (actual time=0.747..0.750 rows=2 loops=1)
```

**The index scan's estimated cost (8.16) is higher than the sequential scan's (1.45).** This is the planner working correctly, not a failure to use the index: at 30 rows, the entire table fits in a fraction of a disk page, so a linear scan is cheaper than the overhead of a B-tree lookup plus a heap fetch. This is real, measured evidence for a genuinely important lesson — **"I added an index" is not the same claim as "the index helps."** Sequential-scan cost grows roughly linearly with table size; index-scan cost grows roughly with `log(table size) × selectivity`. The crossover point where Postgres starts preferring the index is typically thousands of rows for a query this selective, not 30. These indexes are correct to add now (Sprint 6+ will load far more historical data, and the query *shapes* — filtering by product+date, by customer+date, by low-stock predicate — are already the right ones to have covered), but their payoff isn't visible yet, and claiming otherwise would be exactly the kind of unverified performance claim this project has avoided making at every prior sprint.

## Business queries (57 total)

| File | Count | Covers |
|---|---|---|
| `queries/01_sales_analysis.sql` | 8 | Revenue trends, MoM growth, running totals, payment mix |
| `queries/02_customer_analysis.sql` | 8 | Lifetime value, RFM, cohorts, churn risk, purchase frequency |
| `queries/03_product_analysis.sql` | 7 | Margin, category performance, never-sold products, price history |
| `queries/04_store_analysis.sql` | 6 | Store/region ranking, revenue-per-employee, online vs. physical |
| `queries/05_inventory_analysis.sql` | 6 | Stock valuation, low-stock alerts, turnover, supplier risk |
| `queries/06_returns_analysis.sql` | 6 | Return rate by product/store, top reasons, fraud-risk signal |
| `queries/07_window_functions.sql` | 6 | `ROW_NUMBER`/`RANK`/`DENSE_RANK`, `LAG`/`LEAD`, running totals, `NTILE`, `FIRST_VALUE`/`LAST_VALUE`, `PERCENT_RANK`/`CUME_DIST` |
| `queries/08_ctes_and_recursive.sql` | 5 | Multi-step CTEs, org-chart recursion (general + parameterized), top-N-per-group, recursive date spine |
| `queries/09_executive_kpis.sql` | 5 | Headline KPIs, YoY, overall return rate, quarterly trend, inventory position |

Every query was run against the live database while writing this sprint, not just checked for valid syntax — results were spot-checked against known values (e.g. `fn_calculate_order_total` reproducing an actual `fact_sales.total_amount`, the recursive org chart matching the real 3-level hierarchy from Sprint 3's sample data).

## Common mistakes this design avoids

- Querying `fact_sales`/`dim_*` directly from five different downstream tools, each redefining "revenue" slightly differently.
- Materializing a cheap single-table aggregation (wasted refresh cost) or leaving an expensive multi-join rollup as a plain view (recomputed every query).
- A materialized view with no unique index, forcing `REFRESH MATERIALIZED VIEW` (blocking) instead of `CONCURRENTLY`.
- Using a trigger where a `CHECK` constraint would do (harder to reason about, worse performance) — or the reverse, trying to make a `CHECK` constraint do something it structurally cannot (write to another table).
- Assuming "I added an index" implies "queries got faster" without ever running `EXPLAIN` to check.

## Interview questions this sprint prepares you for

1. "When would you use a materialized view instead of a regular view?" — cost of the aggregation vs. acceptable staleness.
2. "What's required for `REFRESH MATERIALIZED VIEW CONCURRENTLY` to work, and why does it matter?"
3. "What's the difference between a PostgreSQL function and a procedure?"
4. "Walk me through a recursive CTE — what are the anchor and recursive terms, and how do you guard against infinite recursion in a cyclic graph?" (see `vw_employee_hierarchy`'s `NOT e.employee_key = ANY(oc.path)` guard)
5. "How do you read an `EXPLAIN ANALYZE` plan, and why might Postgres ignore an index you just created?"
6. "What's the difference between `RANK`, `DENSE_RANK`, and `ROW_NUMBER`?"
