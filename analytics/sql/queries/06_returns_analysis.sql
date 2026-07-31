-- RetailIQ Analytics — Returns Analysis (Q36-Q41)

SET search_path TO retailiq;

-- Q36: Return rate by product (from mv_product_performance).
SELECT product_name, category, units_sold, units_returned, return_rate_pct
FROM mv_product_performance
WHERE units_sold > 0
ORDER BY return_rate_pct DESC;

-- Q37: Return rate by store.
SELECT
    s.store_name,
    COALESCE(SUM(fs.quantity_sold), 0)     AS units_sold,
    COALESCE(ret.units_returned, 0)         AS units_returned,
    ROUND(100.0 * COALESCE(ret.units_returned, 0) / NULLIF(SUM(fs.quantity_sold), 0), 2) AS return_rate_pct
FROM dim_store s
LEFT JOIN fact_sales fs ON fs.store_key = s.store_key
LEFT JOIN (
    SELECT store_key, SUM(quantity_returned) AS units_returned
    FROM fact_returns
    GROUP BY store_key
) ret ON ret.store_key = s.store_key
GROUP BY s.store_name, ret.units_returned
ORDER BY return_rate_pct DESC NULLS LAST;

-- Q38: Top return reasons.
SELECT return_reason,
       COUNT(*)               AS return_count,
       SUM(quantity_returned) AS units_returned,
       SUM(refund_amount)     AS total_refunded
FROM vw_returns_detail
GROUP BY return_reason
ORDER BY return_count DESC;

-- Q39: Financial impact of returns by month.
SELECT year, month_name,
       COUNT(*)           AS return_count,
       SUM(refund_amount) AS total_refunded
FROM vw_returns_detail
GROUP BY year, month_num, month_name
ORDER BY year, month_num;

-- Q40: Employees who've processed the most returns (by original sale's employee).
SELECT employee_name,
       COUNT(*)               AS returns_processed,
       SUM(refund_amount)     AS total_refunded
FROM vw_returns_detail
GROUP BY employee_name
ORDER BY returns_processed DESC;

-- Q41: Customers with an unusually high personal return rate (potential
-- quality/fraud flag) — their own units returned vs their own units bought.
SELECT
    c.customer_id, c.first_name || ' ' || c.last_name AS customer_name,
    COALESCE(bought.units, 0)   AS units_bought,
    COALESCE(returned.units, 0) AS units_returned,
    ROUND(100.0 * COALESCE(returned.units, 0) / NULLIF(bought.units, 0), 1) AS personal_return_rate_pct
FROM dim_customer c
LEFT JOIN (
    SELECT customer_key, SUM(quantity_sold) AS units FROM fact_sales GROUP BY customer_key
) bought ON bought.customer_key = c.customer_key
LEFT JOIN (
    SELECT customer_key, SUM(quantity_returned) AS units FROM fact_returns GROUP BY customer_key
) returned ON returned.customer_key = c.customer_key
WHERE c.is_current AND bought.units IS NOT NULL
ORDER BY personal_return_rate_pct DESC NULLS LAST;
