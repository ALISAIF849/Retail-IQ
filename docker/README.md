# docker/

**Introduced in:** Sprint 2 (first Dockerfile: PostgreSQL) and expanded in Sprint 10 (Docker Compose, CI/CD)

Will contain per-service Dockerfiles and the root `docker-compose.yml` will reference them once there's an actual service (PostgreSQL, in Sprint 2) to containerize. We do not add Docker Compose config for services that don't exist yet — an empty/placeholder compose file would just be noise.
