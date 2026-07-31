-- RetailIQ Analytics — Inventory Analysis (Q30-Q35)

SET search_path TO retailiq;

-- Q30: Current stock valuation by store (from mv_daily_inventory_valuation).
SELECT store_name, region, snapshot_date, total_units_on_hand, total_stock_value
FROM mv_daily_inventory_valuation
ORDER BY snapshot_date DESC, total_stock_value DESC;

-- Q31: Live low-stock report (matches the partial index in
-- 005_index_optimization.sql, and what trg_fact_inventory_low_stock alerts on).
SELECT store_name, product_name, quantity_on_hand, reorder_level,
       (reorder_level - quantity_on_hand) AS units_short
FROM vw_inventory_detail
WHERE is_below_reorder_level
ORDER BY units_short DESC;

-- Q32: Alert history — everything trg_fact_inventory_low_stock has raised.
SELECT p.product_name, s.store_name, a.quantity_on_hand, a.reorder_level, a.raised_at
FROM low_stock_alert a
JOIN dim_product p ON p.product_key = a.product_key
JOIN dim_store s    ON s.store_key = a.store_key
ORDER BY a.raised_at DESC;

-- Q33: Inventory turnover estimate (units sold in the last 30 days / units currently on hand).
SELECT
    inv.product_name, inv.store_name,
    inv.quantity_on_hand,
    COALESCE(sales.units_sold_30d, 0) AS units_sold_30d,
    ROUND(COALESCE(sales.units_sold_30d, 0)::NUMERIC / NULLIF(inv.quantity_on_hand, 0), 2) AS turnover_ratio
FROM vw_inventory_detail inv
LEFT JOIN (
    SELECT product_key, store_key, SUM(quantity_sold) AS units_sold_30d
    FROM fact_sales fs
    JOIN dim_date d ON d.date_key = fs.date_key
    WHERE d.full_date >= CURRENT_DATE - INTERVAL '30 days'
    GROUP BY product_key, store_key
) sales ON sales.product_key = inv.product_key AND sales.store_key = inv.store_key
ORDER BY turnover_ratio DESC NULLS LAST;

-- Q34: Supplier lead time vs current stockout risk (long lead time + already below reorder = high risk).
SELECT sup.supplier_name, sup.lead_time_days,
       COUNT(*) FILTER (WHERE inv.is_below_reorder_level) AS products_below_reorder,
       COUNT(*)                                            AS products_supplied
FROM vw_inventory_detail inv
JOIN dim_supplier sup ON sup.supplier_key = inv.supplier_key
GROUP BY sup.supplier_name, sup.lead_time_days
ORDER BY products_below_reorder DESC, sup.lead_time_days DESC;

-- Q35: Total inventory value by category.
SELECT p.category,
       SUM(fi.quantity_on_hand) AS units_on_hand,
       SUM(fi.stock_value)      AS stock_value
FROM fact_inventory fi
JOIN dim_product p ON p.product_key = fi.product_key
GROUP BY p.category
ORDER BY stock_value DESC;
