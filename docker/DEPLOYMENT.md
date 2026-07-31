# Deployment Guide

**Sprint 9 — Containerization**

How to run RetailIQ's Postgres warehouse and FastAPI backend via Docker Compose, in both local development and a production-like configuration.

## Architecture

```
                     ┌──────────────────────────┐
   host:8000  ─────▶ │  api  (docker/api/*)      │
                     │  uvicorn, non-root user   │
                     └────────────┬──────────────┘
                                  │ retailiq default
                                  │ Compose network
                     ┌────────────▼──────────────┐
   host:5433  ─────▶ │  postgres (official image) │
                     │  named volume: pgdata      │
                     └────────────────────────────┘
```

Both services live in one `docker-compose.yml`. `api` only starts once `postgres`'s healthcheck (`pg_isready`) passes — not just once the container *starts*, which would let the API begin accepting traffic before Postgres can accept connections.

## Prerequisites

- Docker Engine + Docker Compose v2 (the `docker compose` subcommand, not the standalone `docker-compose` v1 binary — this project's compose files use the Compose Specification format, which v1 doesn't fully support).
- A `.env` file — copy `.env.example` and fill in real values (see `.env.example` for the full list; never commit a real `.env`).

## Quick start (development)

```bash
docker compose up -d --build
```

This reads `docker-compose.yml` **and** auto-loads `docker-compose.override.yml` (no `-f` flag needed) — the override adds live-reload: your local `api/`, `configs/`, and `etl/` directories are bind-mounted into the container and `uvicorn --reload` picks up changes without a rebuild.

**First-time schema setup** (once per fresh `retailiq_pgdata` volume — same one-time step as running Postgres outside Docker, see the root `README.md`):

```bash
psql -h localhost -p 5433 -U retailiq -d retailiq -f database/run_all.sql
```

Then:

```bash
docker compose ps                       # both services should show "healthy"
curl http://localhost:8000/health       # {"status": "ok"}
open http://localhost:8000/docs         # Swagger UI
docker compose logs -f api              # follow API logs
```

Tear down (keeps the data volume):

```bash
docker compose down
```

Tear down **and** delete all warehouse data (irreversible — only do this if you actually want a clean slate):

```bash
docker compose down -v
```

## Production

```bash
SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))") \
POSTGRES_PASSWORD=your-real-production-password \
  docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

Passing `-f` explicitly like this means `docker-compose.override.yml` (dev bind-mounts, `--reload`) is **not** auto-loaded — production always runs exactly what was built into the image, never a live host directory. `docker-compose.prod.yml` also:

- Sets `restart: always` on both services (vs. `unless-stopped` in dev).
- Runs the API with 4 worker processes instead of a single `--reload`d process.
- Sets `ENVIRONMENT=production`.

### Secrets

`SECRET_KEY` and `POSTGRES_PASSWORD` **must** be exported as real shell/CI environment variables before running the command above — `docker-compose.prod.yml` declares both as `${VAR:?...}` on the `api` service, so Compose itself refuses to start at all if either is unset, with a clear error naming which one. `configs/settings.py` adds a second, independent check: it refuses to even construct its `Settings` object with `ENVIRONMENT=production` if either secret still equals its insecure development default (not just "unset" — a *wrong* value fails too), so a misconfigured deploy fails loudly at application startup as a backstop.

Inject the real values however your deployment platform manages secrets — a secrets manager, CI/CD variable injection, etc. Never bake a real secret into the image or commit it.

If the AI assistant (Sprint 8) is used in production, `ANTHROPIC_API_KEY` needs the same treatment (add it to `docker-compose.prod.yml`'s `api.environment` the same way as the two above, if you need it).

> **Why not just rely on `.env`?** `docker-compose.yml`'s `env_file: .env` reads a file's contents literally — it is **not** affected by shell-exported variables. Only `${VAR}`-style interpolation (used in `docker-compose.prod.yml` above) picks up the shell/CI environment. Discovered by actually running both paths: exporting `POSTGRES_PASSWORD` in the shell alone updated the `postgres` service (which uses interpolation) but silently left the `api` service on `.env`'s dev value (which uses `env_file`) — see "A real bug found by running this" below.

### What this sprint deliberately does not cover

Compose alone doesn't terminate TLS, isn't a multi-host orchestrator, and doesn't restrict Postgres's `5433:5432` host-port mapping (kept published so the documented `psql -h localhost -p 5433 ...` workflow keeps working identically in every environment — see `database/run_all.sql`'s docstring). A real production deployment should sit behind a reverse proxy or load balancer for TLS, and should evaluate whether Postgres needs to be reachable from outside its own Compose network at all. Those decisions depend on the actual hosting target (a single VM vs. a managed Postgres vs. Kubernetes) and are out of scope for this sprint's Compose-based setup.

## Environment variables

See `.env.example` for the authoritative list. Summary of what matters for containerized deployment specifically:

| Variable | Dev default | Production |
|---|---|---|
| `ENVIRONMENT` | `development` | Must be `production` to enable the secret guard below |
| `SECRET_KEY` | `dev-only-insecure-secret-change-me` | **Must** be overridden — generate with `python -c "import secrets; print(secrets.token_hex(32))"` |
| `POSTGRES_PASSWORD` | `retailiq_dev_password` | **Must** be overridden |
| `POSTGRES_HOST` / `POSTGRES_PORT` | unset (Settings defaults to `localhost:5433`, for host-side tools) | Set to `postgres:5432` inside Compose — already handled by `docker-compose.yml`'s `api.environment`, not something you need to set yourself |
| `ANTHROPIC_API_KEY` | unset | Required only if the Sprint 8 AI assistant is used |
| `LOG_LEVEL` | `DEBUG` | Typically `INFO` or `WARNING` in production |

## Health checks

| Service | Check | Command to inspect |
|---|---|---|
| `postgres` | `pg_isready -U retailiq` | `docker compose ps` (shows `healthy`/`unhealthy`) |
| `api` | `GET /health` via Python's stdlib `urllib` (avoids adding `curl` to the image just for a probe) | `docker compose ps`, or `docker inspect --format='{{json .State.Health}}' retailiq-api` |

`depends_on: condition: service_healthy` on the `api` service means Compose won't even start the API container until Postgres's healthcheck passes — not just until the Postgres container exists.

## Logging

`configs/logging_config.py` (Sprint 1) already logs to **stdout** (in addition to a rotating file), which is exactly what a containerized app should do — `docker compose logs -f api` and `docker logs retailiq-api` both work with no extra configuration. The Dockerfile sets `PYTHONUNBUFFERED=1` so those log lines appear immediately rather than sitting in a buffer. The in-container rotating file at `/app/logs/retailiq.log` is ephemeral (lost when the container is removed) unless you mount a volume for it — for this project's scope, `docker compose logs` is the primary way to read API output, matching how every other sprint's live validation was done (reading real output, not a persisted log file).

## Database backup & restore

```bash
# Backup
docker compose exec postgres pg_dump -U retailiq -d retailiq > backup.sql

