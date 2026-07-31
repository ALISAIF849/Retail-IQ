-- RetailIQ Data Warehouse — schema creation
-- Dedicated schema (not `public`) so warehouse objects are namespaced and
-- permissions can later be scoped to a single schema without touching
-- anything else on the server.

CREATE SCHEMA IF NOT EXISTS retailiq;

COMMENT ON SCHEMA retailiq IS
    'RetailIQ analytical data warehouse: star schema (dimension + fact tables). '
    'Populated by the ETL pipeline (Sprint 3); read by analytics, BI, ML, and the API layer.';
