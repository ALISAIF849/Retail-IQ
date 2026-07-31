-- RetailIQ Analytics Layer — triggers
--
-- Used sparingly, and only for rules a CHECK constraint can't express:
-- maintaining a derived column (updated_at), recording a change (price
-- audit), or writing a new row in response to one (low-stock alert). A
-- CHECK constraint validates a single row in isolation; a trigger is for
-- when the rule needs to look elsewhere or take an action.

SET search_path TO retailiq;

-- ============================================================================
-- fn_set_updated_at / trg_*_set_updated_at — auto-maintain updated_at on
-- UPDATE. Applied only to dim_customer and dim_product, the two dimension
-- tables that actually have an updated_at column (dim_store/dim_supplier/
-- dim_employee don't — see database/sql/002_create_dim_tables.sql).
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_set_updated_at() RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_dim_customer_set_updated_at ON dim_customer;
CREATE TRIGGER trg_dim_customer_set_updated_at
    BEFORE UPDATE ON dim_customer
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();

DROP TRIGGER IF EXISTS trg_dim_product_set_updated_at ON dim_product;
CREATE TRIGGER trg_dim_product_set_updated_at
    BEFORE UPDATE ON dim_product
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();

COMMENT ON FUNCTION fn_set_updated_at IS 'Sets NEW.updated_at = now() on any UPDATE. Attached to dim_customer, dim_product.';

-- ============================================================================
-- trg_dim_product_price_change — logs every unit_price change to
-- product_price_audit. AFTER UPDATE (not BEFORE) because it only records
-- history; it never needs to modify the row being written.
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_log_product_price_change() RETURNS TRIGGER AS $$
BEGIN
    IF NEW.unit_price IS DISTINCT FROM OLD.unit_price THEN
        INSERT INTO product_price_audit (product_key, old_price, new_price)
        VALUES (NEW.product_key, OLD.unit_price, NEW.unit_price);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_dim_product_price_change ON dim_product;
CREATE TRIGGER trg_dim_product_price_change
    AFTER UPDATE ON dim_product
    FOR EACH ROW EXECUTE FUNCTION fn_log_product_price_change();

COMMENT ON FUNCTION fn_log_product_price_change IS
    'Writes a product_price_audit row whenever unit_price actually changes (IS DISTINCT FROM guards against no-op updates).';

-- ============================================================================
-- trg_fact_inventory_low_stock — raises a low_stock_alert row whenever an
-- inserted/updated inventory snapshot is below its reorder_level. A CHECK
-- constraint can't do this: it would need to compare two columns AND write
-- to a different table, neither of which a CHECK is allowed to do.
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_raise_low_stock_alert() RETURNS TRIGGER AS $$
BEGIN
    IF NEW.quantity_on_hand < NEW.reorder_level THEN
        INSERT INTO low_stock_alert (inventory_key, product_key, store_key, quantity_on_hand, reorder_level)
        VALUES (NEW.inventory_key, NEW.product_key, NEW.store_key, NEW.quantity_on_hand, NEW.reorder_level);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_fact_inventory_low_stock ON fact_inventory;
CREATE TRIGGER trg_fact_inventory_low_stock
    AFTER INSERT OR UPDATE ON fact_inventory
    FOR EACH ROW EXECUTE FUNCTION fn_raise_low_stock_alert();

COMMENT ON FUNCTION fn_raise_low_stock_alert IS
    'Writes a low_stock_alert row whenever a fact_inventory snapshot is below its reorder_level.';
