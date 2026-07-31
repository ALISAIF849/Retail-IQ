-- RetailIQ Analytics Layer — analytics-pattern indexes
--
-- Sprint 2's indexes (database/sql/004_create_indexes.sql) cover OLTP-style
-- access: every FK column, plus (store_key, date_key) for the single most
-- common dashboard filter. These add what analytics workloads specifically
-- need on top of that: covering indexes for trend queries, and a partial
-- index matching a query predicate used repeatedly in queries/05_inventory_analysis.sql.
--
-- Real EXPLAIN ANALYZE output for these — including where the planner
-- correctly ignores them at this dataset's current size — is in
-- analytics/README.md's "Query optimization" section. Don't take "the index
-- exists" as proof it helps; that section shows the actual measurement.

SET search_path TO retailiq;

-- Covering index for "sales trend for product X over time" queries
-- (queries/03_product_analysis.sql, 07_window_functions.sql). INCLUDE adds
-- quantity_sold/total_amount to the index leaf pages without making them
-- part of the sort key — enough for Postgres to answer these queries
-- entirely from the index (an index-only scan), never touching the table,
-- once the table is large enough for the planner to prefer it.
CREATE INDEX IF NOT EXISTS ix_fact_sales_product_date_covering
    ON fact_sales (product_key, date_key) INCLUDE (quantity_sold, total_amount);

-- Composite for "this customer's order history over time" (RFM, customer
-- lifetime queries) — Sprint 2 only indexed customer_key alone.
CREATE INDEX IF NOT EXISTS ix_fact_sales_customer_date
    ON fact_sales (customer_key, date_key);

-- Partial index matching the exact predicate queries/05_inventory_analysis.sql
-- filters on repeatedly. A partial index is smaller and faster than a full
-- one precisely because it only ever needs to contain the (typically small)
-- subset of rows that are actually below reorder level.
CREATE INDEX IF NOT EXISTS ix_fact_inventory_below_reorder
    ON fact_inventory (store_key, product_key)
    WHERE quantity_on_hand < reorder_level;

-- dim_product.category is filtered/grouped-by throughout queries/03_product_analysis.sql
-- and the materialized views, but Sprint 2 didn't index it (dimension
-- attributes are rarely filtered directly in an OLTP access pattern).
CREATE INDEX IF NOT EXISTS ix_dim_product_category ON dim_product (category);
