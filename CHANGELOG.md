# Changelog

All notable changes to RetailIQ are recorded here, one entry per sprint. Format loosely follows [Keep a Changelog](https://keepachangelog.com/); this project doesn't yet cut version-numbered releases (see [`docs/RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md)), so entries are grouped by sprint instead.

## Unreleased — Power BI project validated end to end, AI model fix

Everything below was found by actually running the stack and opening the model in Power BI Desktop (2.160), not by reading the files.

**Power BI (`dashboard/`)**

- Added `dashboard/semantic_model/RetailIQ.pbip` and `RetailIQ.Report/`: the semantic model is now an openable Power BI Project with a four-page report (Executive, Sales, Customers, Inventory & Returns) loading live from the warehouse on `localhost:5433`. Headline numbers match the Next.js dashboard and the API ($447.59K revenue, 226 orders, 46.2% gross margin).
- **Real bug found:** the TMDL files used `//` comments, which TMDL does not allow — the model could not be parsed at all. Removed.
- **Real bug found:** the `PGServer` / `PGDatabase` parameters referenced a `Parameters` query group that was never declared in `model.tmdl`.
- **Real bug found:** `dim_employee -> dim_store` made the `fact_sales -> dim_store` filter path ambiguous ("Issues were found" on open). That relationship is now inactive; store filtering goes through the direct fact-to-store relationships.
- **Real bug found:** every Power Query source navigated schema and table in two steps (`Source{[Schema=...]}` then `{[Name=...]}`), which fails with "The key matched more than one row" — the PostgreSQL connector's navigator needs `[Schema=..., Item=...]` in one lookup. Fixed in all ten queries and in `power_query/source_queries.pq`.
- **Real bug found:** the PostgreSQL connector does not list materialized views, so `mv_customer_rfm` could not be reached through the navigator. It now loads via `Value.NativeQuery` (one-time approval prompt in Desktop).
- **Real bug found:** `Total Stock On Hand`, `Total Stock Value`, and `Products Below Reorder` summed every daily inventory snapshot, overstating stock roughly 80x ($63.96M shown vs. about $772K at the latest snapshot). All three are now pinned to the latest snapshot in the filter context (`fact_inventory.tmdl`, `dax/measures_library.dax`).
- `dim_date` is now marked as a date table in the model itself (`dataCategory: Time`, `Date` as key) instead of relying on a manual UI step; the one-to-one `mv_customer_rfm <-> dim_customer` relationship is explicitly bidirectional.
- On save, Power BI Desktop rewrote the TMDL in its own canonical form, converted the report to the PBIR folder format, and added its auto date/time tables (`LocalDateTable_*`, `DateTableTemplate_*`) — that accounts for most of the diff size.
- `dashboard/SETUP.md` gained a validated quick-start section; `.gitignore` now excludes Power BI's per-user `.pbi/` cache folders.
- Not built yet from the dashboard specs: drill-through, bookmarks, report-page tooltips, conditional formatting, and the Supplier and Finance pages. Prior-year comparisons are omitted because the sample data covers 2025 only.

**CI (had never passed on `main`)**

- **Real bug found:** on a clean database the ETL step crashed with `duplicate key value violates unique constraint "dim_product_sku_key"`. The seed file defined the 20 products as `PRD-001..020` while `etl/data/raw/products.csv` defines the same SKUs as `PRD-101..120`, so the ETL's upsert-on-`product_id` tried to insert a second row per SKU. Seed IDs are now `PRD-101..120`, so the ETL updates the seeded rows instead. Local dev databases never showed this because their seed rows had been renamed by hand.
- **Real bug found:** `tests/test_settings.py` asserted on defaults without clearing the environment, so the variables CI exports for the whole job (`LOG_LEVEL`, `SECRET_KEY`, `POSTGRES_*`) failed two tests there that pass locally. An autouse fixture now clears them per test.
- Verified by replaying the CI sequence (schema, ETL, analytics, pytest) against a fresh scratch database.

**API**

- Opening the bare deployment URL (e.g. the repo's website link) returned `{"detail": "Not Found"}` because nothing was routed at `/`. `GET /` now redirects to `/docs`.

**AI assistant**

- **Real bug found:** every `/api/v1/assistant/ask` request returned `502` — Groq no longer serves `llama-3.3-70b-versatile` ("model does not exist or you do not have access to it"). Default `ai_model` switched to `openai/gpt-oss-120b` (`configs/settings.py`, `.env.example`, `tests/test_settings.py`, `README.md`); override with `AI_MODEL` as before. Verified live with three questions returning SQL, results, and insights.

**Frontend**

- Fixed an ESLint failure (`react/no-unescaped-entities`) in `frontend/components/AskAI.tsx`; `npm run lint` and `next build` pass.
- Known issue, not fixed: `next dev` (Turbopack) crashed in a hot-reload loop on this Windows machine ("Next.js package not found"), leaving the page loading forever. The production build (`npm run build && npx next start`) works.

## Unreleased — AI assistant HTTP endpoint

- Added `POST /api/v1/assistant/ask` (`api/routers/assistant.py`, `api/schemas/assistant.py`): wraps Sprint 8's `RetailIQAssistant` over HTTP — a plain-English question in, generated SQL + result + insight out. Nothing in `ai/` itself changed; the router is the only new code.
- **Stateless by design** — each request gets a fresh `RetailIQAssistant` (empty conversation memory), unlike `ai/cli.py`'s REPL. A session-backed version is a real future feature, not implemented here.
- **`ai/`'s import is lazy** (`try/except ImportError` in the router) so Sprint 9's lean Docker image — which never installed `ai/`'s dependencies — keeps working unchanged; the endpoint just returns `501` there instead of crashing the app. Vercel's `pyproject.toml` now includes `groq`/`langchain-core`/`faiss-cpu`/`scikit-learn` so it serves the endpoint fully.
- `.vercelignore` updated: `ai/` and `analytics/` (the retrieval corpus) now ship to Vercel; `ml/`, `database/`, and the separately-deployed `frontend/` remain excluded.
- Live-verified against real Groq + the Neon-backed deployment, not just locally.

## Sprint 11 — Dashboard UI

- Added `frontend/`: a Next.js (App Router, TypeScript, Tailwind v4) dashboard over the API — KPI cards, a monthly revenue trend chart, revenue-by-category, store performance, and a top-products table. All data is real, fetched server-side from the FastAPI backend; no mock data.
- Added three new backend endpoints to support it: `GET /api/v1/reports/revenue-by-category`, `/monthly-trend`, `/revenue-by-store` (`api/routers/reports.py`, `api/services/report_service.py`, `api/repositories/report_repository.py`, `api/schemas/report.py`), plus tests.
- Added CORS middleware to `api/main.py` (`configs/settings.py`'s `cors_allowed_origins`) so the dashboard — deployed as a separate Vercel project — can call the API cross-origin.
- **Real bug found:** `dim_date.month_name` is a fixed-width `CHAR` column, so the monthly-trend endpoint was returning values like `"January  "` (trailing padding). Fixed with `TRIM()` in the query rather than pushing that DDL detail onto every API consumer.
- `frontend/` deploys as its own Vercel project (same repo, "Root Directory" = `frontend`) pointed at the API via `NEXT_PUBLIC_API_URL` — see `frontend/README.md`.

## Unreleased — Vercel deployment support

- Added `vercel.json`, `.vercelignore`, and `.python-version` (3.12 — Vercel's minimum supported version; the project targets 3.10 locally but is 3.12-compatible) so the existing `api/` FastAPI app deploys as a Vercel Function with no restructuring.
- Added `DATABASE_URL` (+ `POSTGRES_SSLMODE`) support to `configs/settings.py` for managed Postgres providers (Neon, Supabase, ...) that hand you one connection string instead of separate host/port/user/password fields. Takes priority over the individual `POSTGRES_*` fields when set.
- **Real bug found and fixed before it shipped:** the Sprint 9 production-safety guard (refuses `ENVIRONMENT=production` with a dev-default secret) would have falsely rejected a `DATABASE_URL`-based deploy, since `POSTGRES_PASSWORD` is simply unused in that path. Guard now skips that specific check when `DATABASE_URL` is set.
- **Real bug found and fixed before it shipped:** `configs/logging_config.py` unconditionally created a rotating file handler, which would raise on Vercel's read-only deployment filesystem and take the whole function down on first request. Now degrades gracefully to console-only logging on any `OSError` there.
- `api/database.py` uses `NullPool` when `ENVIRONMENT=production`, the recommended pairing with a managed provider's own connection pooler (e.g. Neon's PgBouncer) in a serverless process.
- Added `docs/VERCEL_DEPLOYMENT.md`: Neon setup, schema bootstrap against a remote DB, Vercel import steps, environment variables, and an explicit table of what does/doesn't deploy this way (`ai/`, `ml/`, ETL, and Power BI don't).

## Unreleased — AI provider swap (Anthropic → Groq)

- Switched `ai/llm_client.py` from Anthropic's Claude to Groq (free-tier-friendly, OpenAI-compatible chat completions) — the configured Anthropic account turned out to have no usable API credit. Also updated `configs/settings.py` (`anthropic_api_key` → `groq_api_key`, default model → `llama-3.3-70b-versatile`), `requirements.txt`, `.env.example`, and `tests/test_ai_llm_client.py`.
- **Nothing else in `ai/` changed** — `sql_generator.py`, `insight_generator.py`, `report_generator.py`, `prompts.py`, and every other test depend only on `llm_client.complete(system, user_message) -> str`, proving the Sprint 8 "one seam" design decision under an actual, unplanned provider swap.
- Live-validated with real Groq calls (not stubbed this time): NL-to-SQL generation, `sql_guard` validation, warehouse execution, insight generation, and a multi-turn follow-up question correctly resolved via conversation memory. See `ai/README.md`'s "Real, live-validated results" section.

## Sprint 10 — Production Readiness

- Added GitHub Actions CI (`.github/workflows/ci.yml`): formatting (black), import order (isort), linting (flake8), and the full test suite (unit + live-DB integration) against a real Postgres service container — schema, ETL load, and analytics layer all rebuilt from scratch on every run. A separate job validates `docker/api/Dockerfile` still builds.
- Added `docs/API.md` (static endpoint reference alongside the live Swagger/ReDoc docs), `docs/RELEASE_CHECKLIST.md`, and `docs/screenshots/` (placeholders — see its README for what to capture).
- Expanded `docs/architecture.md` with deployment-topology and CI-pipeline diagrams, and corrected the sprint roadmap table to match what was actually built (Sprints 9/10 were reordered from the original 11-sprint plan).
- Professional pass on the root `README.md`: badges, table of contents, and links to every module's documentation in one place.

## Sprint 9 — Containerization & Deployment

- Added `docker/api/Dockerfile` (multi-stage build, non-root user, stdlib-based `HEALTHCHECK`) and a scoped `docker/api/requirements.txt`.
- Extended `docker-compose.yml` with the `api` service; added `docker-compose.override.yml` (dev live-reload, auto-loaded) and `docker-compose.prod.yml` (production overrides, applied explicitly).
- Added a production-safety guard to `configs/settings.py`: refuses to start with `ENVIRONMENT=production` if `SECRET_KEY`/`POSTGRES_PASSWORD` are still their development defaults.
- Added `docker/DEPLOYMENT.md`.
- **Real bug found:** `env_file`-sourced values aren't affected by shell-exported variables, unlike Compose's `${VAR}` interpolation — a shell-exported `POSTGRES_PASSWORD` was reaching the `postgres` service but silently not the `api` service. Fixed by declaring both secrets as `${VAR:?...}` explicitly in `docker-compose.prod.yml`.

## Sprint 8 — AI Assistant

- Added `ai/`: natural-language-to-SQL (schema introspection + FAISS/TF-IDF retrieval over Sprint 4's 57 canned queries + an LLM via its official SDK, originally Anthropic — see the Unreleased entry above for the later Groq swap), business insight generation, multi-section report generation, and conversation memory. LangChain supplies prompt templates and message types; the model call itself goes through the provider's own SDK directly (see `ai/README.md` for why).
- `ai/sql_guard.py` enforces that any LLM-generated SQL is a single read-only statement before it can ever execute — no bypass.
- Live-validated schema introspection and the full NL-to-SQL pipeline (LLM call stubbed — no key was available in this environment) against the real warehouse.

## Sprint 7 — FastAPI Backend

- Added `api/`: Clean Architecture (routers → services → repositories → SQLAlchemy ORM), JWT authentication, CRUD for products/customers/stores, read-only reporting endpoints over the analytics layer, Swagger/ReDoc docs.
- **Real bugs found:** all four ORM models were missing `server_default` on `created_at`/`updated_at` columns (sent explicit `NULL`, violating `NOT NULL`); `sp_close_store`'s internal `COMMIT` needed a separate autocommit-isolation connection when called from an ORM `Session`.

## Sprint 6 — Machine Learning Module

- Added `ml/`: demand forecasting (RandomForest vs. naive baseline), churn prediction (LogisticRegression, Leave-One-Out CV), customer segmentation (KMeans on RFM features), and a recommendation engine (item-item collaborative filtering, leave-one-out Hit Rate@K).
- Every model degrades gracefully (`InsufficientDataError`, skip-not-crash) given this project's genuinely small sample data — documented honestly in `ml/README.md` rather than hidden.

## Sprint 5 — Power BI Dashboards

- Added `dashboard/`: Power BI Project (`.pbip`) semantic model over the analytics layer, with Executive, Sales, Customer, Inventory, Supplier, and Finance dashboards — DAX measures, drill-through, KPIs, tooltips, bookmarks, dynamic filters.

## Sprint 4 — Advanced SQL Analytics

- Added `analytics/sql/`: views, materialized views, stored procedures/functions, triggers, and 57 curated business queries (window functions, CTEs including a recursive one, executive KPIs) organized by theme.

## Sprint 3 — ETL Pipeline

- Added `etl/`: extract (CSV) → clean → validate → transform → load, using SQLAlchemy Core for bulk upsert, with incremental-load watermarking and Pydantic-based validation mirroring the warehouse's own constraints.

## Sprint 2 — PostgreSQL Data Warehouse

- Added `database/`: star schema (dimension + fact tables), SCD Type 2 on `dim_customer`, naming conventions, indexes, table comments, seed data.

## Sprint 1 — Repository Foundation

- Repository structure, `configs/settings.py` (pydantic-settings, fail-fast validation), `configs/logging_config.py` (console + rotating file handlers), tooling (black/isort/flake8/pre-commit), initial GitHub Actions lint workflow.
