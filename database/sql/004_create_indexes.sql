-- RetailIQ Data Warehouse — supplementary indexes
--
-- PostgreSQL automatically creates an index for every PRIMARY KEY and
-- UNIQUE constraint — those are NOT repeated here. This script only adds
-- indexes PostgreSQL does *not* create for you, primarily:
--   1. Foreign key columns (unindexed FKs are one of the most common causes
--      of slow joins/deletes in production warehouses).
--   2. Composite indexes matching known query patterns (e.g. "sales by
--      store over a date range" — the two columns together, in the order
--      the query filters on, not two separate single-column indexes).

SET search_path TO retailiq;

-- --- dim_employee ---
CREATE INDEX IF NOT EXISTS ix_dim_employee_store_key ON dim_employee (store_key);
CREATE INDEX IF NOT EXISTS ix_dim_employee_manager_key ON dim_employee (manager_employee_key);

-- --- fact_sales ---
CREATE INDEX IF NOT EXISTS ix_fact_sales_date_key ON fact_sales (date_key);
CREATE INDEX IF NOT EXISTS ix_fact_sales_customer_key ON fact_sales (customer_key);
CREATE INDEX IF NOT EXISTS ix_fact_sales_product_key ON fact_sales (product_key);
CREATE INDEX IF NOT EXISTS ix_fact_sales_employee_key ON fact_sales (employee_key);
-- Composite: the dominant BI query pattern is "sales at this store, in this
-- date range" (e.g. every store-level dashboard). Leading with store_key
-- lets Postgres use this index for single-store queries too.
CREATE INDEX IF NOT EXISTS ix_fact_sales_store_date ON fact_sales (store_key, date_key);

-- --- fact_inventory ---
-- date_key is already the leading column of ux_fact_inventory_grain, so it's
-- covered; product_key and store_key still need their own indexes since
-- they're not the leading column of any existing index.
CREATE INDEX IF NOT EXISTS ix_fact_inventory_product_key ON fact_inventory (product_key);
CREATE INDEX IF NOT EXISTS ix_fact_inventory_store_key ON fact_inventory (store_key);
CREATE INDEX IF NOT EXISTS ix_fact_inventory_supplier_key ON fact_inventory (supplier_key);

-- --- fact_returns ---
CREATE INDEX IF NOT EXISTS ix_fact_returns_date_key ON fact_returns (date_key);
CREATE INDEX IF NOT EXISTS ix_fact_returns_original_sales_key ON fact_returns (original_sales_key);
CREATE INDEX IF NOT EXISTS ix_fact_returns_customer_key ON fact_returns (customer_key);
CREATE INDEX IF NOT EXISTS ix_fact_returns_product_key ON fact_returns (product_key);
CREATE INDEX IF NOT EXISTS ix_fact_returns_store_key ON fact_returns (store_key);
