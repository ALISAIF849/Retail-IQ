# RetailIQ

**AI-Powered Enterprise Retail Intelligence Platform**

![CI](https://github.com/ALISAIF849/Retail-IQ/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![PostgreSQL](https://img.shields.io/badge/postgresql-16-336791)
![Docker](https://img.shields.io/badge/docker-compose-2496ED)
![License](https://img.shields.io/badge/license-TBD-lightgrey)

RetailIQ ingests raw retail data, models it into a PostgreSQL data warehouse, runs it through an ETL pipeline, exposes it through advanced SQL analytics and Power BI dashboards, trains machine learning models on top of it, serves everything through a FastAPI backend, and lets business users ask questions in plain English through an AI assistant (LangChain + Groq).

This repository is built incrementally, sprint by sprint, as it would be inside a real data engineering team — every sprint's own README documents its design reasoning, and several document real bugs found by validating against real infrastructure rather than trusting code that "looks correct." See [`docs/architecture.md`](docs/architecture.md) for the full roadmap and system design.

## Table of contents

- [Features](#features)
- [Architecture](#architecture)
- [Screenshots](#screenshots)
- [Status](#status)
- [Tech stack](#tech-stack)
- [Repository structure](#repository-structure)
- [Getting started](#getting-started-development-environment)
- [Configuration](#configuration)
- [API documentation](#api-documentation)
- [Code quality & CI](#code-quality--ci)
- [Deployment](#deployment)
- [Release checklist](#release-checklist)
- [Contributing / branching](#contributing--branching)
- [Changelog](#changelog)
- [License](#license)

## Features

- **Star-schema data warehouse** (PostgreSQL) — fact/dimension tables, SCD Type 2 customer history, indexed and documented via table/column comments.
- **Production ETL pipeline** — extract → clean → validate → transform → load, incremental loading via watermarks, defense-in-depth validation.
- **Advanced SQL analytics** — views, materialized views, stored procedures, triggers, window functions, recursive CTEs, 57 curated business queries.
- **Power BI dashboards** — Executive, Sales, Customer, Inventory, Supplier, and Finance dashboards with DAX measures, drill-through, bookmarks, and dynamic filters.
- **Machine learning** — demand forecasting, churn prediction, customer segmentation, and a recommendation engine, each with an honestly-reported evaluation against this project's real (small) sample data.
- **FastAPI backend** — Clean Architecture (routers → services → repositories → ORM), JWT auth, CRUD, Swagger/ReDoc docs.
- **AI assistant** — plain-English natural-language-to-SQL (schema-grounded, retrieval-augmented, hard read-only validation before execution), business insight generation, and multi-section report generation, powered by Groq. Reachable via CLI (`ai/cli.py`) and HTTP (`POST /api/v1/assistant/ask`).
- **Containerized** — multi-stage Docker build, Compose for local dev (live-reload) and production (multi-worker, secrets-gated).
- **CI/CD** — GitHub Actions pipeline validating formatting, linting, and the full test suite against a real Postgres service container on every push.

## Architecture

```mermaid
flowchart LR
    subgraph Sources["Data Sources"]
        RAW[("Raw retail data")]
    end
    subgraph ETL["ETL Pipeline"]
        EX["Extract"] --> TR["Transform &\nValidate"] --> LD["Load"]
    end
    subgraph DW["PostgreSQL Warehouse"]
        FACT[("Fact tables")]
        DIM[("Dimension tables")]
    end
    subgraph Consume["Consumption Layer"]
        SQL["SQL Analytics"]
        BI["Power BI"]
        ML["ML Models"]
        API["FastAPI"]
        AI["AI Assistant"]
    end
    RAW --> EX
    LD --> FACT
    LD --> DIM
    FACT --> SQL
    DIM --> SQL
    SQL --> BI
    FACT --> ML
    ML --> API
    SQL --> API
    API --> AI
    SQL --> AI
```

Full system design, dependency rationale between sprints, deployment topology, and the CI pipeline diagram: [`docs/architecture.md`](docs/architecture.md).

## Screenshots

Placeholders — no image-capture tooling exists in the environment this project was built in. See [`docs/screenshots/README.md`](docs/screenshots/README.md) for exactly what to capture; the images below will render automatically once added under those filenames.

| RetailIQ Dashboard | Swagger UI | Power BI Executive Dashboard |
|---|---|---|
| ![RetailIQ Dashboard](docs/screenshots/retailiq-dashboard.png) | ![Swagger UI](docs/screenshots/swagger-ui.png) | ![Executive Dashboard](docs/screenshots/powerbi-executive-dashboard.png) |

## Status

✅ **All 11 sprints complete.**

| Sprint | Area | Status |
|---|---|---|
| 1 | Repository foundation & environment setup | ✅ Done |
| 2 | PostgreSQL data warehouse (star schema) | ✅ Done |
| 3 | ETL pipeline | ✅ Done |
| 4 | Advanced SQL analytics | ✅ Done |
| 5 | Power BI dashboards | ✅ Done — see [`dashboard/SETUP.md`](dashboard/SETUP.md) for a scoping note |
| 6 | Machine learning models | ✅ Done — see [`ml/README.md`](ml/README.md) for a data-volume note |
| 7 | FastAPI backend | ✅ Done — see [`api/README.md`](api/README.md) |
| 8 | AI assistant (LangChain / Groq) | ✅ Done — see [`ai/README.md`](ai/README.md) |
| 9 | Containerization & deployment | ✅ Done — see [`docker/DEPLOYMENT.md`](docker/DEPLOYMENT.md) |
| 10 | Production readiness (CI/CD, docs, release checklist) | ✅ Done — see [`docs/RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md) |
| 11 | Dashboard UI (Next.js) | ✅ Done — see [`frontend/README.md`](frontend/README.md) |

Known gaps deliberately deferred beyond this plan (monitoring/observability, TLS termination, a finalized license, dependency vulnerability scanning) are listed explicitly in [`docs/RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md) — not silently missing, but out of scope by decision. See [`CHANGELOG.md`](CHANGELOG.md) for what shipped in each sprint.

## Tech stack

- **Language:** Python 3.10+
- **Database:** PostgreSQL 16
- **API:** FastAPI
- **ETL:** pandas, SQLAlchemy
- **BI:** Power BI
- **ML:** scikit-learn, pandas
- **AI:** LangChain, FAISS, Groq (`llama-3.3-70b-versatile`)
- **Dashboard:** Next.js, React, TypeScript, Tailwind CSS, Recharts
- **Config/env:** pydantic-settings, python-dotenv
- **Testing:** pytest, pytest-cov
- **Tooling:** black, isort, flake8, pre-commit
- **Containerization:** Docker, Docker Compose
- **CI/CD:** GitHub Actions

## Repository structure

```
RetailIQ/
├── docs/            # Architecture, API reference, release checklist, screenshots
├── database/        # DDL, migrations, seed data, warehouse schema
├── etl/             # Extraction, transformation, loading pipelines
├── analytics/        # SQL views, stored procedures, business queries
├── dashboard/        # Power BI semantic model (TMDL), DAX/M source, dashboard specs
├── ml/              # Feature engineering, training, evaluation, model artifacts
├── api/             # FastAPI application (routers, schemas, services)
├── ai/              # LangChain + Groq assistant: NL-to-SQL, insights, reports
├── frontend/        # Next.js dashboard UI (separate Vercel deployment)
├── tests/           # Unit and integration tests (mirrors package layout)
├── configs/         # Centralized configuration & logging setup
├── docker/          # Dockerfiles per service, Compose overlays, deployment guide
├── scripts/         # Developer setup / operational scripts
├── monitoring/      # Observability configuration (known gap — see docs/RELEASE_CHECKLIST.md)
├── logs/            # Runtime log output (git-ignored, folder tracked)
└── .github/         # CI workflows
```

## Getting started (development environment)

**Quickest path (Docker Compose):** runs Postgres and the API together, with live-reload.

```bash
git clone https://github.com/ALISAIF849/Retail-IQ.git && cd Retail-IQ
cp .env.example .env   # fill in real values — see .env.example
docker compose up -d --build
psql -h localhost -p 5433 -U retailiq -d retailiq -f database/run_all.sql   # one-time schema bootstrap
curl http://localhost:8000/health
```

See [`docker/DEPLOYMENT.md`](docker/DEPLOYMENT.md) for environment variables, health checks, logging, and the production configuration. The rest of this section is the non-Docker, run-everything-directly-on-the-host path — useful for working on one layer (ETL, ML, analytics) without the API container running at all.

**Prerequisites:** Python 3.10+, Git, Docker (for PostgreSQL).

```bash
# 1. Clone the repository
git clone https://github.com/ALISAIF849/Retail-IQ.git
cd Retail-IQ

# 2. Run the setup script (creates venv, installs deps, copies .env)
# Windows (PowerShell):
./scripts/setup_dev_env.ps1
# macOS/Linux:
./scripts/setup_dev_env.sh

# 3. Run the test suite
pytest

# 4. Start the local PostgreSQL warehouse and build the schema (Sprint 2+)
docker compose up -d postgres
psql -h localhost -p 5433 -U retailiq -d retailiq -f database/run_all.sql

# 5. Run the ETL pipeline to load sample source data (Sprint 3+)
python -m etl.run_etl --full-refresh

# 6. Build the analytics layer: views, materialized views, functions, triggers (Sprint 4+)
psql -h localhost -p 5433 -U retailiq -d retailiq -f analytics/sql/run_all.sql

# 7. Train the ML models: demand, churn, segmentation, recommendations (Sprint 6+)
python -m ml.train

# 8. Run the API backend: JWT auth, CRUD, Swagger UI at /docs (Sprint 7+)
uvicorn api.main:app --reload

# 9. Ask the AI assistant business questions in plain English (Sprint 8+)
# Requires GROQ_API_KEY in .env — see .env.example.
python -m ai.cli

# 10. Run the dashboard UI against the API above (Sprint 11+)
cd frontend && npm install && npm run dev   # http://localhost:3000
```

## Configuration

All configuration is environment-driven — see [`.env.example`](.env.example) for the full list of variables and [`configs/settings.py`](configs/settings.py) for how they're loaded and validated. Never commit a real `.env` file. Production deployments get an extra safety net: `configs/settings.py` refuses to start with `ENVIRONMENT=production` if `SECRET_KEY` or `POSTGRES_PASSWORD` are still their insecure development defaults.

## API documentation

Interactive docs (Swagger UI, ReDoc) are auto-generated by FastAPI once the server is running — see [`docs/API.md`](docs/API.md) for a static endpoint reference plus the exact URLs, request/response shapes, auth requirements, and error-code conventions.

## Code quality & CI

Formatting/linting are enforced automatically, not left to reviewer discretion — locally via `pre-commit`, and on every push/PR via [GitHub Actions](.github/workflows/ci.yml), which also runs the full test suite against a real Postgres service container and validates the Docker image still builds.

```bash
pre-commit install   # one-time, runs black/isort/flake8 on every commit
black . && isort . && flake8 .   # or run manually
pytest --cov          # run tests with coverage
```

## Deployment

Two paths for the backend, plus the dashboard:

- **Self-hosted (Docker Compose)** — see [`docker/DEPLOYMENT.md`](docker/DEPLOYMENT.md): Dockerfiles, Compose (dev + production overlays), environment variables, health checks, logging, secrets management, database backup/restore, and troubleshooting.
- **Vercel (serverless) + a managed Postgres (Neon)** — see [`docs/VERCEL_DEPLOYMENT.md`](docs/VERCEL_DEPLOYMENT.md): deploys just the `api/` FastAPI service as a Vercel Function against Neon; `ai/`, `ml/`, the ETL pipeline, and Power BI aren't part of this path (see that guide for exactly what is).
- **Dashboard (`frontend/`)** — a separate Vercel project (Next.js), pointed at the deployed API via `NEXT_PUBLIC_API_URL`. See [`frontend/README.md`](frontend/README.md).

## Release checklist

Before deploying anywhere beyond a developer's own machine, run through [`docs/RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md) — code quality gates, secrets, database, deployment, documentation, and an explicit list of known gaps deferred by decision (monitoring, TLS, license, dependency scanning).

## Contributing / branching

This project uses **GitHub Flow**: each sprint (or unit of work) is developed on a short-lived branch off `main` (e.g. `sprint-1/repo-foundation`), then merged via pull request once tests and linting pass. `main` is always deployable.

## Changelog

See [`CHANGELOG.md`](CHANGELOG.md) for what shipped in each sprint.

## License

Educational / portfolio project. License to be finalized before public release.
