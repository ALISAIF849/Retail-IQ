# api/

**Sprint 7 — FastAPI Backend**

Clean Architecture backend over the RetailIQ warehouse: JWT-authenticated CRUD for products/customers/stores, plus read-only reporting endpoints over the analytics layer (Sprint 4). No AI integration yet (Sprint 8).

## Architecture

```
Request
   │
   ▼
┌─────────┐   HTTP only: parse request, call service, shape response
│ Router  │   (api/routers/*.py)
└────┬────┘
     ▼
┌─────────┐   Business rules: uniqueness checks, auth logic, orchestration
│ Service │   (api/services/*.py) — raises DomainError subclasses, never HTTPException
└────┬────┘
     ▼
┌────────────┐  Data access: the only layer that imports SQLAlchemy Session/select
│ Repository │  (api/repositories/*.py)
└────┬───────┘
     ▼
┌─────────┐   SQLAlchemy ORM declarative models, mapped onto Sprint 2's existing tables
│  Model  │   (api/models/*.py)
└─────────┘
```

Each layer only calls the one directly below it. `api/schemas/*.py` (Pydantic) are the DTOs crossing the router boundary — ORM models never leave the repository layer, and routers never see a raw SQLAlchemy object escape into a response without going through a `response_model`.

**Why this pays off, concretely:** `tests/test_api_services.py` unit-tests `ProductService`'s uniqueness/not-found logic using a **fake in-memory repository** with the same method signatures as the real one — no database, no SQLAlchemy, no FastAPI. That's only possible because the service never imports anything below the repository interface.

## Running it

```bash
uvicorn api.main:app --reload
# Swagger UI:  http://127.0.0.1:8000/docs
# ReDoc:       http://127.0.0.1:8000/redoc
# OpenAPI:     http://127.0.0.1:8000/openapi.json
```

## Design decisions

### SQLAlchemy ORM here, Core in etl/ — a deliberate reversal

Sprint 3's ETL used Core (reflected `Table` objects, `INSERT ... ON CONFLICT DO UPDATE`) because batch-loading thousands of rows is exactly what Core's bulk-statement model is built for. This API does the opposite for the same underlying reason: a request mutates one row at a time, which is exactly what the ORM's unit-of-work/session model is built for. Same principle, opposite conclusion, because the workload is opposite.

### A new `app_users` table, not `dim_employee`/`dim_customer`

API login accounts are an application concern (who can call this API), not a warehouse dimension (a business entity the warehouse tracks for analytics). See `database/sql/007_create_api_users.sql`.

### Customer `PUT` never creates a new SCD2 version

Sprint 2/3's SCD2 versioning is triggered by ETL detecting a real source-system change. An admin editing a customer's phone number through this API is a correction, not a new "version" worth tracking history for — `CustomerService.update()` is a plain in-place field edit. If the API ever needs to trigger true SCD2 versioning, it should call `etl/loader.py::load_customer_scd2` directly, not reimplement it.

### Soft delete lives in the service layer, not the repository

`BaseRepository.delete()` is a genuine hard delete — a real DELETE would violate FK constraints from every fact table row referencing a product/customer/store. `ProductService.deactivate()` (and the customer/store equivalents) call `repository.update(obj, {"is_active": False})` instead. The repository stays a dumb, honest, generic CRUD interface; deciding what "delete" means for a given entity is a business decision that belongs in the service layer.

### `sp_close_store` is called, not reimplemented

`StoreService.close_store()` calls Sprint 4's `sp_close_store` procedure via a raw `CALL` rather than reimplementing "deactivate the store and cascade-deactivate its employees" in Python — that cascading rule already exists, one layer down, already tested. Two implementations of the same business rule is exactly how they quietly drift apart.

### JWT: the token proves identity, not authorization

`create_access_token`'s payload carries `sub` (email) and an optional `role` claim, but `get_current_user` (api/dependencies.py) re-looks-up the user from the database on every request rather than trusting the token's role claim. A token can live up to `access_token_expire_minutes` (default 60); trusting a role embedded in it would mean a deactivated or demoted user keeps their old privileges until the token expires.

