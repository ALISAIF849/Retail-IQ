-- RetailIQ Analytics Layer — views
--
-- These are the ONLY objects Power BI (Sprint 5), the API (Sprint 7), and
-- the AI SQL agent (Sprint 8) should query against — never fact_sales /
-- dim_* directly. Centralizing joins and business rules (e.g. "current"
-- customer filtering) here means "what counts as revenue" is defined once,
-- not re-derived slightly differently in five different dashboards.
--
-- Plain views here are either row-level detail (no aggregation cost to
-- avoid) or cheap single-table aggregations. Anything that aggregates
-- across the full fact history with multiple joins is a MATERIALIZED view
-- instead (002_materialized_views.sql) — recomputing that on every
-- dashboard load would be wasteful.

SET search_path TO retailiq;

-- ============================================================================
-- vw_sales_detail — the fully denormalized sales grain. Almost every sales
-- query in queries/ starts from this view instead of re-joining 5 tables.
-- ============================================================================
CREATE OR REPLACE VIEW vw_sales_detail AS
SELECT
    fs.sales_key,
    fs.sale_id,
    fs.sale_line_number,
    d.full_date               AS sale_date,
    d.year,
    d.quarter,
    d.month_num,
    d.month_name,
    d.day_name,
    d.is_weekend,
    d.fiscal_year,
    d.fiscal_quarter,
    c.customer_key,
    c.customer_id,
    c.first_name || ' ' || c.last_name AS customer_name,
    c.loyalty_tier,
    c.city                    AS customer_city,
    c.state                   AS customer_state,
    p.product_key,
    p.product_id,
    p.product_name,
    p.category,
    p.subcategory,
    p.brand,
    s.store_key,
    s.store_id,
    s.store_name,
    s.store_type,
    s.region,
    e.employee_key,
    e.employee_id,
    e.first_name || ' ' || e.last_name AS employee_name,
    fs.quantity_sold,
    fs.unit_price,
    fs.discount_amount,
    fs.tax_amount,
    fs.total_amount,
    (fs.unit_price - p.unit_cost) * fs.quantity_sold AS gross_margin,
    fs.payment_method
FROM fact_sales fs
JOIN dim_date d      ON d.date_key = fs.date_key
JOIN dim_customer c  ON c.customer_key = fs.customer_key
JOIN dim_product p   ON p.product_key = fs.product_key
JOIN dim_store s     ON s.store_key = fs.store_key
JOIN dim_employee e  ON e.employee_key = fs.employee_key;

COMMENT ON VIEW vw_sales_detail IS
    'Denormalized sales grain (one row per sale line item) with every dimension attribute pre-joined.';

-- ============================================================================
-- vw_returns_detail
-- ============================================================================
CREATE OR REPLACE VIEW vw_returns_detail AS
SELECT
    fr.return_key,
    fr.return_id,
    d.full_date                AS return_date,
    d.year,
    d.month_num,
    d.month_name,
    fr.original_sales_key,
    c.customer_key,
    c.customer_id,
    c.first_name || ' ' || c.last_name AS customer_name,
    p.product_key,
    p.product_id,
    p.product_name,
    p.category,
    s.store_key,
    s.store_name,
    s.region,
    e.employee_key,
    e.first_name || ' ' || e.last_name AS employee_name,
    fr.quantity_returned,
    fr.refund_amount,
    fr.return_reason
FROM fact_returns fr
JOIN dim_date d      ON d.date_key = fr.date_key
JOIN dim_customer c  ON c.customer_key = fr.customer_key
JOIN dim_product p   ON p.product_key = fr.product_key
JOIN dim_store s     ON s.store_key = fr.store_key
JOIN dim_employee e  ON e.employee_key = fr.employee_key;

COMMENT ON VIEW vw_returns_detail IS 'Denormalized returns grain, mirroring vw_sales_detail.';

-- ============================================================================
-- vw_inventory_detail
-- ============================================================================
CREATE OR REPLACE VIEW vw_inventory_detail AS
SELECT
    fi.inventory_key,
    d.full_date                AS snapshot_date,
    p.product_key,
    p.product_id,
    p.product_name,
    p.category,
    s.store_key,
    s.store_name,
    s.region,
    sup.supplier_key,
    sup.supplier_name,
    sup.lead_time_days,
    fi.quantity_on_hand,
    fi.quantity_on_order,
    fi.reorder_level,
    fi.unit_cost,
    fi.stock_value,
    (fi.quantity_on_hand < fi.reorder_level) AS is_below_reorder_level
FROM fact_inventory fi
JOIN dim_date d      ON d.date_key = fi.date_key
JOIN dim_product p   ON p.product_key = fi.product_key
JOIN dim_store s     ON s.store_key = fi.store_key
JOIN dim_supplier sup ON sup.supplier_key = fi.supplier_key;

COMMENT ON VIEW vw_inventory_detail IS 'Denormalized inventory snapshot grain.';

-- ============================================================================
-- vw_daily_sales_summary — one row per calendar day. Cheap enough (single
-- GROUP BY over fact_sales) to stay a plain view rather than materialized.
-- ============================================================================
CREATE OR REPLACE VIEW vw_daily_sales_summary AS
SELECT
    d.full_date,
    d.year,
    d.month_num,
    d.day_name,
    d.is_weekend,
    COUNT(DISTINCT fs.sale_id)   AS order_count,
    SUM(fs.quantity_sold)        AS units_sold,
    SUM(fs.total_amount)         AS revenue,
    ROUND(AVG(fs.total_amount), 2) AS avg_line_value
FROM fact_sales fs
JOIN dim_date d ON d.date_key = fs.date_key
GROUP BY d.full_date, d.year, d.month_num, d.day_name, d.is_weekend;

COMMENT ON VIEW vw_daily_sales_summary IS 'One row per day: orders, units, revenue. Backing view for trend queries.';

-- ============================================================================
-- vw_employee_hierarchy — full org chart with depth and root-manager path,
-- built on a recursive CTE (see queries/08_ctes_and_recursive.sql for the
-- standalone, more heavily-commented version of this same technique).
-- ============================================================================
CREATE OR REPLACE VIEW vw_employee_hierarchy AS
WITH RECURSIVE org_chart AS (
    -- Anchor: employees with no manager (top of the org).
    SELECT
        employee_key,
        employee_id,
        first_name || ' ' || last_name AS employee_name,
        job_title,
        manager_employee_key,
        1 AS depth,
        ARRAY[employee_key] AS path,
        (first_name || ' ' || last_name)::TEXT AS management_chain
    FROM dim_employee
    WHERE manager_employee_key IS NULL AND is_active

    UNION ALL

    -- Recursive step: each employee whose manager is already in org_chart.
    SELECT
        e.employee_key,
        e.employee_id,
        e.first_name || ' ' || e.last_name,
        e.job_title,
        e.manager_employee_key,
        oc.depth + 1,
        oc.path || e.employee_key,
        oc.management_chain || ' > ' || (e.first_name || ' ' || e.last_name)
    FROM dim_employee e
    JOIN org_chart oc ON e.manager_employee_key = oc.employee_key
    WHERE e.is_active
      AND NOT e.employee_key = ANY(oc.path)  -- guards against a cyclic manager graph
)
SELECT employee_key, employee_id, employee_name, job_title, manager_employee_key, depth, management_chain
FROM org_chart;

COMMENT ON VIEW vw_employee_hierarchy IS
    'Full org chart via recursive CTE: depth and full management_chain from the top down for every employee.';
