# syntax=docker/dockerfile:1
#
# Multi-stage build for the RetailIQ FastAPI service (api/, Sprint 7).
#
# Stage 1 (builder) installs dependencies into an isolated venv, with build
# tools that never need to exist in the final image. Stage 2 (runtime)
# copies just that venv, plus the source api/ actually imports at runtime
# (api/, configs/, etl/ — see docker/README.md for why etl/ is included and
# ai/, ml/, analytics/, database/ are deliberately not), onto a slim base,
# and runs as a non-root user. Build context is the repo root — see
# docker-compose.yml's `build.context: .`.

FROM python:3.10-slim AS builder

WORKDIR /build

# gcc: psycopg2-binary ships prebuilt wheels for common platforms, but this
# keeps the build resilient on a platform where pip has to compile from
# source instead of finding a matching wheel.
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY docker/api/requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt


FROM python:3.10-slim AS runtime

# Non-root: a compromised dependency or a misbehaving request handler
# running as root has host-container-root privileges for no reason this
# app needs — a plain unprivileged user is the correct default.
RUN useradd --create-home --uid 1000 --shell /usr/sbin/nologin retailiq

WORKDIR /app
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY --from=builder /opt/venv /opt/venv

COPY api/ ./api/
COPY configs/ ./configs/
COPY etl/ ./etl/

RUN mkdir -p logs && chown -R retailiq:retailiq /app
USER retailiq

EXPOSE 8000

# Uses Python's stdlib rather than curl/wget specifically to avoid adding
# an extra apt package to the final image just for a health probe.
HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=3)" || exit 1

# No --reload and a single worker here — the sane, production-safe default
# for `docker build` used in isolation. docker-compose.override.yml adds
# --reload for local dev; docker-compose.prod.yml adds --workers for real
# deployments. See docker/DEPLOYMENT.md.
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
