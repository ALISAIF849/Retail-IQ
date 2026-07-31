# Deploying the API to Vercel

An alternative to `docker/DEPLOYMENT.md`'s Docker Compose setup: hosting just the FastAPI backend (`api/`) as a Vercel serverless function, backed by a managed Postgres provider instead of a self-hosted container.

## What actually deploys here — and what doesn't

Vercel runs Python as serverless functions; it does not run Docker Compose and does not host a database. Only `api/` (plus the `configs/` and `etl/` it imports — see `.vercelignore`) is deployed:

| Works on Vercel | Does not — stays local / needs its own host |
|---|---|
| `api/` — all CRUD + reporting endpoints, JWT auth, Swagger/ReDoc | `ai/` — not wired into `api/` yet (see `ai/README.md`); run via `python -m ai.cli` locally |
| Anything `api/` imports at runtime (`etl.validators` for shared enums) | `ml/train.py`, the ETL pipeline, `analytics/sql/`, Power BI dashboards — none are web endpoints |
| | The Postgres database itself — provisioned separately (this guide uses Neon) |

If you need the AI assistant, ML models, or ETL pipeline running continuously (not just from your machine), that's a separate hosting decision beyond this guide's scope — see `docs/RELEASE_CHECKLIST.md`'s "Known gaps."

## 1. Create a Neon Postgres project

Vercel doesn't host a database, so you need one first.

