-- RetailIQ Analytics — Product Analysis (Q17-Q23)

SET search_path TO retailiq;

-- Q17: Product margin analysis (price vs cost vs realized margin).
SELECT product_id, product_name, category, unit_price, unit_cost,
       ROUND(unit_price - unit_cost, 2) AS unit_margin,
       ROUND(100.0 * (unit_price - unit_cost) / NULLIF(unit_price, 0), 1) AS margin_pct
FROM dim_product
WHERE is_active
ORDER BY margin_pct DESC;

-- Q18: Top 10 products by margin % actually realized (accounts for discounts given).
SELECT product_name, category,
       SUM(gross_margin) AS total_margin,
       SUM(total_amount) AS revenue,
       ROUND(100.0 * SUM(gross_margin) / NULLIF(SUM(total_amount), 0), 1) AS realized_margin_pct
FROM vw_sales_detail
GROUP BY product_name, category
ORDER BY realized_margin_pct DESC
LIMIT 10;

-- Q19: Category performance summary.
SELECT category,
       COUNT(DISTINCT product_id)  AS product_count,
       SUM(units_sold)             AS units_sold,
       SUM(revenue)                AS revenue,
       SUM(gross_margin)           AS margin
FROM mv_product_performance
GROUP BY category
ORDER BY revenue DESC;

-- Q20: Products that have never sold a single unit (LEFT JOIN + IS NULL).
SELECT p.product_id, p.product_name, p.category, p.created_at
FROM dim_product p
LEFT JOIN fact_sales fs ON fs.product_key = p.product_key
WHERE fs.sales_key IS NULL AND p.is_active;

-- Q21: Product sales rank within its own category (window functions: RANK, DENSE_RANK).
SELECT product_name, category, revenue,
       RANK()       OVER (PARTITION BY category ORDER BY revenue DESC) AS rank_in_category,
       DENSE_RANK() OVER (PARTITION BY category ORDER BY revenue DESC) AS dense_rank_in_category
FROM mv_product_performance
WHERE revenue > 0
ORDER BY category, rank_in_category;

-- Q22: Slow-moving inventory — high stock, low sales velocity.
SELECT
    inv.product_id, inv.product_name, inv.store_name,
    inv.quantity_on_hand,
    COALESCE(sales.units_sold_30d, 0) AS units_sold_recently
FROM vw_inventory_detail inv
LEFT JOIN (
    SELECT product_key, store_key, SUM(quantity_sold) AS units_sold_30d
    FROM fact_sales fs
    JOIN dim_date d ON d.date_key = fs.date_key
    WHERE d.full_date >= CURRENT_DATE - INTERVAL '30 days'
    GROUP BY product_key, store_key
) sales ON sales.product_key = inv.product_key AND sales.store_key = inv.store_key
WHERE inv.quantity_on_hand > 30
ORDER BY units_sold_recently ASC, inv.quantity_on_hand DESC;

-- Q23: Price change history and how many times each product's price moved
-- (uses product_price_audit, written by trg_dim_product_price_change).
SELECT p.product_id, p.product_name,
       COUNT(*) AS price_change_count,
       MIN(a.old_price) AS lowest_recorded_price,
       MAX(a.new_price) AS highest_recorded_price
FROM product_price_audit a
JOIN dim_product p ON p.product_key = a.product_key
GROUP BY p.product_id, p.product_name
ORDER BY price_change_count DESC;
