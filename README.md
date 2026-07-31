# RetailIQ

**AI-Powered Enterprise Retail Intelligence Platform**

RetailIQ ingests raw retail data, models it into a PostgreSQL data warehouse, runs it through an ETL pipeline, exposes it through advanced SQL analytics and Power BI dashboards, trains machine learning models on top of it, serves everything through a FastAPI backend, and lets business users ask questions in plain English through an AI assistant (LangChain + RAG).

This repository is built incrementally, sprint by sprint, as it would be inside a real data engineering team. See [`docs/architecture.md`](docs/architecture.md) for the full roadmap and system design.

## Status

🚧 **Sprint 10 up next** — CI/CD.

| Sprint | Area | Status |
|---|---|---|
| 1 | Repository foundation & environment setup | ✅ Done |
| 2 | PostgreSQL data warehouse (star schema) | ✅ Done |
| 3 | ETL pipeline | ✅ Done |
| 4 | Advanced SQL analytics | ✅ Done |
| 5 | Power BI dashboards | ✅ Done — see [`dashboard/SETUP.md`](dashboard/SETUP.md) for a scoping note |
| 6 | Machine learning models | ✅ Done — see [`ml/README.md`](ml/README.md) for a data-volume note |
| 7 | FastAPI backend | ✅ Done — see [`api/README.md`](api/README.md) |
| 8 | AI assistant (LangChain / Claude) | ✅ Done — see [`ai/README.md`](ai/README.md) |
| 9 | Containerization & deployment | ✅ Done — see [`docker/DEPLOYMENT.md`](docker/DEPLOYMENT.md) |
| 10 | CI/CD | ⬜ Not started |
| 11 | Monitoring & observability | ⬜ Not started |

## Tech stack

- **Language:** Python 3.10+
- **Database:** PostgreSQL 16
- **API:** FastAPI
- **ETL:** pandas, SQLAlchemy
- **BI:** Power BI
- **ML:** scikit-learn, pandas
- **AI:** LangChain, FAISS, Anthropic Claude (`claude-opus-5`)
- **Config/env:** pydantic-settings, python-dotenv
- **Testing:** pytest, pytest-cov
- **Tooling:** black, isort, flake8, pre-commit
- **Containerization:** Docker, Docker Compose
- **CI/CD:** GitHub Actions

## Repository structure

```
RetailIQ/
├── docs/            # Architecture, ERDs, diagrams, sprint documentation
├── database/        # DDL, migrations, seed data, warehouse schema
├── etl/             # Extraction, transformation, loading pipelines
├── analytics/        # SQL views, stored procedures, business queries
├── dashboard/        # Power BI semantic model (TMDL), DAX/M source, dashboard specs
├── ml/              # Feature engineering, training, evaluation, model artifacts
├── api/             # FastAPI application (routers, schemas, services)
├── ai/              # LangChain agents, RAG pipeline, prompt templates
├── tests/           # Unit and integration tests (mirrors package layout)
├── configs/         # Centralized configuration & logging setup
├── docker/          # Dockerfiles per service
├── scripts/         # Developer setup / operational scripts
├── monitoring/      # Observability configuration (added in Sprint 11)
├── logs/            # Runtime log output (git-ignored, folder tracked)
└── .github/         # CI workflows
```

## Getting started (development environment)

**Quickest path (Docker Compose, Sprint 9+):** runs Postgres and the API together, with live-reload.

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
# Requires ANTHROPIC_API_KEY in .env — see .env.example.
python -m ai.cli
```

## Configuration

All configuration is environment-driven — see [`.env.example`](.env.example) for the full list of variables and [`configs/settings.py`](configs/settings.py) for how they're loaded and validated. Never commit a real `.env` file.

## Code quality

Formatting/linting are enforced automatically, not left to reviewer discretion:

```bash
pre-commit install   # one-time, runs black/isort/flake8 on every commit
black . && isort . && flake8 .   # or run manually
pytest --cov          # run tests with coverage
```

## Contributing / branching

This project uses **GitHub Flow**: each sprint (or unit of work) is developed on a short-lived branch off `main` (e.g. `sprint-1/repo-foundation`), then merged via pull request once tests and linting pass. `main` is always deployable.

## License

Educational / portfolio project. License to be finalized before public release.
