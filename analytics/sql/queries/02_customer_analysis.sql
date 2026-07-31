-- RetailIQ Analytics — Customer Analysis (Q9-Q16)

SET search_path TO retailiq;

-- Q9: Top 10 customers by lifetime spend.
SELECT customer_id, customer_name, loyalty_tier,
       COUNT(DISTINCT sale_id) AS orders,
       SUM(total_amount)       AS lifetime_spend
FROM vw_sales_detail
GROUP BY customer_id, customer_name, loyalty_tier
ORDER BY lifetime_spend DESC
LIMIT 10;

-- Q10: Revenue contribution by loyalty tier.
SELECT loyalty_tier,
       COUNT(DISTINCT customer_id) AS customers,
       SUM(total_amount)           AS revenue,
       ROUND(100.0 * SUM(total_amount) / SUM(SUM(total_amount)) OVER (), 2) AS pct_of_revenue
FROM vw_sales_detail
GROUP BY loyalty_tier
ORDER BY revenue DESC;

-- Q11: New vs returning customers per month (a customer is "new" the month
-- of their first-ever order — computed with a window function, not a join).
WITH first_order AS (
    SELECT customer_id, MIN(sale_date) AS first_order_date
    FROM vw_sales_detail
    GROUP BY customer_id
)
SELECT
    d.year, d.month_num, d.month_name,
    COUNT(DISTINCT fo.customer_id) FILTER (
        WHERE date_trunc('month', fo.first_order_date) = date_trunc('month', d.full_date)
    ) AS new_customers,
    COUNT(DISTINCT s.customer_id) FILTER (
        WHERE date_trunc('month', fo.first_order_date) < date_trunc('month', d.full_date)
    ) AS returning_customers
FROM vw_sales_detail s
JOIN dim_date d ON d.full_date = s.sale_date
JOIN first_order fo ON fo.customer_id = s.customer_id
GROUP BY d.year, d.month_num, d.month_name
ORDER BY d.year, d.month_num;

-- Q12: Purchase frequency distribution (how many customers ordered N times?).
WITH order_counts AS (
    SELECT customer_id, COUNT(DISTINCT sale_id) AS orders
    FROM vw_sales_detail
    GROUP BY customer_id
)
SELECT orders AS order_count, COUNT(*) AS customers
FROM order_counts
GROUP BY orders
ORDER BY orders;

-- Q13: RFM segment counts (built on mv_customer_rfm — see 002_materialized_views.sql).
SELECT
    recency_score, frequency_score, monetary_score,
    COUNT(*) AS customers
FROM mv_customer_rfm
GROUP BY recency_score, frequency_score, monetary_score
ORDER BY monetary_score DESC, frequency_score DESC, recency_score DESC;

-- Q14: Customers with no purchase in the last 90 days (churn risk).
SELECT customer_id, customer_name, last_order_date, recency_days
FROM mv_customer_rfm
WHERE recency_days > 90
ORDER BY recency_days DESC;

-- Q15: Average days between consecutive purchases per customer (window function: LAG).
WITH order_dates AS (
    SELECT customer_id, sale_id, sale_date,
           LAG(sale_date) OVER (PARTITION BY customer_id ORDER BY sale_date) AS prev_sale_date
    FROM (SELECT DISTINCT customer_id, sale_id, sale_date FROM vw_sales_detail) unique_orders
)
SELECT customer_id,
       ROUND(AVG(sale_date - prev_sale_date), 1) AS avg_days_between_orders
FROM order_dates
WHERE prev_sale_date IS NOT NULL
GROUP BY customer_id
ORDER BY avg_days_between_orders;

-- Q16: Cohort analysis — customers grouped by registration month, and how
-- much of that cohort has placed at least one order.
SELECT
    date_trunc('month', c.registration_date)::DATE AS cohort_month,
    COUNT(DISTINCT c.customer_id) AS cohort_size,
    COUNT(DISTINCT s.customer_id) AS customers_with_orders,
    ROUND(100.0 * COUNT(DISTINCT s.customer_id) / COUNT(DISTINCT c.customer_id), 1) AS activation_rate_pct
FROM dim_customer c
LEFT JOIN vw_sales_detail s ON s.customer_id = c.customer_id
WHERE c.is_current
GROUP BY date_trunc('month', c.registration_date)
ORDER BY cohort_month;