# Restore into a fresh volume
docker compose exec -T postgres psql -U retailiq -d retailiq < backup.sql
```

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `api` container restarts in a loop | Check `docker compose logs api` — usually a database connection failure. Confirm `postgres` shows `healthy` first. |
| API can reach `/health` but every DB-backed endpoint 500s | Schema hasn't been bootstrapped yet — run the `psql -f database/run_all.sql` step above once. |
| `ValidationError` mentioning `SECRET_KEY` or `POSTGRES_PASSWORD` at container startup | Production guard is working as designed — set real values (see Secrets above). |
| API can't resolve host `postgres` | You're running `docker compose -f docker-compose.yml -f docker-compose.prod.yml` (or the base file alone) without Compose's default network — don't run `api` outside `docker compose` while expecting it to reach a `postgres` hostname; that only resolves inside the Compose-managed network. |

## Real results from actually building and running this

Every piece of this sprint was validated against real Docker, not just read for correctness:

- `docker compose build api` — built cleanly (multi-stage, ~63s dependency install layer, final image based on `python:3.10-slim`).
- `docker compose up -d api` (Postgres already running from prior sprints) — `retailiq-api` came up and Docker itself reported it `healthy` (`docker inspect --format='{{json .State.Health.Status}}' retailiq-api` → `"healthy"`) within the healthcheck's `start_period`.
- `GET /health` → `{"status":"ok"}`; `GET /docs` → `200`.
- `GET /api/v1/reports/sales-summary` through the **containerized** API, talking to the **containerized** Postgres over the Compose network (not localhost) → real aggregated data (`{"total_orders":30,"total_revenue":82302.42,...}`) — confirming the `POSTGRES_HOST=postgres` / `POSTGRES_PORT=5432` override actually resolves and connects, not just that it parses.
- `docker compose exec api whoami` → `retailiq` (uid 1000, not root) — the non-root user is in effect, not just declared in the Dockerfile.
- `docker compose logs api` showed both the app's own request-log line (`api.main`, Sprint 7's logging middleware) and uvicorn's own access log — confirming `PYTHONUNBUFFERED=1` and the stdout handler actually reach `docker logs` in real time, not just in theory.

## A real bug found by running this

The first version of `docker-compose.prod.yml` set `SECRET_KEY`/`POSTGRES_PASSWORD` only in a comment ("must be provided by the deployment environment") and relied on `.env`'s `env_file` entry otherwise. Testing it with `SECRET_KEY=... POSTGRES_PASSWORD=... docker compose -f docker-compose.yml -f docker-compose.prod.yml config` showed the `postgres` service correctly picking up the shell-exported password (it uses `${POSTGRES_PASSWORD:-...}` interpolation) while the `api` service silently kept `.env`'s dev-default value (`env_file` reads the file's literal contents — shell exports don't touch it). Both services would have ended up with *different* passwords in a real deploy, with no error. Fixed by declaring both secrets explicitly as `${VAR:?must be set}` on the `api` service in `docker-compose.prod.yml`, so both services now read the exact same shell/CI-provided value, and Compose refuses to start at all if either is missing — verified by re-running the same `config` dry-run with the variables unset and confirming Compose's own error message names the missing variable.

## Common mistakes this design avoids

- Bind-mounting source code (and thus `--reload`) into a production container — solved by keeping dev-only conveniences in `docker-compose.override.yml`, which explicit `-f` invocations skip.
- Letting the API accept traffic before Postgres can accept connections — solved by `depends_on: condition: service_healthy`, not just container-started.
- A production deploy silently running with the same secret this whole repository can read — solved by `configs/settings.py`'s startup-time guard.
- Installing `curl` into the runtime image purely so a health probe has something to shell out to, when the interpreter that's already there can make the same request.
- Shipping `ai/`, `ml/`, `analytics/`, and `database/` (and their heavier dependencies — scikit-learn, faiss-cpu, langchain-core) into an image that only ever imports `api/`, `configs/`, and `etl/`.
