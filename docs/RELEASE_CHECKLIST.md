# Release Checklist

**Sprint 10 — Production Readiness**

A checklist to run through before tagging a release or deploying RetailIQ anywhere beyond a developer's own machine. Organized by what each item actually protects against, not just as a box to tick.

## Code quality (enforced by CI — [`.github/workflows/ci.yml`](../.github/workflows/ci.yml))

- [ ] `black --check .` passes — formatting is non-negotiable, not reviewer discretion.
- [ ] `isort --check-only .` passes — import order consistent.
- [ ] `flake8 .` passes — no lint violations (`setup.cfg` sets `max-line-length = 100`).
- [ ] Full test suite passes (`pytest`), including the live-DB integration suite (`tests/test_api_integration.py`) — not just the pure-logic unit tests.
- [ ] Coverage report reviewed (`pytest --cov --cov-report=term-missing`) — a new module with 0% coverage should be a deliberate, reviewed decision, not an oversight.
- [ ] `docker build -f docker/api/Dockerfile .` succeeds.

## Configuration & secrets

- [ ] `ENVIRONMENT=production` is set for any real deployment — `configs/settings.py` uses this to gate the checks below.
- [ ] `SECRET_KEY` is a real, randomly generated value (`python -c "import secrets; print(secrets.token_hex(32))"`), **not** `dev-only-insecure-secret-change-me`. `configs/settings.py` refuses to start otherwise when `ENVIRONMENT=production`, but confirm this deliberately rather than relying on the guard to catch a forgotten override.
- [ ] `POSTGRES_PASSWORD` is a real, unique value, **not** `retailiq_dev_password`. Same guard applies.
- [ ] `ANTHROPIC_API_KEY` is set (if the Sprint 8 AI assistant is enabled) and is a production-scoped key, not a personal/dev key shared across environments.
- [ ] No `.env` file (or any file containing a real secret) is committed to the repository — confirm with `git log --all --full-history -- .env` (should return nothing) in addition to trusting `.gitignore`.
- [ ] Secrets are injected via the deployment platform's own mechanism (secrets manager, CI/CD variables) — see [`docker/DEPLOYMENT.md`](../docker/DEPLOYMENT.md)'s Secrets section, including the real `env_file` vs. shell-variable gap that section documents.

## Database

- [ ] `database/run_all.sql` has been run once against the target database (schema + seed dimensions/facts) — confirm tables exist before assuming the API will serve real data.
- [ ] `analytics/sql/run_all.sql` has been run after the ETL pipeline has loaded real fact data (materialized views need rows to aggregate).
- [ ] A backup strategy is in place (see `docker/DEPLOYMENT.md`'s backup/restore commands) — the named Docker volume (`retailiq_pgdata`) is not itself a backup.
- [ ] Connection pool sizing has been considered if running multiple API workers against a single Postgres instance (`docker-compose.prod.yml` runs 4 `uvicorn` workers by default — verify Postgres's `max_connections` comfortably covers that, plus any other clients).

## Deployment

- [ ] `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build` runs cleanly with real secrets exported (see `docker/DEPLOYMENT.md`).
- [ ] `docker compose ps` shows both services `healthy`, not just `running`.
- [ ] A reverse proxy / TLS termination is in front of the API if it's reachable outside a trusted network — Compose alone does not provide this (documented as an explicit scope boundary in `docker/DEPLOYMENT.md`).
- [ ] Postgres's published host port is reachable only from where it actually needs to be (host-side `psql` for the operator, not the public internet).

## Documentation

- [ ] Root [`README.md`](../README.md) accurately reflects the current sprint status table.
- [ ] Every module's own `README.md` (`api/`, `ai/`, `ml/`, `analytics/`, `database/`, `dashboard/`) is up to date with its actual current behavior, not what was planned.
- [ ] [`docs/API.md`](API.md) matches the live `/openapi.json` — spot-check a couple of endpoints after any router change.
- [ ] [`docs/architecture.md`](architecture.md)'s sprint roadmap table and diagrams reflect what was actually built, not the original plan (this project's own history is a good example of the two diverging — Sprint 9/10 were reordered from the original roadmap).

## Known gaps (deliberately deferred, not overlooked)

Being explicit about what "production readiness" does **not** yet cover, so it's a documented decision rather than a silent gap:

- **Monitoring/observability** — application logs exist (Sprint 1, streamed to stdout in containers per Sprint 9) but there is no metrics/alerting stack (Prometheus, Grafana, a log aggregator) wired up yet. The `monitoring/` directory referenced in the repo structure remains a placeholder.
- **TLS/reverse proxy** — explicitly out of scope for Docker Compose alone; see `docker/DEPLOYMENT.md`.
- **Horizontal scaling beyond one host** — Compose runs one host's worth of containers; a real multi-node deployment (Kubernetes, ECS, etc.) would need its own manifests, not covered here.
- **License** — root `README.md` still marks this as "to be finalized before public release." Decide and update before any real public/commercial release.
- **Automated dependency vulnerability scanning** (`pip-audit`, Dependabot, etc.) — not yet part of the CI pipeline.

## Sign-off

- [ ] Everything above reviewed by someone other than whoever wrote the change being released.
- [ ] Rollback plan understood: `docker compose down` (data volume persists) → redeploy the previous image tag / previous commit's `docker compose up -d --build`.
