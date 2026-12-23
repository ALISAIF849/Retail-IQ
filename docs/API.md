# API Reference

**Base URL:** `http://localhost:8000` (local/dev), prefix `/api/v1` for all business endpoints. See [`api/README.md`](../api/README.md) for the Clean Architecture behind this layer, and [`docker/DEPLOYMENT.md`](../docker/DEPLOYMENT.md) for how to run it.

## Live, interactive documentation

This table is a static reference. The authoritative, always-current documentation is the auto-generated OpenAPI schema — start the API and open:

| Docs | URL |
|---|---|
| Swagger UI (try requests in-browser) | `http://localhost:8000/docs` |
| ReDoc (read-only reference) | `http://localhost:8000/redoc` |
| Raw OpenAPI schema | `http://localhost:8000/openapi.json` |

## Authentication

Requests that create/update/delete resources require a JWT bearer token. Obtain one via `/auth/login`, then send it as `Authorization: Bearer <token>` on subsequent requests. Tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES` (default 60 — see `.env.example`).

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | None (public) | Create a new user account. Always creates role `staff` — nobody can self-register as `admin`. |
| `POST` | `/api/v1/auth/login` | None (public) | OAuth2 password grant (form-encoded `username`/`password` — `username` is the OAuth2 spec's field name; this API authenticates by email). Returns a bearer token. |
| `GET` | `/api/v1/auth/me` | Bearer token | Returns the current authenticated user. |

```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "Str0ngPassw0rd!", "full_name": "Jane Doe"}'

curl -X POST http://localhost:8000/api/v1/auth/login \
  -d "username=user@example.com&password=Str0ngPassw0rd!"
# => {"access_token": "...", "token_type": "bearer"}
```

## Products

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/products` | None (public) | List products. Query params: `skip`, `limit` (max 500), `category`. |
| `GET` | `/api/v1/products/{product_key}` | None (public) | Get one product. `404` if not found. |
| `POST` | `/api/v1/products` | Bearer token | Create a product. `409` on duplicate SKU. |
| `PUT` | `/api/v1/products/{product_key}` | Bearer token | Partial update — only fields sent are changed. |
| `DELETE` | `/api/v1/products/{product_key}` | Bearer token, **admin role** | Deactivates (soft-delete: `is_active = false`), never a hard delete. |

## Customers

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/customers` | None (public) | List customers. Query params: `skip`, `limit`. |
| `GET` | `/api/v1/customers/{customer_key}` | None (public) | Get one customer. |
| `POST` | `/api/v1/customers` | Bearer token | Create a customer. |
| `PUT` | `/api/v1/customers/{customer_key}` | Bearer token | Partial update — an in-place correction, deliberately **not** a new SCD2 version (see `api/README.md`). |
| `DELETE` | `/api/v1/customers/{customer_key}` | Bearer token, **admin role** | Deactivates. |

## Stores

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/stores` | None (public) | List stores. |
| `GET` | `/api/v1/stores/{store_key}` | None (public) | Get one store. |
| `POST` | `/api/v1/stores` | Bearer token | Create a store. |
| `PUT` | `/api/v1/stores/{store_key}` | Bearer token | Partial update. |
| `POST` | `/api/v1/stores/{store_key}/close` | Bearer token, **admin role** | Business **action**, not a field update — calls Sprint 4's `sp_close_store` procedure (cascades to deactivate the store's employees). Optional body: `{"close_date": "YYYY-MM-DD"}`, defaults to today. |

## Reports (read-only, over the analytics layer)

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/reports/sales-summary` | None (public) | Headline KPIs: total orders, revenue, average order value, gross margin, gross margin %. |
| `GET` | `/api/v1/reports/top-products` | None (public) | Top products by revenue. Query param: `limit` (default 10, max 100). |
| `GET` | `/api/v1/reports/revenue-by-category` | None (public) | Revenue and units sold, grouped by product category. |
| `GET` | `/api/v1/reports/monthly-trend` | None (public) | Orders and revenue, grouped by year/month. |
| `GET` | `/api/v1/reports/revenue-by-store` | None (public) | Revenue grouped by store and region. |

## AI Assistant (Sprint 8 + Sprint 11 integration)

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/assistant/ask` | None (public) | Body: `{"question": "..."}`. Returns generated SQL, the query result, and a plain-English insight — see [`ai/README.md`](../ai/README.md) for the pipeline. **Stateless**: no conversation memory across requests (unlike `ai/cli.py`'s REPL). Returns `501` if the deployment doesn't have `ai/`'s dependencies installed (e.g. the lean Docker image — see `docker/api/Dockerfile`); `502` if the LLM provider (Groq) call fails; `400` if the generated SQL fails the read-only safety check. |

```bash
curl -X POST http://localhost:8000/api/v1/assistant/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Which region has the highest revenue?"}'
```

## Health

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/` | None | Redirects to `/docs` so the bare deployment URL isn't a 404. Not in the OpenAPI schema. |
| `GET` | `/health` | None | Liveness check — `{"status": "ok"}`. No `/api/v1` prefix (used by Docker's `HEALTHCHECK` and orchestrators, not a business endpoint). |

## Error responses

Every non-2xx response is `{"detail": "..."}`. Status codes are mapped from domain exceptions in one place (`api/main.py`) — routers never construct an `HTTPException` themselves:

| Status | Meaning |
|---|---|
| `400` | Generic domain error (validation failure not covered by a more specific case) |
| `401` | Not authenticated, or invalid credentials |
| `403` | Authenticated but lacking the required role (e.g. a `staff` user calling an admin-only action) |
| `404` | Resource not found |
| `409` | Conflict — duplicate unique field (SKU, email, etc.) |
| `422` | Request body failed Pydantic validation (missing/malformed fields) |
| `500` | Unhandled server error — logged with a full traceback server-side; the client only ever sees a generic message (see `api/main.py`'s exception handler docstring for why) |
