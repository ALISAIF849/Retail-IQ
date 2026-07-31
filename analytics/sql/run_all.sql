-- Builds the full RetailIQ analytics layer in order. Run after
-- database/run_all.sql and the ETL pipeline (there needs to be fact data
-- for the materialized views to aggregate). Intended for psql:
--   psql -h localhost -p 5433 -U retailiq -d retailiq -f analytics/sql/run_all.sql
-- Paths are relative to the psql invocation's working directory (repo root).

\i analytics/sql/000_support_tables.sql
\i analytics/sql/001_views.sql
\i analytics/sql/002_materialized_views.sql
\i analytics/sql/003_functions_and_procedures.sql
\i analytics/sql/004_triggers.sql
\i analytics/sql/005_index_optimization.sql
