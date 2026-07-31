"""Unit tests for the service layer using FAKE in-memory repositories — no
database involved at all. This is the payoff of the repository pattern
(api/repositories/base.py): a service only ever calls repository methods,
never SQLAlchemy directly, so a fake with the same method signatures is a
complete stand-in.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from api.core.exceptions import DuplicateError, NotFoundError
from api.schemas.product import ProductCreate, ProductUpdate
from api.services.product_service import ProductService


@dataclass
class FakeProduct:
    product_key: int
    product_id: str
    sku: str
    product_name: str
    category: str
    unit_price: float
    unit_cost: float
    subcategory: str | None = None
    brand: str | None = None
    size: str | None = None
    color: str | None = None
    is_active: bool = True


class FakeProductRepository:
    """Duck-types api.repositories.product_repository.ProductRepository's
    interface with a plain dict — no Session, no engine, no Postgres."""

    def __init__(self):
        self._by_key: dict[int, FakeProduct] = {}
        self._next_key = 1

    def get(self, pk_value: int) -> FakeProduct | None:
        return self._by_key.get(pk_value)

    def list(self, skip: int = 0, limit: int = 100) -> list[FakeProduct]:
        return list(self._by_key.values())[skip : skip + limit]

    def list_by_category(self, category: str, skip: int = 0, limit: int = 100) -> list[FakeProduct]:
        matches = [p for p in self._by_key.values() if p.category == category]
        return matches[skip : skip + limit]

    def get_by_sku(self, sku: str) -> FakeProduct | None:
        return next((p for p in self._by_key.values() if p.sku == sku), None)

    def get_by_product_id(self, product_id: str) -> FakeProduct | None:
        return next((p for p in self._by_key.values() if p.product_id == product_id), None)

    def create(self, obj) -> FakeProduct:
        product = FakeProduct(
            product_key=self._next_key,
            product_id=obj.product_id,
            sku=obj.sku,
            product_name=obj.product_name,
            category=obj.category,
            unit_price=obj.unit_price,
            unit_cost=obj.unit_cost,
            subcategory=obj.subcategory,
            brand=obj.brand,
            size=obj.size,
            color=obj.color,
            is_active=obj.is_active,
        )
        self._by_key[self._next_key] = product
        self._next_key += 1
        return product

    def update(self, obj: FakeProduct, changes: dict) -> FakeProduct:
        for field_name, value in changes.items():
            setattr(obj, field_name, value)
        return obj


@pytest.fixture
def product_service() -> ProductService:
    return ProductService(FakeProductRepository())


def _create_data(**overrides) -> ProductCreate:
    kwargs = {
        "product_id": "PRD-1",
        "sku": "SKU-1",
        "product_name": "Widget",
        "category": "Misc",
        "unit_price": 100.0,
        "unit_cost": 40.0,
    }
    kwargs.update(overrides)
    return ProductCreate(**kwargs)


def test_create_product_succeeds(product_service: ProductService):
    product = product_service.create(_create_data())
    assert product.product_key == 1
    assert product.sku == "SKU-1"


def test_create_product_rejects_duplicate_sku(product_service: ProductService):
    product_service.create(_create_data())
    with pytest.raises(DuplicateError, match="SKU"):
        product_service.create(_create_data(product_id="PRD-2"))


def test_create_product_rejects_duplicate_product_id(product_service: ProductService):
    product_service.create(_create_data())
    with pytest.raises(DuplicateError, match="product_id"):
        product_service.create(_create_data(sku="SKU-2"))


def test_get_missing_product_raises_not_found(product_service: ProductService):
    with pytest.raises(NotFoundError):
        product_service.get(9999)


def test_update_product_applies_only_provided_fields(product_service: ProductService):
    product = product_service.create(_create_data())
    updated = product_service.update(product.product_key, ProductUpdate(unit_price=150.0))
    assert updated.unit_price == 150.0
    assert updated.product_name == "Widget"  # untouched


def test_update_missing_product_raises_not_found(product_service: ProductService):
    with pytest.raises(NotFoundError):
        product_service.update(9999, ProductUpdate(unit_price=1.0))


def test_deactivate_product_sets_is_active_false(product_service: ProductService):
    product = product_service.create(_create_data())
    deactivated = product_service.deactivate(product.product_key)
    assert deactivated.is_active is False
