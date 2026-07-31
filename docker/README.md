# docker/

**Postgres, Sprint 2:** uses the official `postgres:16-alpine` image directly — no custom Dockerfile needed, configured entirely via the root [`docker-compose.yml`](../docker-compose.yml).

**Expanded in Sprint 10:** this directory will gain a custom Dockerfile once there's an application image to build (the FastAPI service from Sprint 7), plus the full multi-service Compose setup and CI/CD integration.