## Real bugs found by running this against a real database

Every prior sprint validated against real tools instead of trusting code that "looks correct" — this sprint found two genuine issues that pure unit tests (with fakes/mocks) would not have caught:

### 1. `server_default` omitted from every `created_at`/`updated_at` ORM column

All four ORM models (`Product`, `Customer`, `Store`, `AppUser`) originally declared `created_at: Mapped[datetime]` with no default at all. The database columns have `DEFAULT now()` (Sprint 2/7 DDL) — but the ORM has no way to know that unless told. Without `server_default=func.now()`, SQLAlchemy sent an **explicit `NULL`** for any unset `created_at`/`updated_at`, which hit the `NOT NULL` constraint:

```
sqlalchemy.exc.IntegrityError: (psycopg2.errors.NotNullViolation)
null value in column "created_at" of relation "app_users" violates not-null constraint
```

Fixed by adding `server_default=func.now()` (and `func.current_date()` for `dim_customer.effective_date`) to every affected column — this tells SQLAlchemy to omit the column from the `INSERT` entirely and let PostgreSQL's own default fire. This surfaced on the very first real insert (registering a test user), not from reading the model.

### 2. `sp_close_store`'s internal `COMMIT` inside an ORM session's transaction

Sprint 4's `analytics/README.md` already documented that `sp_close_store` fails with `invalid transaction termination` when called from inside a multi-statement `psql` invocation — its internal `COMMIT` is only legal when the `CALL` is the true top-level statement of its own transaction. The exact same error resurfaced here, for the same reason, when called through the ORM Session's connection (the Session always wraps `execute()` in its own transaction). Fixed by running the `CALL` on a separate connection in `AUTOCOMMIT` isolation mode, entirely outside the Session's transaction, then `session.refresh()`-ing the ORM object to see the committed change. See `api/services/store_service.py`'s docstring.

Both were found by writing the corresponding integration test (`tests/test_api_integration.py`) and running it against the real warehouse — not by re-reading the code.

## Testing

Four layers, matching the architecture:

| File | Tests | Database? |
|---|---|---|
| `tests/test_api_security.py` | Password hashing, JWT create/decode/expiry | No |
| `tests/test_api_schemas.py` | Pydantic validation rules (prices, enums, email) | No |
| `tests/test_api_services.py` | Service business logic via a **fake** in-memory repository | No |
| `tests/test_api_integration.py` | Full HTTP request/response cycle via FastAPI's `TestClient`, against the real warehouse | **Yes** |

```bash
pytest tests/test_api_*.py -q
pytest --cov=api --cov-report=term-missing
```

The integration suite creates its own uniquely-suffixed test data (products, stores, users) and cleans it up in fixture teardown — safe to run repeatedly against the same database every prior sprint populated, without polluting it.

## Common mistakes this design avoids

- A service importing `sqlalchemy.select` directly — that's exactly what makes it untestable without a real database.
- A router catching `NotFoundError` and constructing an `HTTPException` itself — scattering HTTP-status knowledge across every router instead of in one place (`api/main.py`'s exception handlers).
- Trusting a JWT's embedded role claim instead of re-checking the database on every request.
- A `PUT` schema without `exclude_unset` semantics — silently overwriting fields the client never mentioned with `None`.
- Reimplementing a cascading business rule (store closure) in a new layer instead of calling the one place it already exists.
- An ORM model that "looks complete" but was never actually used to perform a real `INSERT` before being called done.

## Interview questions this sprint prepares you for

1. "Walk me through Clean Architecture / layered architecture in a backend service — what does each layer know about, and what does it not know about?"
2. "Why would a service raise a plain Python exception instead of an HTTPException directly?"
3. "How do you unit-test business logic that depends on a database, without a database?"
4. "What's the difference between authentication and authorization, and where does each belong in a JWT-based API?"
5. "Why might an ORM model 'look correct' but still fail on its first real insert?" — server-side vs. client-side defaults.
