-- RetailIQ Analytics Layer — supporting infrastructure tables
--
-- Not dimensions or facts (Sprint 2) and not ETL control state (Sprint 3) —
-- these exist purely to back this sprint's triggers and refresh procedures.

SET search_path TO retailiq;

-- Written by trg_dim_product_price_change (004_triggers.sql) whenever
-- dim_product.unit_price changes. An AFTER UPDATE trigger, not a CHECK
-- constraint, because the rule being enforced is "record what changed,"
-- not "reject a bad value."
CREATE TABLE IF NOT EXISTS product_price_audit (
    audit_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_key   INTEGER        NOT NULL REFERENCES dim_product (product_key),
    old_price     NUMERIC(10, 2) NOT NULL,
    new_price     NUMERIC(10, 2) NOT NULL,
    changed_at    TIMESTAMPTZ    NOT NULL DEFAULT now()
);

COMMENT ON TABLE product_price_audit IS
    'Append-only log of dim_product.unit_price changes, written by trg_dim_product_price_change.';

-- Written by trg_fact_inventory_low_stock (004_triggers.sql) whenever a
-- fact_inventory row is inserted/updated with quantity_on_hand below
-- reorder_level. Queried by queries/05_inventory_analysis.sql.
CREATE TABLE IF NOT EXISTS low_stock_alert (
    alert_id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inventory_key     BIGINT       NOT NULL REFERENCES fact_inventory (inventory_key),
    product_key       INTEGER      NOT NULL REFERENCES dim_product (product_key),
    store_key         INTEGER      NOT NULL REFERENCES dim_store (store_key),
    quantity_on_hand  INTEGER      NOT NULL,
    reorder_level     INTEGER      NOT NULL,
    raised_at         TIMESTAMPTZ  NOT NULL DEFAULT now()
);

COMMENT ON TABLE low_stock_alert IS
    'Alerts raised by trg_fact_inventory_low_stock when stock falls below reorder_level.';

-- Written by sp_refresh_all_materialized_views (003_functions_and_procedures.sql).
-- Lets a caller (or a future Sprint 10 cron job) check "how stale is the
-- analytics layer right now" without re-running the refresh.
CREATE TABLE IF NOT EXISTS mv_refresh_log (
    refresh_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    view_name       VARCHAR(100) NOT NULL,
    refreshed_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    duration_ms     INTEGER      NOT NULL,
    status          VARCHAR(20)  NOT NULL CHECK (status IN ('SUCCESS', 'FAILED'))
);

COMMENT ON TABLE mv_refresh_log IS
    'History of materialized view refreshes, written by sp_refresh_all_materialized_views.';
