-- RetailIQ Analytics — CTEs and Recursive CTEs (Q48-Q52)

SET search_path TO retailiq;

-- Q48: Multi-step CTE — break "top category per region" into readable
-- stages instead of one deeply nested subquery.
WITH regional_category_sales AS (
    SELECT region, category, SUM(total_amount) AS revenue
    FROM vw_sales_detail
    GROUP BY region, category
),
ranked AS (
    SELECT region, category, revenue,
           ROW_NUMBER() OVER (PARTITION BY region ORDER BY revenue DESC) AS rn
    FROM regional_category_sales
)
SELECT region, category, revenue
FROM ranked
WHERE rn = 1
ORDER BY revenue DESC;

-- Q49: Recursive CTE — full employee org chart with depth and management
-- chain. (This is the standalone version of what vw_employee_hierarchy
-- wraps — see 001_views.sql for the reusable form.)
WITH RECURSIVE org_chart AS (
    SELECT employee_key, employee_id,
           first_name || ' ' || last_name AS employee_name,
           manager_employee_key, 1 AS depth
    FROM dim_employee
    WHERE manager_employee_key IS NULL AND is_active

    UNION ALL

    SELECT e.employee_key, e.employee_id,
           e.first_name || ' ' || e.last_name,
           e.manager_employee_key, oc.depth + 1
    FROM dim_employee e
    JOIN org_chart oc ON e.manager_employee_key = oc.employee_key
    WHERE e.is_active
)
SELECT * FROM org_chart ORDER BY depth, employee_id;

-- Q50: Recursive CTE, parameterized — every employee reporting up to a
-- specific manager, directly or transitively (e.g. "everyone under the
-- regional manager"). Change the anchor's WHERE clause to re-target.
WITH RECURSIVE subordinates AS (
    SELECT employee_key, employee_id,
           first_name || ' ' || last_name AS employee_name, 0 AS levels_below
    FROM dim_employee
    WHERE employee_id = 'EMP-101'  -- the manager to start from

    UNION ALL

    SELECT e.employee_key, e.employee_id,
           e.first_name || ' ' || e.last_name, s.levels_below + 1
    FROM dim_employee e
    JOIN subordinates s ON e.manager_employee_key = s.employee_key
)
SELECT employee_id, employee_name, levels_below
FROM subordinates
WHERE levels_below > 0  -- exclude the root manager itself
ORDER BY levels_below, employee_id;

-- Q51: CTE for a "top-N per group" pattern — best-selling product per store.
WITH product_sales_by_store AS (
    SELECT store_name, product_name, SUM(total_amount) AS revenue,
           ROW_NUMBER() OVER (PARTITION BY store_name ORDER BY SUM(total_amount) DESC) AS rn
    FROM vw_sales_detail
    GROUP BY store_name, product_name
)
SELECT store_name, product_name, revenue
FROM product_sales_by_store
WHERE rn = 1
ORDER BY store_name;

-- Q52: Recursive CTE to generate a calendar spine (independent of dim_date)
-- — the general-purpose technique behind how dim_date itself could have
-- been built, useful any time you need a gapless date/number series inline.
WITH RECURSIVE date_spine AS (
    SELECT DATE '2025-01-01' AS d
    UNION ALL
    SELECT d + 1 FROM date_spine WHERE d < DATE '2025-01-31'
)
SELECT d AS calendar_date,
       COALESCE(SUM(vs.total_amount), 0) AS revenue
FROM date_spine ds
LEFT JOIN vw_sales_detail vs ON vs.sale_date = ds.d
GROUP BY ds.d
ORDER BY ds.d;
