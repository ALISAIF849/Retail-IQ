-- RetailIQ Data Warehouse — dimension tables
--
-- Naming conventions used throughout:
--   dim_<name>          table prefix for dimensions
--   <name>_key           surrogate primary key (warehouse-generated, meaningless integer)
--   <name>_id             natural/business key from the source system (unique, not the PK)
--   is_<flag>             boolean columns
--   created_at/updated_at audit timestamps (timestamptz — never naive timestamps)

SET search_path TO retailiq;

-- ============================================================================
-- dim_date
-- Grain: one row per calendar day. Populated once via a generator script
-- (see seeds/001_seed_dimensions.sql), never via the ETL pipeline.
-- date_key is a deterministic surrogate (YYYYMMDD as integer) rather than an
-- IDENTITY column — this is a deliberate exception to the surrogate-key rule
-- below, because a predictable date key lets ETL and analytics code compute
-- it directly (e.g. from a timestamp) without a dimension lookup.
-- ============================================================================
CREATE TABLE IF NOT EXISTS dim_date (
    date_key        INTEGER      PRIMARY KEY,                 -- YYYYMMDD, e.g. 20250615
    full_date       DATE         NOT NULL UNIQUE,
    day_of_month    SMALLINT     NOT NULL,
    day_name        VARCHAR(10)  NOT NULL,
    day_of_week_iso SMALLINT     NOT NULL CHECK (day_of_week_iso BETWEEN 1 AND 7), -- 1=Mon..7=Sun
    day_of_year     SMALLINT     NOT NULL,
    week_of_year    SMALLINT     NOT NULL,
    month_num       SMALLINT     NOT NULL CHECK (month_num BETWEEN 1 AND 12),
    month_name      VARCHAR(10)  NOT NULL,
    quarter         SMALLINT     NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    year            SMALLINT     NOT NULL,
    is_weekend      BOOLEAN      NOT NULL,
    is_holiday      BOOLEAN      NOT NULL DEFAULT FALSE,
    fiscal_year     SMALLINT     NOT NULL,   -- Indian retail fiscal year: Apr(Y)–Mar(Y+1), named Y
    fiscal_quarter  SMALLINT     NOT NULL CHECK (fiscal_quarter BETWEEN 1 AND 4)
);

-- ============================================================================
-- dim_customer
-- Grain: one row per customer *version*. Implements Slowly Changing
-- Dimension Type 2 — customer_id (natural key) can appear on multiple rows,
-- one per historical version; only one row per customer has is_current = TRUE.
-- ============================================================================
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key      INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id       VARCHAR(20)   NOT NULL,                 -- source-system natural key
    first_name        VARCHAR(50)   NOT NULL,
    last_name         VARCHAR(50)   NOT NULL,
    email             VARCHAR(100),
    phone             VARCHAR(20),
    gender            VARCHAR(10)   CHECK (gender IN ('MALE', 'FEMALE', 'OTHER', 'UNDISCLOSED')),
    birth_date        DATE,
    loyalty_tier      VARCHAR(20)   NOT NULL DEFAULT 'STANDARD'
                          CHECK (loyalty_tier IN ('STANDARD', 'SILVER', 'GOLD', 'PLATINUM')),
    address_line1     VARCHAR(150),
    city              VARCHAR(50),
    state             VARCHAR(50),
    postal_code       VARCHAR(20),
    country           VARCHAR(50)   NOT NULL DEFAULT 'India',
    registration_date DATE          NOT NULL,
    -- SCD Type 2 tracking columns
    effective_date    DATE          NOT NULL DEFAULT CURRENT_DATE,
    expiry_date       DATE,
    is_current        BOOLEAN       NOT NULL DEFAULT TRUE,
    is_active         BOOLEAN       NOT NULL DEFAULT TRUE,
    created_at        TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ   NOT NULL DEFAULT now(),
    -- >= not >: these columns are DATE-grain (not TIMESTAMPTZ), so a second
    -- change to the same customer on the same calendar day is legitimate
    -- and must be allowed to expire a row on its own effective_date. Found
    -- via live SCD2 testing in Sprint 3 (etl/loader.py's load_customer_scd2)
    -- — a same-day update raised this constraint with the original `>`.
    CONSTRAINT chk_dim_customer_expiry CHECK (expiry_date IS NULL OR expiry_date >= effective_date)
);

