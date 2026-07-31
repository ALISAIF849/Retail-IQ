# RetailIQ — System Architecture & Sprint Roadmap

## 1. Business context

Retail organizations run on three layers of decision-making:

1. **Operational** — "Is this order in stock?" (transactional systems, millisecond latency)
2. **Tactical** — "Which stores are under-forecasted for next week?" (BI dashboards, daily/hourly refresh)
3. **Strategic** — "Which customer segments are at churn risk, and what's the projected demand for Q4?" (ML + AI, batch/on-demand)

A single operational database cannot serve all three well — running analytical queries against a live transactional store degrades checkout performance and analytical queries need a different physical layout (denormalized, columnar-friendly, historized) than OLTP data. This is why every retailer of meaningful size separates **OLTP** (operational) from **OLAP** (analytical) systems, connected by ETL. RetailIQ models the OLAP side plus everything built on top of it.

## 2. High-level architecture

```mermaid
flowchart LR
    subgraph Sources["Data Sources"]
        RAW[("Raw retail data\n(CSV / API / DB extracts)")]
    end

    subgraph ETL["ETL Pipeline (Sprint 3)"]
        EX["Extract"] --> TR["Transform &\nValidate"] --> LD["Load"]
    end

    subgraph DW["PostgreSQL Data Warehouse (Sprint 2)"]
        FACT[("Fact tables")]
        DIM[("Dimension tables")]
    end

    subgraph Consume["Consumption Layer"]
        SQL["SQL Analytics\n(views, procs) — Sprint 4"]
        BI["Power BI Dashboards\n— Sprint 5"]
        ML["ML Models\n(forecast, churn, segmentation) — Sprint 6"]
        API["FastAPI\n— Sprint 7"]
        AI["AI Assistant\n(LangChain + RAG) — Sprint 8"]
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

Everything is instrumented with centralized **logging** and **configuration management** (Sprint 1, this sprint) so that every later component behaves consistently instead of each module inventing its own env-var handling or print-statement logging.

### 2.1 Deployment topology (Sprint 9)

```mermaid
flowchart LR
    subgraph Host["Developer / server host"]
        ENV[".env — never committed"]
    end

    subgraph Compose["Docker Compose network"]
        API["api service\ndocker/api/Dockerfile\nnon-root, healthcheck"]
        PG[("postgres service\nofficial postgres:16-alpine\nnamed volume: pgdata")]
        API -->|"POSTGRES_HOST=postgres\nPOSTGRES_PORT=5432"| PG
    end

    ENV -.->|env_file| API
    ENV -.->|"${VAR} interpolation"| PG
    Client(["Client / browser"]) -->|":8000"| API
    Ops(["psql, backups"]) -->|":5433 (published)"| PG
```

Base `docker-compose.yml` is safe-by-default for both dev and prod. `docker-compose.override.yml` (auto-loaded) adds dev-only bind mounts and `--reload`; `docker-compose.prod.yml` (applied with an explicit `-f`, which skips the override file) adds multi-worker `uvicorn` and requires real secrets via `${VAR:?...}`. See [`docker/DEPLOYMENT.md`](../docker/DEPLOYMENT.md) for the full guide, including a real bug this design found (`env_file` vs. shell-exported variables resolving inconsistently across the two services).

### 2.2 CI pipeline (Sprint 10)

```mermaid
flowchart LR
    PUSH(["push / pull_request"]) --> FMT["black / isort\n(format + import order)"]
    FMT --> LINT["flake8"]
    LINT --> SCHEMA["Build warehouse schema\n(database/run_all.sql)\nagainst a Postgres\nservice container"]
    SCHEMA --> ETL["Load sample data\n(python -m etl.run_etl)"]
    ETL --> ANALYTICS["Build analytics layer\n(analytics/sql/run_all.sql)"]
    ANALYTICS --> TEST["pytest --cov\n(unit + live-DB integration)"]
    TEST --> COV["Upload coverage.xml\nas a build artifact"]
    PUSH --> DOCKER["docker build\n(docker/api/Dockerfile)"]