1. Sign up at [neon.tech](https://neon.tech) (free tier is enough for this project's scale).
2. Create a project. Neon gives you a connection string that looks like:
   ```
   postgresql://<user>:<password>@<endpoint>.<region>.aws.neon.tech/<dbname>?sslmode=require
   ```
3. Grab **two** variants from the Neon dashboard's "Connection Details" panel:
   - The **pooled** connection string (hostname contains `-pooler`) — use this for `DATABASE_URL` below. Neon's pooler (PgBouncer) is built for exactly the many-short-lived-connections pattern a serverless function produces; the direct (non-pooled) connection string is easy to exhaust under concurrent cold starts.
   - Either variant works for the one-time schema bootstrap in step 2.

## 2. Bootstrap the schema against Neon

Run this once, from your machine, pointed at Neon instead of your local Docker Postgres (same scripts the root `README.md` and `docker/DEPLOYMENT.md` already use). `database/run_all.sql` includes `database/seeds/*.sql`, which already loads a complete sample dataset (500 orders across 20 products and 15 customers) directly via SQL — there's no need to also run `python -m etl.run_etl` against Neon; that pipeline is a separate, smaller CSV-driven demo dataset for Sprint 3/6, and layering it on top of the seed data risks duplicate/conflicting rows rather than adding anything the seeds don't already cover.

```bash
psql "postgresql://<user>:<password>@<endpoint>.<region>.aws.neon.tech/<dbname>?sslmode=require" -f database/run_all.sql
psql "postgresql://<user>:<password>@<endpoint>.<region>.aws.neon.tech/<dbname>?sslmode=require" -f analytics/sql/run_all.sql
```

**Heads up:** the seed dataset (500 orders, ~$996K revenue) is noticeably larger than the ~30-order, $82K dataset you may have seen in earlier local demos — that smaller number reflects this project's local database's own accumulated history across many sprint sessions, not what `database/run_all.sql` produces on a truly fresh database today. A fresh Neon project (or a freshly rebuilt local one) will show the larger, current seed numbers — both are legitimate; they're just not the same database.

## 3. Import the project into Vercel

1. Go to [vercel.com/new](https://vercel.com/new) and import the `ALISAIF849/Retail-IQ` GitHub repository.
2. Vercel auto-detects `api/main.py` as the FastAPI entrypoint (it matches one of Vercel's recognized Python entrypoint locations — no extra config needed) and resolves dependencies via `uv` against the root `pyproject.toml`'s `[project.dependencies]` (not `requirements.txt` — see that file's own comment on why a `[project]` table had to be added there).
3. **Don't deploy yet** — set the environment variables first (step 4), or the first deploy will fail the production-safety guard described below.

## 4. Environment variables (Vercel Project Settings → Environment Variables)

| Variable | Value | Why |
|---|---|---|
| `ENVIRONMENT` | `production` | Enables `configs/settings.py`'s startup guard (below) and switches `api/database.py` to `NullPool`, the right pairing with Neon's own pooler. |
| `DATABASE_URL` | Neon's **pooled** connection string from step 1 | Takes priority over the individual `POSTGRES_*` fields — see `configs/settings.py`. Already includes `?sslmode=require`, so `POSTGRES_SSLMODE` doesn't need to be set separately. |
| `SECRET_KEY` | Output of `python -c "import secrets; print(secrets.token_hex(32))"` | JWT signing secret. Must **not** be the repo's dev default — `configs/settings.py` refuses to start otherwise (see below). |
| `JWT_ALGORITHM` | `HS256` (optional — this is already the default) | |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` (optional — already the default) | |
| `GROQ_API_KEY` | Your Groq API key ([console.groq.com/keys](https://console.groq.com/keys)) | Powers `POST /api/v1/assistant/ask` (see `docs/API.md`). Without it, that one endpoint returns `502` on the LLM call, but the connection is not made until that endpoint is called, so it's safe to add later — no build-time coupling. |

**Why `POSTGRES_PASSWORD` doesn't need to be set:** `configs/settings.py`'s production guard normally rejects `ENVIRONMENT=production` if `POSTGRES_PASSWORD` is still its insecure development default — but that check is skipped whenever `DATABASE_URL` is set, since in that case `POSTGRES_PASSWORD` is simply unused (the real credentials live inside `DATABASE_URL`). Flagging it anyway would have been a false positive blocking exactly this deployment path — found and fixed while wiring this up, not assumed.

## 5. Deploy

Click **Deploy**. Vercel builds and deploys automatically on this push and on every future push to the connected branch.

## 6. Verify

```bash
curl https://<your-project>.vercel.app/health
curl https://<your-project>.vercel.app/api/v1/reports/sales-summary
open https://<your-project>.vercel.app/docs
```

## Notes on serverless-specific behavior

- **Logging:** `configs/logging_config.py` writes to stdout unconditionally (Vercel's function log dashboard captures this) and now degrades gracefully instead of crashing if the deployment filesystem's `logs/` directory isn't writable — serverless platforms typically ship a read-only filesystem outside `/tmp`. This was a real gap found while preparing this guide: the original implementation would have raised on first request and taken the whole deployment down.
- **Connection pooling:** `api/database.py` uses `NullPool` when `ENVIRONMENT=production`, deferring pooling to Neon's own PgBouncer layer instead of layering SQLAlchemy's `QueuePool` on top of it in a short-lived function process.
- **Cold starts:** the deployed bundle still installs the full root `requirements.txt` (including packages `api/` itself never imports, like `pandas`'s heavier siblings pulled in only for `ml`/`ai`, which `.vercelignore` excludes from the bundle but not from `pip install`). This works reliably within Vercel's 500MB bundle limit but isn't the leanest possible setup — trimming `requirements.txt` to an API-only subset (mirroring `docker/api/requirements.txt`) is a reasonable future optimization, not done here to avoid introducing an unverified alternate dependency-resolution path.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Deploy succeeds but every request 500s | Schema not bootstrapped yet — run step 2. |
| `ValidationError` mentioning `SECRET_KEY` in the function logs | `SECRET_KEY` env var is unset or still the repo's dev default. |
| Connection errors under any real concurrency | Using Neon's **direct** (non-pooled) connection string instead of the pooled one — switch `DATABASE_URL` to the `-pooler` hostname. |
| `/docs` 404s | Confirm the deploy actually picked up `api/main.py` as the entrypoint — check the Vercel build logs for "Python" / FastAPI framework detection. |
