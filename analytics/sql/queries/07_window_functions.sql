-- RetailIQ Analytics — Window Function Showcase (Q42-Q47)
--
-- Every technique here already appears embedded in the business queries
-- above; this file isolates each one with a minimal example so the pattern
-- itself is easy to find and reuse.

SET search_path TO retailiq;

-- Q42: ROW_NUMBER vs RANK vs DENSE_RANK — the classic interview comparison.
-- ROW_NUMBER: always unique, arbitrary tiebreak. RANK: ties share a rank,
-- next rank skips (1,1,3). DENSE_RANK: ties share a rank, next rank doesn't
-- skip (1,1,2).
SELECT product_name, revenue,
       ROW_NUMBER() OVER (ORDER BY revenue DESC) AS row_num,
       RANK()       OVER (ORDER BY revenue DESC) AS rnk,
       DENSE_RANK() OVER (ORDER BY revenue DESC) AS dense_rnk
FROM mv_product_performance
ORDER BY revenue DESC;

-- Q43: LAG/LEAD — compare each month to the previous and next month.
WITH monthly AS (
    SELECT year, month_num, month_name, SUM(total_amount) AS revenue
    FROM vw_sales_detail
    GROUP BY year, month_num, month_name
)
SELECT year, month_name, revenue,
       LAG(revenue)  OVER (ORDER BY year, month_num) AS prev_month,
       LEAD(revenue) OVER (ORDER BY year, month_num) AS next_month
FROM monthly
ORDER BY year, month_num;

-- Q44: Running total and 3-month moving average — two different frame clauses.
WITH monthly AS (
    SELECT year, month_num, month_name, SUM(total_amount) AS revenue
    FROM vw_sales_detail
    GROUP BY year, month_num, month_name
)
SELECT year, month_name, revenue,
       SUM(revenue) OVER (ORDER BY year, month_num
                           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_total,
       ROUND(AVG(revenue) OVER (ORDER BY year, month_num
                           ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS moving_avg_3mo
FROM monthly
ORDER BY year, month_num;

-- Q45: NTILE — quartile customers by lifetime spend (4 equal-sized buckets).
SELECT customer_name, monetary,
       NTILE(4) OVER (ORDER BY monetary DESC) AS spend_quartile
FROM mv_customer_rfm
ORDER BY monetary DESC;

-- Q46: FIRST_VALUE/LAST_VALUE — each customer's first and most recent
-- order value, alongside every individual order (no self-join required).
SELECT customer_id, sale_id, sale_date, total_amount,
       FIRST_VALUE(total_amount) OVER w AS first_order_value,
       LAST_VALUE(total_amount)  OVER w AS latest_order_value
FROM vw_sales_detail
WINDOW w AS (
    PARTITION BY customer_id ORDER BY sale_date
    ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
)
ORDER BY customer_id, sale_date;

-- Q47: PERCENT_RANK/CUME_DIST — where does each order sit in the overall
-- distribution of order values? (0 = smallest, 1 = largest / cumulative %.)
SELECT sale_id, total_amount,
       ROUND(PERCENT_RANK() OVER (ORDER BY total_amount)::NUMERIC, 3) AS percent_rank,
       ROUND(CUME_DIST()    OVER (ORDER BY total_amount)::NUMERIC, 3) AS cumulative_dist
FROM vw_sales_detail
ORDER BY total_amount;
