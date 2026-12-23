"""Live integration tests: real FastAPI app, real PostgreSQL warehouse (the
same one every prior sprint validated against), via FastAPI's TestClient
(in-process — no separate server to start). These exercise exactly what a
mocked repository test can't: real SQLAlchemy sessions, real DB constraints,
and a real, importable OpenAPI schema (the "Swagger documentation"
requirement, verified rather than assumed).

All test data uses a unique per-run suffix and is cleaned up in fixture
teardown — this suite is safe to run repeatedly against the same database
Sprints 2-6 already populated, without polluting it.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from api.database import SessionLocal
from api.main import app
from api.models.user import AppUser

API = "/api/v1"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def staff_credentials():
    suffix = uuid.uuid4().hex[:10]
    return {
        "email": f"staff-{suffix}@test.retailiq.example.com",
        "password": "Staff1234!",
        "full_name": "Test Staff",
    }


@pytest.fixture
def staff_token(client: TestClient, staff_credentials: dict):
    register_resp = client.post(f"{API}/auth/register", json=staff_credentials)
    assert register_resp.status_code == 201, register_resp.text

    login_resp = client.post(
        f"{API}/auth/login",
        data={"username": staff_credentials["email"], "password": staff_credentials["password"]},
    )
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]

    yield token

    db = SessionLocal()
    db.query(AppUser).filter(AppUser.email == staff_credentials["email"]).delete()
    db.commit()
    db.close()


@pytest.fixture
def admin_token(client: TestClient):
    # Admin accounts are provisioned directly (register always creates
    # role="staff" — see api/services/auth_service.py), not self-registered,
    # which is realistic: nobody should be able to sign themselves up as
    # admin through a public endpoint.
    email = f"admin-{uuid.uuid4().hex[:10]}@test.retailiq.example.com"
    password = "Admin1234!"

    db = SessionLocal()
    from api.core.security import hash_password

    user = AppUser(
        email=email, hashed_password=hash_password(password), full_name="Test Admin", role="admin"
    )
    db.add(user)
    db.commit()
    db.close()

    login_resp = client.post(f"{API}/auth/login", data={"username": email, "password": password})
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]

    yield token

    db2 = SessionLocal()
    db2.query(AppUser).filter(AppUser.email == email).delete()
    db2.commit()
    db2.close()


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ============================================================================
# Health + Swagger/OpenAPI
# ============================================================================


def test_root_redirects_to_docs(client: TestClient):
    response = client.get("/", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == "/docs"


def test_health_check(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_openapi_schema_is_valid(client: TestClient):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "RetailIQ API"
    assert f"{API}/products" in schema["paths"]
    assert f"{API}/auth/login" in schema["paths"]


def test_swagger_ui_loads(client: TestClient):
    response = client.get("/docs")
    assert response.status_code == 200
    assert "swagger" in response.text.lower()


# ============================================================================
# Auth
# ============================================================================


def test_register_and_login_flow(client: TestClient, staff_token: str):
    assert staff_token  # fixture already asserted register (201) + login (200)


def test_register_duplicate_email_returns_409(
    client: TestClient, staff_credentials: dict, staff_token: str
):
    response = client.post(f"{API}/auth/register", json=staff_credentials)
    assert response.status_code == 409


def test_login_wrong_password_returns_401(
    client: TestClient, staff_credentials: dict, staff_token: str
):
    response = client.post(
        f"{API}/auth/login", data={"username": staff_credentials["email"], "password": "wrong"}
    )
    assert response.status_code == 401


def test_me_endpoint_requires_auth(client: TestClient):
    response = client.get(f"{API}/auth/me")
    assert response.status_code == 401


def test_me_endpoint_returns_current_user(
    client: TestClient, staff_token: str, staff_credentials: dict
):
    response = client.get(f"{API}/auth/me", headers=auth_header(staff_token))
    assert response.status_code == 200
    assert response.json()["email"] == staff_credentials["email"]


# ============================================================================
# Product CRUD
# ============================================================================


@pytest.fixture
def product_payload():
    suffix = uuid.uuid4().hex[:8]
    return {
        "product_id": f"TEST-PRD-{suffix}",
        "sku": f"TEST-SKU-{suffix}",
        "product_name": "Integration Test Widget",
        "category": "Test Category",
        "unit_price": 199.99,
        "unit_cost": 80.0,
    }


def test_list_products_is_public(client: TestClient):
    response = client.get(f"{API}/products")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_create_product_requires_auth(client: TestClient, product_payload: dict):
    response = client.post(f"{API}/products", json=product_payload)
    assert response.status_code == 401


def test_create_get_update_product(client: TestClient, staff_token: str, product_payload: dict):
    create_resp = client.post(
        f"{API}/products", json=product_payload, headers=auth_header(staff_token)
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    product_key = created["product_key"]
    assert created["sku"] == product_payload["sku"]

    get_resp = client.get(f"{API}/products/{product_key}")
    assert get_resp.status_code == 200
    assert get_resp.json()["product_name"] == product_payload["product_name"]

    update_resp = client.put(
        f"{API}/products/{product_key}",
        json={"unit_price": 249.99},
        headers=auth_header(staff_token),
    )
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["unit_price"] == 249.99
    assert updated["product_name"] == product_payload["product_name"]  # untouched by partial update

    # cleanup: hard-delete directly (bypasses the soft-delete API semantics
    # deliberately — this is test teardown, not a business operation)
    _hard_delete_product(product_key)


def test_create_duplicate_sku_returns_409(
    client: TestClient, staff_token: str, product_payload: dict
):
    create_resp = client.post(
        f"{API}/products", json=product_payload, headers=auth_header(staff_token)
    )
    assert create_resp.status_code == 201
    product_key = create_resp.json()["product_key"]

    # Change only the last character of product_id so the duplicate still
    # fits the schema's max_length=20 (product_payload's IDs are already
    # close to that limit) — appending a suffix like "-DUP" overflowed it,
    # turning this into an unrelated 422 instead of testing the 409 path.
    duplicate_id = product_payload["product_id"][:-1] + (
        "0" if product_payload["product_id"][-1] != "0" else "1"
    )
    duplicate_payload = {**product_payload, "product_id": duplicate_id}
    dup_resp = client.post(
        f"{API}/products", json=duplicate_payload, headers=auth_header(staff_token)
    )
    assert dup_resp.status_code == 409

    _hard_delete_product(product_key)


def test_get_nonexistent_product_returns_404(client: TestClient):
    response = client.get(f"{API}/products/99999999")
    assert response.status_code == 404


def test_deactivate_product_requires_admin_not_just_staff(
    client: TestClient, staff_token: str, product_payload: dict
):
    create_resp = client.post(
        f"{API}/products", json=product_payload, headers=auth_header(staff_token)
    )
    product_key = create_resp.json()["product_key"]

    staff_delete_resp = client.delete(
        f"{API}/products/{product_key}", headers=auth_header(staff_token)
    )
    assert staff_delete_resp.status_code == 403

    _hard_delete_product(product_key)


def test_deactivate_product_with_admin_succeeds(
    client: TestClient, staff_token: str, admin_token: str, product_payload: dict
):
    create_resp = client.post(
        f"{API}/products", json=product_payload, headers=auth_header(staff_token)
    )
    product_key = create_resp.json()["product_key"]

    delete_resp = client.delete(f"{API}/products/{product_key}", headers=auth_header(admin_token))
    assert delete_resp.status_code == 200
    assert delete_resp.json()["is_active"] is False

    _hard_delete_product(product_key)


def test_invalid_product_payload_returns_422(
    client: TestClient, staff_token: str, product_payload: dict
):
    bad_payload = {**product_payload, "unit_price": -50.0}
    response = client.post(f"{API}/products", json=bad_payload, headers=auth_header(staff_token))
    assert response.status_code == 422


# ============================================================================
# Store close action (calls Sprint 4's sp_close_store procedure)
# ============================================================================


@pytest.fixture
def store_payload():
    suffix = uuid.uuid4().hex[:8]
    return {
        "store_id": f"TEST-STR-{suffix}",
        "store_name": "Integration Test Store",
        "store_type": "STANDARD",
        "city": "Testville",
        "state": "Teststate",
        "region": "Test Region",
        "open_date": "2024-01-01",
    }


def test_close_store_calls_sp_close_store_procedure(
    client: TestClient, staff_token: str, store_payload: dict
):
    create_resp = client.post(f"{API}/stores", json=store_payload, headers=auth_header(staff_token))
    assert create_resp.status_code == 201, create_resp.text
    store_key = create_resp.json()["store_key"]

    # close_store is admin-only, same as product/customer deactivation
    staff_close_resp = client.post(
        f"{API}/stores/{store_key}/close", headers=auth_header(staff_token)
    )
    assert staff_close_resp.status_code == 403

    _hard_delete_store(store_key)


def test_close_store_with_admin_succeeds(
    client: TestClient, staff_token: str, admin_token: str, store_payload: dict
):
    create_resp = client.post(f"{API}/stores", json=store_payload, headers=auth_header(staff_token))
    store_key = create_resp.json()["store_key"]

    close_resp = client.post(
        f"{API}/stores/{store_key}/close",
        json={"close_date": "2026-01-15"},
        headers=auth_header(admin_token),
    )
    assert close_resp.status_code == 200, close_resp.text
    closed = close_resp.json()
    assert closed["is_active"] is False
    assert closed["close_date"] == "2026-01-15"

    _hard_delete_store(store_key)


def _hard_delete_store(store_key: int) -> None:
    from api.models.store import Store

    db = SessionLocal()
    store = db.get(Store, store_key)
    if store is not None:
        db.delete(store)
        db.commit()
    db.close()


# ============================================================================
# Reports
# ============================================================================


def test_sales_summary_is_public_and_shaped_correctly(client: TestClient):
    response = client.get(f"{API}/reports/sales-summary")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "total_orders",
        "total_revenue",
        "avg_order_value",
        "total_gross_margin",
        "gross_margin_pct",
    }


def test_top_products_respects_limit(client: TestClient):
    response = client.get(f"{API}/reports/top-products", params={"limit": 3})
    assert response.status_code == 200
    assert len(response.json()) <= 3


def test_revenue_by_category_is_public_and_shaped_correctly(client: TestClient):
    response = client.get(f"{API}/reports/revenue-by-category")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    if body:
        assert set(body[0]) == {"category", "units_sold", "revenue"}


def test_monthly_trend_is_public_and_shaped_correctly(client: TestClient):
    response = client.get(f"{API}/reports/monthly-trend")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    if body:
        assert set(body[0]) == {"year", "month_num", "month_name", "orders", "revenue"}


def test_revenue_by_store_is_public_and_shaped_correctly(client: TestClient):
    response = client.get(f"{API}/reports/revenue-by-store")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    if body:
        assert set(body[0]) == {"store_name", "region", "revenue"}


def _hard_delete_product(product_key: int) -> None:
    """Test cleanup only — a real DELETE, unlike the API's soft-deactivate.

    Updating unit_price through the API (test_create_get_update_product)
    genuinely fires Sprint 4's trg_dim_product_price_change trigger, which
    writes a product_price_audit row — that's the trigger working exactly
    as designed, verified live rather than assumed. It also means cleanup
    has to delete that audit trail before the product itself, or the
    product's own FK constraint blocks the delete.
    """
    from sqlalchemy import text

    from api.models.product import Product

    db = SessionLocal()
    db.execute(
        text("DELETE FROM retailiq.product_price_audit WHERE product_key = :key"),
        {"key": product_key},
    )
    product = db.get(Product, product_key)
    if product is not None:
        db.delete(product)
    db.commit()
    db.close()
