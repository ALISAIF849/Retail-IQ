"""Product business logic. Routers never touch ProductRepository directly —
they only ever see this service, so uniqueness rules and not-found handling
live in exactly one place regardless of how many routers end up calling
into products (Sprint 8's AI assistant will be another caller, later).
"""

from __future__ import annotations

from api.core.exceptions import DuplicateError, NotFoundError
from api.models.product import Product
from api.repositories.product_repository import ProductRepository
from api.schemas.product import ProductCreate, ProductUpdate


class ProductService:
    def __init__(self, repository: ProductRepository):
        self.repository = repository

    def get(self, product_key: int) -> Product:
        product = self.repository.get(product_key)
        if product is None:
            raise NotFoundError(f"Product {product_key} not found")
        return product

    def list(self, skip: int = 0, limit: int = 100, category: str | None = None) -> list[Product]:
        if category is not None:
            return self.repository.list_by_category(category, skip, limit)
        return self.repository.list(skip, limit)

    def create(self, data: ProductCreate) -> Product:
        if self.repository.get_by_sku(data.sku) is not None:
            raise DuplicateError(f"A product with SKU {data.sku!r} already exists")
        if self.repository.get_by_product_id(data.product_id) is not None:
            raise DuplicateError(f"A product with product_id {data.product_id!r} already exists")
        return self.repository.create(Product(**data.model_dump()))

    def update(self, product_key: int, data: ProductUpdate) -> Product:
        product = self.get(product_key)
        changes = data.model_dump(exclude_unset=True)
        return self.repository.update(product, changes)

    def deactivate(self, product_key: int) -> Product:
        """The API's "delete" — see api/repositories/base.py's docstring for
        why this is a soft deactivation (is_active=False), not a row delete:
        a real DELETE would violate every fact_sales row that references
        this product_key via FK.
        """
        product = self.get(product_key)
        return self.repository.update(product, {"is_active": False})
