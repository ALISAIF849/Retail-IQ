-- RetailIQ Analytics — Executive KPIs (Q53-Q57)
-- Single-page summary metrics — the kind of numbers that open an executive
-- dashboard (Sprint 5's Executive Dashboard sits directly on these).

SET search_path TO retailiq;

-- Q53: Headline KPIs — one row, the whole business at a glance.
SELECT
    COUNT(DISTINCT sale_id)              AS total_orders,
    COUNT(DISTINCT customer_id)          AS total_customers,
    SUM(total_amount)                    AS total_revenue,
    ROUND(SUM(total_amount) / NULLIF(COUNT(DISTINCT sale_id), 0), 2) AS avg_order_value,
    SUM(gross_margin)                    AS total_gross_margin,
    ROUND(100.0 * SUM(gross_margin) / NULLIF(SUM(total_amount), 0), 1) AS gross_margin_pct
FROM vw_sales_detail;

-- Q54: Year-over-year revenue comparison (returns NULL prior-year columns
-- gracefully once more than one year of data exists).
WITH yearly AS (
    SELECT year, SUM(total_amount) AS revenue
    FROM vw_sales_detail
    GROUP BY year
)
SELECT year, revenue,
       LAG(revenue) OVER (ORDER BY year) AS prior_year_revenue,
       ROUND(
           100.0 * (revenue - LAG(revenue) OVER (ORDER BY year))
           / NULLIF(LAG(revenue) OVER (ORDER BY year), 0),
           1
       ) AS yoy_growth_pct
FROM yearly
ORDER BY year;

-- Q55: Overall return rate (units returned / units sold) — a single
-- company-wide quality signal.
SELECT
    (SELECT SUM(quantity_sold) FROM fact_sales)     AS units_sold,
    (SELECT SUM(quantity_returned) FROM fact_returns) AS units_returned,
    ROUND(
        100.0 * (SELECT SUM(quantity_returned) FROM fact_returns)
        / NULLIF((SELECT SUM(quantity_sold) FROM fact_sales), 0),
        2
    ) AS overall_return_rate_pct;

-- Q56: Quarterly KPI trend.
SELECT year, quarter,
       COUNT(DISTINCT sale_id) AS orders,
       SUM(total_amount)       AS revenue,
       SUM(gross_margin)       AS gross_margin
FROM vw_sales_detail
GROUP BY year, quarter
ORDER BY year, quarter;

-- Q57: Current inventory position, company-wide (total value at risk / tied up in stock).
SELECT
    SUM(total_stock_value)                                AS total_inventory_value,
    SUM(products_below_reorder)                            AS products_below_reorder,
    (SELECT COUNT(*) FROM dim_product WHERE is_active)     AS active_sku_count
FROM mv_daily_inventory_valuation;
