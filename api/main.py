"""FastAPI application factory and wiring root.

This is the only file that knows about HTTP status codes for domain
exceptions (services/repositories raise plain DomainError subclasses, never
HTTPException — see api/core/exceptions.py) and the only file that
assembles routers into the app. Run with:
    uvicorn api.main:app --reload
"""

from __future__ import annotations

import logging
import time

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from api.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    DomainError,
    DuplicateError,
    NotFoundError,
)
from api.routers import assistant, auth, customers, products, reports, stores
from configs.logging_config import setup_logging
from configs.settings import get_settings

setup_logging()
logger = logging.getLogger(__name__)

API_PREFIX = "/api/v1"

app = FastAPI(
    title="RetailIQ API",
    description=(
        "RetailIQ backend: JWT-authenticated CRUD over the product/customer/store "
        "catalog, plus read-only reporting endpoints over the analytics layer "
        "(Sprint 4). Clean Architecture: routers -> services -> repositories -> "
        "SQLAlchemy ORM models."
    ),
    version="0.1.0",
)

# The frontend/ dashboard (Sprint 11) is deployed on a different origin than
# this API, so browsers enforce CORS on every request it makes here. See
# configs/settings.py's cors_allowed_origins for why "*" is an acceptable
# default rather than a security gap: nothing behind this API relies on
# cookie-based auth, only header-based JWTs, which "*" doesn't weaken.
_cors_origins = [o.strip() for o in get_settings().cors_allowed_origins.split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Every request gets one log line: method, path, status, duration.
    Doesn't log request/response bodies — those can contain passwords
    (login) or PII (customer records), and a request log is not the place
    for either.
    """
    start = time.monotonic()
    response = await call_next(request)
    duration_ms = (time.monotonic() - start) * 1000
    logger.info(
        "%s %s -> %d (%.1fms)", request.method, request.url.path, response.status_code, duration_ms
    )
    return response


# --- Domain exception -> HTTP response mapping ---
# Registered most-specific-first is NOT required — Starlette dispatches by
# walking exc.__class__.__mro__ and using the most specific handler
# registered for any class in it, so NotFoundError (a DomainError subclass)
# always hits not_found_handler, never the generic domain_error_handler
# below it.


@app.exception_handler(NotFoundError)
async def not_found_handler(request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)})


@app.exception_handler(DuplicateError)
async def duplicate_handler(request: Request, exc: DuplicateError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc)})


@app.exception_handler(AuthenticationError)
async def authentication_handler(request: Request, exc: AuthenticationError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={"detail": str(exc)},
        headers={"WWW-Authenticate": "Bearer"},
    )


@app.exception_handler(AuthorizationError)
async def authorization_handler(request: Request, exc: AuthorizationError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"detail": str(exc)})


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    """Catch-all for any DomainError subclass added later without its own
    specific handler — a safety net, not the primary path."""
    logger.warning("Unmapped DomainError subclass %s: %s", type(exc).__name__, exc)
    return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Anything NOT a DomainError — a real bug, a DB connection drop, etc.
    Logged with the full traceback server-side (`exc_info=True` via
    `.exception()`), but the client only ever sees a generic message. Never
    return str(exc) here: that's exactly how internal details (table names,
    file paths, query fragments) leak to API clients.
    """
    logger.exception("Unhandled exception processing %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )


app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(products.router, prefix=API_PREFIX)
app.include_router(customers.router, prefix=API_PREFIX)
app.include_router(stores.router, prefix=API_PREFIX)
app.include_router(reports.router, prefix=API_PREFIX)
app.include_router(assistant.router, prefix=API_PREFIX)


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    """Send anyone who opens the bare deployment URL to the interactive docs.

    Without this the root returned FastAPI's default ``{"detail": "Not
    Found"}``, which reads as "the deployment is broken" to someone
    following the repo's website link — every real route lives under
    /api/v1, /health, or /docs.
    """
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["Health"], summary="Liveness check")
def health_check() -> dict:
    return {"status": "ok"}
