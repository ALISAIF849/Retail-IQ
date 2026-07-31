-- Runs the full RetailIQ warehouse build in order. Intended for psql:
--   psql -h localhost -p 5433 -U retailiq -d retailiq -f database/run_all.sql
-- Paths are relative to the psql invocation's working directory (repo root).

\i database/sql/001_create_schema.sql
\i database/sql/002_create_dim_tables.sql
\i database/sql/003_create_fact_tables.sql
\i database/sql/004_create_indexes.sql
\i database/sql/005_table_comments.sql
\i database/sql/006_create_etl_control.sql
\i database/sql/007_create_api_users.sql
\i database/seeds/001_seed_dimensions.sql
\i database/seeds/002_seed_facts.sql
