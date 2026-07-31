# docker/

**Sprint 2:** Postgres uses the official `postgres:16-alpine` image directly — no custom Dockerfile, configured entirely via the root [`docker-compose.yml`](../docker-compose.yml).

**Sprint 9 — Containerization:** added a custom Dockerfile for the FastAPI service (`api/api` → `docker/api/Dockerfile`), a scoped `docker/api/requirements.txt` (a lean runtime subset of the root `requirements.txt` — no dev tooling, no ML/AI stacks the API never imports), and full deployment tooling: `docker-compose.override.yml` (dev live-reload, auto-loaded), `docker-compose.prod.yml` (production overrides, applied explicitly), and [`DEPLOYMENT.md`](DEPLOYMENT.md) (environment variables, health checks, logging, secrets, backup/restore, troubleshooting).

```
docker/
├── DEPLOYMENT.md         -- full deployment guide (start here)
└── api/
    ├── Dockerfile          -- multi-stage build: builder (venv + deps) -> runtime (slim, non-root)
    └── requirements.txt    -- api/'s runtime-only dependency subset
```

See [`DEPLOYMENT.md`](DEPLOYMENT.md) for how to actually run any of this.
