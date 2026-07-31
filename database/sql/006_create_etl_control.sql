-- RetailIQ Data Warehouse — ETL control table
--
-- Not a dimension or fact table — operational metadata the ETL pipeline
-- (Sprint 3) uses to support incremental loading: one row per entity,
-- tracking the watermark (max source updated_at) through which data has
-- been successfully loaded.

SET search_path TO retailiq;

CREATE TABLE IF NOT EXISTS etl_load_watermark (
    entity_name      VARCHAR(50)  PRIMARY KEY,
    last_loaded_at   TIMESTAMPTZ  NOT NULL,
    last_run_status  VARCHAR(20)  NOT NULL CHECK (last_run_status IN ('SUCCESS', 'FAILED', 'PARTIAL')),
    rows_loaded      INTEGER      NOT NULL DEFAULT 0,
    rows_quarantined INTEGER      NOT NULL DEFAULT 0,
    updated_at       TIMESTAMPTZ  NOT NULL DEFAULT now()
);

COMMENT ON TABLE etl_load_watermark IS
    'ETL operational control table (Sprint 3). One row per pipeline entity. '
    'last_loaded_at is the incremental-extraction watermark: each run only pulls '
    'source rows with updated_at > last_loaded_at from the previous successful run.';
