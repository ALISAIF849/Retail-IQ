-- RetailIQ Analytics Layer — materialized views
--
-- Reserved for aggregations expensive enough (multi-way joins across the
-- full fact history) that recomputing them on every dashboard load would be
-- wasteful, and where a few minutes/hours of staleness is acceptable — the
-- opposite tradeoff from 001_views.sql's plain views. Refreshed by
-- sp_refresh_all_materialized_views() (003_functions_and_procedures.sql).
--
-- Every materialized view here gets a UNIQUE index on its natural grain —
-- REQUIRED for REFRESH MATERIALIZED VIEW CONCURRENTLY, which refreshes
-- without holding a lock that blocks concurrent reads. Without it, refreshing
-- a materialized view blocks every query trying to read it at the same time.

SET search_path TO retailiq;

-- ============================================================================
-- mv_monthly_sales_by_store — revenue/units/orders per store per month.
-- Backs store-performance and trend dashboards.
-- ============================================================================
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_monthly_sales_by_store AS
SELECT
    s.store_key,
    s.store_id,
    s.store_name,
    s.region,
    d.year,
    d.month_num,
    d.month_name,
    COUNT(DISTINCT fs.sale_id)    AS order_count,
    SUM(fs.quantity_sold)         AS units_sold,
    SUM(fs.total_amount)          AS revenue,
    SUM((fs.unit_price - p.unit_cost) * fs.quantity_sold) AS gross_margin
FROM fact_sales fs
JOIN dim_date d    ON d.date_key = fs.date_key
JOIN dim_store s   ON s.store_key = fs.store_key
JOIN dim_product p ON p.product_key = fs.product_key
GROUP BY s.store_key, s.store_id, s.store_name, s.region, d.year, d.month_num, d.month_name;

CREATE UNIQUE INDEX IF NOT EXISTS ux_mv_monthly_sales_by_store
    ON mv_monthly_sales_by_store (store_key, year, month_num);

COMMENT ON MATERIALIZED VIEW mv_monthly_sales_by_store IS
    'Monthly revenue/units/margin per store. Refreshed by sp_refresh_all_materialized_views.';

-- ============================================================================
-- mv_product_performance — lifetime sales + returns per product.
-- ============================================================================
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_product_performance AS
SELECT
    p.product_key,
    p.product_id,
    p.product_name,
    p.category,
    p.subcategory,
    p.brand,
    p.unit_price,
    p.unit_cost,
    COALESCE(sales.units_sold, 0)          AS units_sold,
    COALESCE(sales.revenue, 0)             AS revenue,
    COALESCE(sales.gross_margin, 0)        AS gross_margin,
    COALESCE(returns.units_returned, 0)    AS units_returned,
    COALESCE(returns.refund_total, 0)      AS refund_total,
    CASE WHEN COALESCE(sales.units_sold, 0) = 0 THEN 0
         ELSE ROUND(100.0 * COALESCE(returns.units_returned, 0) / sales.units_sold, 2)
    END AS return_rate_pct
FROM dim_product p
LEFT JOIN (
    SELECT fs.product_key,
           SUM(fs.quantity_sold) AS units_sold,
           SUM(fs.total_amount) AS revenue,
           SUM((fs.unit_price - dp.unit_cost) * fs.quantity_sold) AS gross_margin
    FROM fact_sales fs
    JOIN dim_product dp ON dp.product_key = fs.product_key
    GROUP BY fs.product_key
) sales ON sales.product_key = p.product_key
LEFT JOIN (
    SELECT product_key,
           SUM(quantity_returned) AS units_returned,
           SUM(refund_amount) AS refund_total
    FROM fact_returns
    GROUP BY product_key
) returns ON returns.product_key = p.product_key;

CREATE UNIQUE INDEX IF NOT EXISTS ux_mv_product_performance ON mv_product_performance (product_key);

COMMENT ON MATERIALIZED VIEW mv_product_performance IS
    'Lifetime sales, returns, and margin per product. Refreshed by sp_refresh_all_materialized_views.';

-- ============================================================================
-- mv_customer_rfm — Recency / Frequency / Monetary base metrics + 1-5 scores
-- via NTILE. Feeds customer segmentation queries here and reused directly by
-- Sprint 6's churn/segmentation models (RFM is a standard feature set for
-- both) — computed once, in one place, instead of twice.
-- ============================================================================
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_customer_rfm AS
WITH customer_orders AS (
    SELECT
        c.customer_key,
        c.customer_id,
        c.first_name || ' ' || c.last_name AS customer_name,
        c.loyalty_tier,
        MAX(d.full_date)                       AS last_order_date,
        COUNT(DISTINCT fs.sale_id)             AS frequency,
        SUM(fs.total_amount)                   AS monetary
    FROM dim_customer c
    JOIN fact_sales fs ON fs.customer_key = c.customer_key
    JOIN dim_date d    ON d.date_key = fs.date_key
    WHERE c.is_current
    GROUP BY c.customer_key, c.customer_id, c.first_name, c.last_name, c.loyalty_tier
)
SELECT
    customer_key,
    customer_id,
    customer_name,
    loyalty_tier,
    last_order_date,
    (CURRENT_DATE - last_order_date)           AS recency_days,
    frequency,
    monetary,
    -- NTILE(5): 5 = most recent/frequent/valuable, 1 = least. Recency is
    -- inverted (fewer days since last order = better = higher score).
    NTILE(5) OVER (ORDER BY (CURRENT_DATE - last_order_date) DESC) AS recency_score,
    NTILE(5) OVER (ORDER BY frequency ASC)     AS frequency_score,
    NTILE(5) OVER (ORDER BY monetary ASC)      AS monetary_score
FROM customer_orders;

CREATE UNIQUE INDEX IF NOT EXISTS ux_mv_customer_rfm ON mv_customer_rfm (customer_key);

COMMENT ON MATERIALIZED VIEW mv_customer_rfm IS
    'RFM base metrics + 1-5 NTILE scores per customer. Reused by Sprint 6 churn/segmentation models.';

-- ============================================================================
-- mv_daily_inventory_valuation — total stock value per store per snapshot
-- day. The underlying fact_inventory join (product+store+date) is cheap per
-- row, but summing it across every store/day combo repeatedly for a
-- dashboard is exactly the kind of thing worth precomputing.
-- ============================================================================
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_daily_inventory_valuation AS
SELECT
    s.store_key,
    s.store_name,
    s.region,
    d.full_date AS snapshot_date,
    SUM(fi.quantity_on_hand)  AS total_units_on_hand,
    SUM(fi.stock_value)       AS total_stock_value,
    COUNT(*) FILTER (WHERE fi.quantity_on_hand < fi.reorder_level) AS products_below_reorder
FROM fact_inventory fi
JOIN dim_store s ON s.store_key = fi.store_key
JOIN dim_date d  ON d.date_key = fi.date_key
GROUP BY s.store_key, s.store_name, s.region, d.full_date;

CREATE UNIQUE INDEX IF NOT EXISTS ux_mv_daily_inventory_valuation
    ON mv_daily_inventory_valuation (store_key, snapshot_date);

COMMENT ON MATERIALIZED VIEW mv_daily_inventory_valuation IS
    'Total stock value and low-stock product count per store per snapshot day.';
