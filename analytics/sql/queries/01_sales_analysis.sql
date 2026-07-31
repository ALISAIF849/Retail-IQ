-- RetailIQ Analytics — Sales Analysis (Q1-Q8)
-- All queries read from vw_sales_detail, not fact_sales directly (see 001_views.sql).

SET search_path TO retailiq;

-- Q1: Total revenue, orders, and units by month.
SELECT year, month_name, month_num,
       COUNT(DISTINCT sale_id) AS order_count,
       SUM(quantity_sold)      AS units_sold,
       SUM(total_amount)       AS revenue
FROM vw_sales_detail
GROUP BY year, month_name, month_num
ORDER BY year, month_num;

-- Q2: Top 10 products by revenue.
SELECT product_name, category,
       SUM(quantity_sold) AS units_sold,
       SUM(total_amount)  AS revenue
FROM vw_sales_detail
GROUP BY product_name, category
ORDER BY revenue DESC
LIMIT 10;

-- Q3: Revenue by store and region.
SELECT region, store_name,
       COUNT(DISTINCT sale_id) AS order_count,
       SUM(total_amount)       AS revenue
FROM vw_sales_detail
GROUP BY region, store_name
ORDER BY revenue DESC;

-- Q4: Revenue share by payment method.
SELECT payment_method,
       COUNT(DISTINCT sale_id) AS order_count,
       SUM(total_amount)       AS revenue,
       ROUND(100.0 * SUM(total_amount) / SUM(SUM(total_amount)) OVER (), 2) AS pct_of_total_revenue
FROM vw_sales_detail
GROUP BY payment_method
ORDER BY revenue DESC;

-- Q5: Day-of-week sales pattern (is weekend traffic actually higher?).
SELECT day_name, is_weekend,
       COUNT(DISTINCT sale_id) AS order_count,
       ROUND(AVG(total_amount), 2) AS avg_order_value
FROM vw_sales_detail
GROUP BY day_name, is_weekend
ORDER BY order_count DESC;

-- Q6: Month-over-month revenue growth % (window function: LAG).
WITH monthly AS (
    SELECT year, month_num, month_name, SUM(total_amount) AS revenue
    FROM vw_sales_detail
    GROUP BY year, month_num, month_name
)
SELECT year, month_name, revenue,
       LAG(revenue) OVER (ORDER BY year, month_num) AS prev_month_revenue,
       ROUND(
           100.0 * (revenue - LAG(revenue) OVER (ORDER BY year, month_num))
           / NULLIF(LAG(revenue) OVER (ORDER BY year, month_num), 0),
           2
       ) AS mom_growth_pct
FROM monthly
ORDER BY year, month_num;

-- Q7: Running (cumulative) revenue total across the year (window function: SUM OVER).
SELECT sale_date,
       SUM(total_amount) OVER (ORDER BY sale_date) AS cumulative_revenue
FROM (
    SELECT sale_date, SUM(total_amount) AS total_amount
    FROM vw_sales_detail
    GROUP BY sale_date
) daily
ORDER BY sale_date;

-- Q8: Average order value trend by month.
SELECT year, month_name,
       ROUND(SUM(total_amount) / NULLIF(COUNT(DISTINCT sale_id), 0), 2) AS avg_order_value
FROM vw_sales_detail
GROUP BY year, month_num, month_name
ORDER BY year, month_num;
