-- RetailIQ Analytics Layer — functions and procedures
--
-- FUNCTIONS return a value and compose inside SELECT (read-only, used like
-- any other expression). PROCEDURES perform an action with side effects and
-- run via CALL, with their own transaction control (COMMIT is legal inside
-- a procedure body, never inside a function). Every write in this file is a
-- procedure; every reusable calculation is a function — not interchangeable.

SET search_path TO retailiq;

-- ============================================================================
-- fn_calculate_order_total — the exact total_amount formula used by the ETL
-- pipeline (etl/transformers.py::transform_sale). Defined once, here, so any
-- ad-hoc SQL that needs to recompute or verify a total_amount uses the same
-- formula the warehouse itself does, instead of a second hand-written copy.
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_calculate_order_total(
    p_unit_price NUMERIC,
    p_quantity INTEGER,
    p_discount NUMERIC,
    p_tax NUMERIC
) RETURNS NUMERIC AS $$
BEGIN
    RETURN ROUND(p_unit_price * p_quantity - p_discount + p_tax, 2);
END;
$$ LANGUAGE plpgsql IMMUTABLE;

COMMENT ON FUNCTION fn_calculate_order_total IS
    'total_amount = unit_price * quantity - discount + tax. Matches etl/transformers.py exactly.';

-- ============================================================================
-- fn_customer_summary — one customer's lifetime purchasing summary. Used
-- directly by queries/02_customer_analysis.sql and, later, the API layer
-- (Sprint 7) as a single reusable "customer 360" building block.
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_customer_summary(p_customer_id VARCHAR)
RETURNS TABLE (
    customer_id VARCHAR,
    customer_name TEXT,
    loyalty_tier VARCHAR,
    total_orders BIGINT,
    total_spent NUMERIC,
    avg_order_value NUMERIC,
    first_order_date DATE,
    last_order_date DATE,
    favorite_category VARCHAR
) AS $$
BEGIN
    RETURN QUERY
    WITH orders AS (
        SELECT
            c.customer_id,
            c.first_name || ' ' || c.last_name AS customer_name,
            c.loyalty_tier,
            fs.sale_id,
            fs.total_amount,
            d.full_date,
            p.category
        FROM dim_customer c
        JOIN fact_sales fs ON fs.customer_key = c.customer_key
        JOIN dim_date d    ON d.date_key = fs.date_key
        JOIN dim_product p ON p.product_key = fs.product_key
        WHERE c.customer_id = p_customer_id AND c.is_current
    ),
    category_rank AS (
        SELECT category, COUNT(*) AS n,
               ROW_NUMBER() OVER (ORDER BY COUNT(*) DESC) AS rn
        FROM orders
        GROUP BY category
    )
    SELECT
        o.customer_id,
        MAX(o.customer_name),
        MAX(o.loyalty_tier),
        COUNT(DISTINCT o.sale_id),
        SUM(o.total_amount),
        ROUND(AVG(o.total_amount), 2),
        MIN(o.full_date),
        MAX(o.full_date),
        (SELECT category FROM category_rank WHERE rn = 1)
    FROM orders o
    GROUP BY o.customer_id;
END;
$$ LANGUAGE plpgsql STABLE;

COMMENT ON FUNCTION fn_customer_summary IS
    'Lifetime purchasing summary for one customer_id: orders, spend, AOV, date range, favorite category.';

