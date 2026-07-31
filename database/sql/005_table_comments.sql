-- RetailIQ Data Warehouse — table & column documentation
--
-- COMMENT ON is real, queryable schema metadata (visible via \d+ in psql,
-- or information_schema/pg_description) — not just an external doc that
-- rots. Every table gets a purpose comment; columns get comments only where
-- the name alone doesn't make the meaning or convention obvious.

SET search_path TO retailiq;

-- ============================== dim_date ==============================
COMMENT ON TABLE dim_date IS
    'Calendar dimension. One row per day, pre-generated (see seeds/001_seed_dimensions.sql). '
    'Every fact table joins to this on date_key instead of storing raw dates, so date '
    'attributes (fiscal quarter, is_weekend, holiday flags) are computed once, not per query.';
COMMENT ON COLUMN dim_date.date_key IS 'Deterministic surrogate key in YYYYMMDD form, e.g. 20250615.';
COMMENT ON COLUMN dim_date.fiscal_year IS 'Indian retail fiscal year (Apr–Mar), named by its starting calendar year.';

-- ============================== dim_customer ==============================
COMMENT ON TABLE dim_customer IS
    'Customer dimension with Slowly Changing Dimension Type 2 history tracking. '
    'A given customer_id may have multiple rows (one per historical version); '
    'exactly one has is_current = TRUE.';
COMMENT ON COLUMN dim_customer.customer_key IS 'Surrogate key — the only key fact tables reference.';
COMMENT ON COLUMN dim_customer.customer_id IS 'Natural key from the source (POS/CRM) system. Repeats across SCD2 versions.';
COMMENT ON COLUMN dim_customer.effective_date IS 'SCD2: date this version of the customer record became current.';
COMMENT ON COLUMN dim_customer.expiry_date IS 'SCD2: date this version was superseded. NULL for the current version.';
COMMENT ON COLUMN dim_customer.is_current IS 'SCD2: TRUE for exactly one row per customer_id (enforced by ux_dim_customer_current).';

-- ============================== dim_product ==============================
COMMENT ON TABLE dim_product IS
    'Product dimension (Type 1 — overwritten in place, no history tracked).';
COMMENT ON COLUMN dim_product.product_id IS 'Natural key from the source catalog system.';
COMMENT ON COLUMN dim_product.unit_cost IS 'Cost to the retailer; used with unit_price for margin analysis.';

-- ============================== dim_store ==============================
COMMENT ON TABLE dim_store IS 'Store dimension: one row per physical or online storefront.';
COMMENT ON COLUMN dim_store.store_type IS 'FLAGSHIP, STANDARD, OUTLET, or ONLINE.';

-- ============================== dim_supplier ==============================
COMMENT ON TABLE dim_supplier IS 'Supplier dimension, referenced by fact_inventory.';
COMMENT ON COLUMN dim_supplier.lead_time_days IS 'Average days between placing and receiving a purchase order.';

-- ============================== dim_employee ==============================
COMMENT ON TABLE dim_employee IS
    'Employee dimension with a self-referencing manager hierarchy and home-store assignment.';
COMMENT ON COLUMN dim_employee.manager_employee_key IS
    'Self-referencing FK to this table''s employee_key. NULL for top-level roles (e.g. regional manager).';

-- ============================== fact_sales ==============================
COMMENT ON TABLE fact_sales IS
    'Transaction-grain fact table: one row per line item per POS sale. '
    'Grain = (sale_id, sale_line_number).';
COMMENT ON COLUMN fact_sales.sale_id IS 'POS transaction/receipt identifier; shared by all line items in one transaction.';
COMMENT ON COLUMN fact_sales.total_amount IS 'quantity_sold * unit_price - discount_amount + tax_amount, computed by ETL.';

-- ============================== fact_inventory ==============================
COMMENT ON TABLE fact_inventory IS
    'Periodic snapshot fact table: one row per (product, store, day). '
    'Represents a point-in-time stock level, not an event — never sum quantity_on_hand across dates.';
COMMENT ON COLUMN fact_inventory.stock_value IS 'quantity_on_hand * unit_cost at the time of the snapshot.';

-- ============================== fact_returns ==============================
COMMENT ON TABLE fact_returns IS
    'Transaction-grain fact table for product returns. Each row references the original '
    'fact_sales line item it reverses via original_sales_key.';
COMMENT ON COLUMN fact_returns.original_sales_key IS 'FK to fact_sales.sales_key — the sale line item being returned.';