-- Only one "current" version per natural customer key — enforced with a
-- partial unique index rather than a plain UNIQUE constraint on customer_id,
-- because customer_id legitimately repeats across historical (non-current) rows.
CREATE UNIQUE INDEX IF NOT EXISTS ux_dim_customer_current
    ON dim_customer (customer_id)
    WHERE is_current;

-- ============================================================================
-- dim_product
-- Grain: one row per product (Type 1 — overwritten on change; no history).
-- ============================================================================
CREATE TABLE IF NOT EXISTS dim_product (
    product_key   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id    VARCHAR(20)   NOT NULL UNIQUE,
    sku           VARCHAR(30)   NOT NULL UNIQUE,
    product_name  VARCHAR(150)  NOT NULL,
    category      VARCHAR(50)   NOT NULL,
    subcategory   VARCHAR(50),
    brand         VARCHAR(50),
    unit_price    NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    unit_cost     NUMERIC(10, 2) NOT NULL CHECK (unit_cost >= 0),
    size          VARCHAR(20),
    color         VARCHAR(20),
    is_active     BOOLEAN       NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ   NOT NULL DEFAULT now()
);

-- ============================================================================
-- dim_store
-- Grain: one row per physical or online store.
-- ============================================================================
CREATE TABLE IF NOT EXISTS dim_store (
    store_key      INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    store_id       VARCHAR(20)   NOT NULL UNIQUE,
    store_name     VARCHAR(100)  NOT NULL,
    store_type     VARCHAR(30)   NOT NULL
                       CHECK (store_type IN ('FLAGSHIP', 'STANDARD', 'OUTLET', 'ONLINE')),
    address_line1  VARCHAR(150),
    city           VARCHAR(50)   NOT NULL,
    state          VARCHAR(50)   NOT NULL,
    postal_code    VARCHAR(20),
    country        VARCHAR(50)   NOT NULL DEFAULT 'India',
    region         VARCHAR(50)   NOT NULL,
    open_date      DATE          NOT NULL,
    close_date     DATE,
    is_active      BOOLEAN       NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT chk_dim_store_close CHECK (close_date IS NULL OR close_date >= open_date)
);

-- ============================================================================
-- dim_supplier
-- Grain: one row per supplier.
-- ============================================================================
CREATE TABLE IF NOT EXISTS dim_supplier (
    supplier_key    INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    supplier_id     VARCHAR(20)   NOT NULL UNIQUE,
    supplier_name   VARCHAR(100)  NOT NULL,
    contact_name    VARCHAR(100),
    email           VARCHAR(100),
    phone           VARCHAR(20),
    address_line1   VARCHAR(150),
    city            VARCHAR(50),
    state           VARCHAR(50),
    country         VARCHAR(50)   NOT NULL DEFAULT 'India',
    lead_time_days  SMALLINT      CHECK (lead_time_days >= 0),
    is_active       BOOLEAN       NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT now()
);

-- ============================================================================
-- dim_employee
-- Grain: one row per employee. Self-referencing FK models the reporting
-- hierarchy (manager_employee_key); FK to dim_store models home-store
-- assignment. Both are nullable/ON DELETE-safe because org structure changes.
-- ============================================================================
CREATE TABLE IF NOT EXISTS dim_employee (
    employee_key         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id          VARCHAR(20)   NOT NULL UNIQUE,
    first_name           VARCHAR(50)   NOT NULL,
    last_name            VARCHAR(50)   NOT NULL,
    email                VARCHAR(100),
    phone                VARCHAR(20),
    job_title            VARCHAR(50)   NOT NULL,
    department           VARCHAR(50)   NOT NULL,
    store_key            INTEGER       REFERENCES dim_store (store_key) ON DELETE RESTRICT,
    manager_employee_key INTEGER       REFERENCES dim_employee (employee_key) ON DELETE SET NULL,
    hire_date            DATE          NOT NULL,
    termination_date     DATE,
    is_active            BOOLEAN       NOT NULL DEFAULT TRUE,
    created_at           TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT chk_dim_employee_termination
        CHECK (termination_date IS NULL OR termination_date >= hire_date)
);
