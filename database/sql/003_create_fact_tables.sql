-- RetailIQ Data Warehouse — fact tables
--
-- Naming conventions:
--   fact_<name>  table prefix for facts
--   All dimension references use the *_key surrogate columns, never the
--   natural *_id columns — that's the entire point of surrogate keys.

SET search_path TO retailiq;

-- ============================================================================
-- fact_sales
-- Grain: one row per line item within a sales transaction (transaction-grain
-- fact table — the classic, highest-detail fact table pattern). A single
-- POS transaction (sale_id) produces one row per distinct product purchased
-- (sale_line_number).
-- ============================================================================
CREATE TABLE IF NOT EXISTS fact_sales (
    sales_key         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sale_id           VARCHAR(30)    NOT NULL,   -- POS transaction/receipt id
    sale_line_number  SMALLINT       NOT NULL DEFAULT 1,
    date_key          INTEGER        NOT NULL REFERENCES dim_date (date_key) ON DELETE RESTRICT,
    customer_key      INTEGER        NOT NULL REFERENCES dim_customer (customer_key) ON DELETE RESTRICT,
    product_key       INTEGER        NOT NULL REFERENCES dim_product (product_key) ON DELETE RESTRICT,
    store_key         INTEGER        NOT NULL REFERENCES dim_store (store_key) ON DELETE RESTRICT,
    employee_key      INTEGER        NOT NULL REFERENCES dim_employee (employee_key) ON DELETE RESTRICT,
    quantity_sold     INTEGER        NOT NULL CHECK (quantity_sold > 0),
    unit_price        NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    discount_amount   NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    tax_amount        NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    total_amount      NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0),
    payment_method    VARCHAR(20)    NOT NULL
                          CHECK (payment_method IN ('CASH', 'CARD', 'UPI', 'WALLET', 'NET_BANKING')),
    created_at        TIMESTAMPTZ    NOT NULL DEFAULT now(),
    CONSTRAINT ux_fact_sales_line UNIQUE (sale_id, sale_line_number)
);

-- ============================================================================
-- fact_inventory
-- Grain: one row per (product, store, day) — a periodic snapshot fact table.
-- Unlike fact_sales, inventory level is a *state*, not an *event*: it can't
-- be derived by summing rows, only by reading the latest snapshot per key.
-- This is a deliberate contrast to fact_sales for teaching purposes: most
-- warehouses need both transaction-grain and snapshot-grain fact tables.
-- ============================================================================
CREATE TABLE IF NOT EXISTS fact_inventory (
    inventory_key      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    date_key           INTEGER        NOT NULL REFERENCES dim_date (date_key) ON DELETE RESTRICT,
    product_key        INTEGER        NOT NULL REFERENCES dim_product (product_key) ON DELETE RESTRICT,
    store_key          INTEGER        NOT NULL REFERENCES dim_store (store_key) ON DELETE RESTRICT,
    supplier_key       INTEGER        NOT NULL REFERENCES dim_supplier (supplier_key) ON DELETE RESTRICT,
    quantity_on_hand   INTEGER        NOT NULL CHECK (quantity_on_hand >= 0),
    quantity_on_order  INTEGER        NOT NULL DEFAULT 0 CHECK (quantity_on_order >= 0),
    reorder_level      INTEGER        NOT NULL DEFAULT 0 CHECK (reorder_level >= 0),
    unit_cost          NUMERIC(10, 2) NOT NULL CHECK (unit_cost >= 0),
    stock_value        NUMERIC(14, 2) NOT NULL CHECK (stock_value >= 0),
    created_at         TIMESTAMPTZ    NOT NULL DEFAULT now(),
    -- Enforces the snapshot grain: exactly one row per product/store/day.
    CONSTRAINT ux_fact_inventory_grain UNIQUE (date_key, product_key, store_key)
);

-- ============================================================================
-- fact_returns
-- Grain: one row per returned line item. References fact_sales directly
-- (a fact-to-fact reference) because a return is intrinsically tied to one
-- original sale — this is the standard pattern for "reversal" fact tables.
-- ============================================================================
CREATE TABLE IF NOT EXISTS fact_returns (
    return_key          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    return_id          VARCHAR(30)    NOT NULL UNIQUE,
    date_key           INTEGER        NOT NULL REFERENCES dim_date (date_key) ON DELETE RESTRICT,
    original_sales_key BIGINT         NOT NULL REFERENCES fact_sales (sales_key) ON DELETE RESTRICT,
    customer_key       INTEGER        NOT NULL REFERENCES dim_customer (customer_key) ON DELETE RESTRICT,
    product_key        INTEGER        NOT NULL REFERENCES dim_product (product_key) ON DELETE RESTRICT,
    store_key          INTEGER        NOT NULL REFERENCES dim_store (store_key) ON DELETE RESTRICT,
    employee_key       INTEGER        NOT NULL REFERENCES dim_employee (employee_key) ON DELETE RESTRICT,
    quantity_returned  INTEGER        NOT NULL CHECK (quantity_returned > 0),
    refund_amount      NUMERIC(12, 2) NOT NULL CHECK (refund_amount >= 0),
    return_reason      VARCHAR(30)    NOT NULL
                            CHECK (return_reason IN
                               ('DEFECTIVE', 'WRONG_ITEM', 'SIZE_ISSUE', 'CHANGED_MIND',
                                'DAMAGED_IN_TRANSIT', 'OTHER')),
    created_at         TIMESTAMPTZ    NOT NULL DEFAULT now()
);