-- ============================================================================
-- fn_store_kpis — revenue/orders/AOV for one store within a date range.
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_store_kpis(
    p_store_id VARCHAR,
    p_start_date DATE,
    p_end_date DATE
) RETURNS TABLE (
    store_id VARCHAR,
    store_name VARCHAR,
    order_count BIGINT,
    units_sold BIGINT,
    revenue NUMERIC,
    avg_order_value NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        s.store_id,
        s.store_name,
        COUNT(DISTINCT fs.sale_id),
        SUM(fs.quantity_sold),
        SUM(fs.total_amount),
        ROUND(SUM(fs.total_amount) / NULLIF(COUNT(DISTINCT fs.sale_id), 0), 2)
    FROM dim_store s
    JOIN fact_sales fs ON fs.store_key = s.store_key
    JOIN dim_date d    ON d.date_key = fs.date_key
    WHERE s.store_id = p_store_id
      AND d.full_date BETWEEN p_start_date AND p_end_date
    GROUP BY s.store_id, s.store_name;
END;
$$ LANGUAGE plpgsql STABLE;

COMMENT ON FUNCTION fn_store_kpis IS 'Order count, units, revenue, AOV for one store over a date range.';

-- ============================================================================
-- sp_refresh_all_materialized_views — refreshes every MV in this layer,
-- CONCURRENTLY (no read lock — see 002_materialized_views.sql for why every
-- MV has the required unique index), timing and logging each to
-- mv_refresh_log. A future Sprint 10/11 cron job calls this on a schedule;
-- for now it's invoked manually: CALL sp_refresh_all_materialized_views();
-- ============================================================================
CREATE OR REPLACE PROCEDURE sp_refresh_all_materialized_views()
LANGUAGE plpgsql AS $$
DECLARE
    v_view_name TEXT;
    v_start TIMESTAMPTZ;
BEGIN
    FOREACH v_view_name IN ARRAY ARRAY[
        'mv_monthly_sales_by_store', 'mv_product_performance',
        'mv_customer_rfm', 'mv_daily_inventory_valuation'
    ]
    LOOP
        v_start := clock_timestamp();
        BEGIN
            EXECUTE format('REFRESH MATERIALIZED VIEW CONCURRENTLY %I', v_view_name);
            INSERT INTO mv_refresh_log (view_name, refreshed_at, duration_ms, status)
            VALUES (v_view_name, v_start, EXTRACT(MILLISECONDS FROM clock_timestamp() - v_start)::INT, 'SUCCESS');
        EXCEPTION WHEN OTHERS THEN
            INSERT INTO mv_refresh_log (view_name, refreshed_at, duration_ms, status)
            VALUES (v_view_name, v_start, EXTRACT(MILLISECONDS FROM clock_timestamp() - v_start)::INT, 'FAILED');
            RAISE WARNING 'Refresh failed for %: %', v_view_name, SQLERRM;
        END;
        COMMIT;  -- each MV refresh is its own transaction; one failure doesn't roll back the others
    END LOOP;
END;
$$;

COMMENT ON PROCEDURE sp_refresh_all_materialized_views IS
    'Refreshes every materialized view CONCURRENTLY, logging each to mv_refresh_log. One failure does not block the rest.';

-- ============================================================================
-- sp_apply_product_price_change — a business operation, not a raw UPDATE:
-- validates the change (rejects an implausible >50% single-step swing) and
-- lets trg_dim_product_price_change (004_triggers.sql) handle audit logging.
-- ============================================================================
CREATE OR REPLACE PROCEDURE sp_apply_product_price_change(
    p_product_id VARCHAR,
    p_new_price NUMERIC
)
LANGUAGE plpgsql AS $$
DECLARE
    v_old_price NUMERIC;
BEGIN
    SELECT unit_price INTO v_old_price FROM dim_product WHERE product_id = p_product_id;

    IF v_old_price IS NULL THEN
        RAISE EXCEPTION 'No product found with product_id = %', p_product_id;
    END IF;

    IF ABS(p_new_price - v_old_price) / v_old_price > 0.5 THEN
        RAISE EXCEPTION 'Price change from % to % exceeds 50%% in a single step — use a phased change instead',
            v_old_price, p_new_price;
    END IF;

    UPDATE dim_product
    SET unit_price = p_new_price, updated_at = now()
    WHERE product_id = p_product_id;

    COMMIT;
END;
$$;

COMMENT ON PROCEDURE sp_apply_product_price_change IS
    'Validated price update (rejects >50% single-step swings). Triggers the price audit log on change.';

-- ============================================================================
-- sp_close_store — closing a store is a multi-table operation (the store
-- itself, and every employee still assigned to it) that must succeed or
-- fail together — the reason this is one procedure and not two UPDATE
-- statements run separately from application code.
-- ============================================================================
CREATE OR REPLACE PROCEDURE sp_close_store(
    p_store_id VARCHAR,
    p_close_date DATE
)
LANGUAGE plpgsql AS $$
DECLARE
    v_store_key INTEGER;
BEGIN
    SELECT store_key INTO v_store_key FROM dim_store WHERE store_id = p_store_id;

    IF v_store_key IS NULL THEN
        RAISE EXCEPTION 'No store found with store_id = %', p_store_id;
    END IF;

    UPDATE dim_store
    SET is_active = FALSE, close_date = p_close_date
    WHERE store_key = v_store_key;

    UPDATE dim_employee
    SET is_active = FALSE, termination_date = p_close_date
    WHERE store_key = v_store_key AND is_active;

    COMMIT;
END;
$$;

COMMENT ON PROCEDURE sp_close_store IS
    'Closes a store and deactivates every employee still assigned to it, as a single atomic operation.';