```

The pipeline validates against a **real** Postgres service container end-to-end (schema build → ETL load → analytics build → full test suite), not a mocked database — the same "validate against real infrastructure" philosophy every module's README documents, applied to CI itself. The Docker build check runs independently, so a broken `Dockerfile` fails the workflow even if the Python test suite is green.

## 3. Sprint roadmap and dependency rationale

| # | Sprint | Why it must come at this point |
|---|---|---|
| 1 | Repository foundation | Config/logging standards must exist before any module that needs them is written — retrofitting is expensive and error-prone. |
| 2 | Data warehouse | ETL has nothing to load into without a target schema. Schema design also drives what transformations ETL must perform. |
| 3 | ETL pipeline | Analytics, dashboards, and ML all need populated tables. |
| 4 | SQL analytics | Power BI and the AI SQL agent both sit on top of a stable, tested query/view layer rather than querying raw fact tables directly. |
| 5 | Power BI | Needs the analytics layer (4) to avoid duplicating business logic inside DAX. |
| 6 | ML models | Needs clean, validated historical data (3) and often reuses SQL feature queries (4). |
| 7 | FastAPI | Exposes the warehouse (2/4) and ML models (6) to external consumers — needs both to exist first. |
| 8 | AI assistant | The SQL agent needs a safe, documented schema (2/4) and ideally sits behind the API layer (7) for auth/rate-limiting. |
| 9 | Containerization & deployment | Containerizing an incomplete system produces false confidence; we containerize once the API (7) exists as the thing being shipped. |
| 10 | Production readiness (CI/CD, docs, release checklist) | CI enforces the quality bar every prior sprint held informally (formatting, linting, tests, real-infra validation) on every future change, and this sprint's documentation is what actually lets someone else pick the project up. |

Monitoring/observability (structured metrics, alerting, dashboards beyond application logs) remains a known gap after this sprint — see [`docs/RELEASE_CHECKLIST.md`](RELEASE_CHECKLIST.md) for what's explicitly deferred and why.

## 4. Design decisions made in Sprint 1

### 4.1 Configuration management: `pydantic-settings` over raw `os.environ`

**Alternatives considered:**
- Raw `os.environ.get(...)` scattered across files — no validation, no type coercion, fails silently or late (e.g., a missing `DB_PORT` blows up deep inside a connection call, not at startup).
- `python-decouple` — simpler, but no schema validation or nested config support.
- `dynaconf` — powerful (multi-environment, secrets backends) but heavier than this project needs at this stage.

**Decision:** `pydantic-settings`. It gives us:
- **Fail-fast validation** — the app refuses to start if required env vars are missing or malformed, instead of failing at 2am on some unrelated code path.
- **Type coercion** — `"5432"` from the `.env` file becomes an `int` automatically, and Pydantic will raise a clear error if someone puts `"abc"` there instead.
- **A single source of truth** — every module imports `get_settings()` rather than reading `os.environ` directly, so there's exactly one place that knows about environment variables.

**Trade-off:** adds a dependency and a small learning curve (Pydantic's validation model) vs. raw `os.environ`. Worth it — this is exactly the kind of foundational decision that's cheap to make correctly now and expensive to fix once 40 files read `os.environ` directly.

### 4.2 Logging: centralized `logging_config.py` over ad-hoc `print()` / per-module `logging.basicConfig()`

**Why this matters in production:** `print()` statements can't be filtered by severity, redirected to log aggregators (CloudWatch, ELK, Datadog), or correlated across services. Calling `logging.basicConfig()` in multiple modules causes silent conflicts — whichever call happens first "wins," and behavior becomes import-order-dependent.

**Decision:** one `setup_logging()` function, called once at application entry points (scripts, API startup, ETL jobs), configuring:
- Console handler (human-readable, for local dev)
- Rotating file handler writing to `logs/retailiq.log` (bounded size, so logs never fill the disk)
- Log level driven by `Settings.log_level` (so production can run at `INFO`/`WARNING` while development runs at `DEBUG`)

Every module then does `logger = logging.getLogger(__name__)` — the standard library pattern — so log lines are automatically attributable to their source module without any extra bookkeeping.

### 4.3 Branching strategy: GitHub Flow over GitFlow

**GitFlow** (develop/release/hotfix/feature branches) was designed for products with scheduled, versioned releases (e.g., desktop software). **GitHub Flow** (short-lived branches off `main`, merged via PR, `main` always deployable) fits continuously-delivered systems — which is what a data platform's ETL/API/dashboards actually are. We use GitHub Flow: `sprint-N/description` branches, one per unit of work, merged back to `main`.

### 4.4 Package manager: `venv` + `pip` + `requirements.txt` over Poetry/Conda

Poetry and Conda both add real value (lockfiles, dependency resolution, environment isolation with native libs for Conda) but also add a tool most companies' onboarding docs still have to explain from scratch. For a learning-focused project, `venv`+`pip` is the lowest-friction, most universally-understood baseline. This is revisited in Sprint 10 if we need reproducible container builds with locked dependency hashes (`pip-tools`/`poetry export`).

## 5. Security considerations (Sprint 1 scope)

- Real secrets (`.env`) are **never** committed — `.gitignore` excludes `.env` but tracks `.env.example` as a template.
- `configs/settings.py` will later mark database credentials and API keys with Pydantic's `SecretStr` (Sprint 2/7) so they don't accidentally appear in logs or `repr()` output.
- No credentials, tokens, or connection strings exist yet in this sprint — there is nothing to leak. This will become a live concern starting Sprint 2 (database credentials) and Sprint 8 (LLM API keys).

## 6. Common mistakes this foundation prevents

- Reading environment variables inline all over the codebase, making it impossible to answer "what config does this app need?" without grepping everything.
- Using `print()` for debugging and leaving it in production code, where it can't be turned off or routed.
- Committing a real `.env` file with live credentials (extremely common beginner mistake, and a real-world cause of leaked AWS/DB credentials on GitHub).
- Inconsistent formatting/linting causing noisy diffs and bikeshedding in code review — `black`/`isort`/`flake8` remove the debate entirely by making formatting non-negotiable and automatic.

## 7. Interview questions this sprint prepares you for

1. "How do you manage configuration across dev/staging/prod environments?" → environment-variable-driven config, validated at startup, single settings object.
2. "Why not just use `print()` for debugging in a data pipeline?" → no severity levels, no routing to log aggregation, no way to disable in production without code changes.
3. "What's the difference between GitFlow and GitHub Flow, and when would you choose one over the other?"
4. "How do you prevent secrets from leaking into a git repository?" → `.gitignore`, `.env.example` pattern, pre-commit secret scanning (introduced later), never hardcoding.
5. "Why validate configuration at startup rather than where it's used?" → fail-fast principle — surface errors immediately and loudly rather than deep in a call stack at runtime.
