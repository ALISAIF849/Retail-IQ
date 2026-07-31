-- RetailIQ Analytics — Store Analysis (Q24-Q29)

SET search_path TO retailiq;

-- Q24: Store performance ranking by revenue.
SELECT store_name, region,
       COUNT(DISTINCT sale_id) AS orders,
       SUM(total_amount)       AS revenue,
       RANK() OVER (ORDER BY SUM(total_amount) DESC) AS revenue_rank
FROM vw_sales_detail
GROUP BY store_name, region;

-- Q25: Revenue per employee, by store (a basic productivity metric).
SELECT store_name, employee_name,
       COUNT(DISTINCT sale_id) AS orders_handled,
       SUM(total_amount)       AS revenue_generated
FROM vw_sales_detail
GROUP BY store_name, employee_name
ORDER BY store_name, revenue_generated DESC;

-- Q26: Store monthly sales trend (from mv_monthly_sales_by_store).
SELECT store_name, year, month_name, revenue,
       LAG(revenue) OVER (PARTITION BY store_key ORDER BY year, month_num) AS prev_month_revenue
FROM mv_monthly_sales_by_store
ORDER BY store_name, year, month_num;

-- Q27: Regional performance comparison.
SELECT region,
       COUNT(DISTINCT store_key)   AS store_count,
       SUM(revenue)                AS revenue,
       ROUND(AVG(revenue), 2)      AS avg_revenue_per_store
FROM mv_monthly_sales_by_store
GROUP BY region
ORDER BY revenue DESC;

-- Q28: Each store's contribution % to total company revenue (window function: ratio-to-report).
SELECT store_name,
       SUM(total_amount) AS revenue,
       ROUND(100.0 * SUM(total_amount) / SUM(SUM(total_amount)) OVER (), 2) AS pct_of_company_revenue
FROM vw_sales_detail
GROUP BY store_name
ORDER BY revenue DESC;

-- Q29: Online vs physical store comparison.
SELECT
    CASE WHEN store_type = 'ONLINE' THEN 'Online' ELSE 'Physical' END AS channel,
    COUNT(DISTINCT sale_id)        AS orders,
    SUM(total_amount)              AS revenue,
    ROUND(AVG(total_amount), 2)    AS avg_order_value
FROM vw_sales_detail
GROUP BY CASE WHEN store_type = 'ONLINE' THEN 'Online' ELSE 'Physical' END;
