from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models.product import Product
from api.repositories.base import BaseRepository


class ProductRepository(BaseRepository[Product]):
    model = Product

    def __init__(self, session: Session):
        super().__init__(session)

    def get_by_product_id(self, product_id: str) -> Product | None:
        stmt = select(Product).where(Product.product_id == product_id)
        return self.session.scalars(stmt).first()

    def get_by_sku(self, sku: str) -> Product | None:
        stmt = select(Product).where(Product.sku == sku)
        return self.session.scalars(stmt).first()

    def list_by_category(self, category: str, skip: int = 0, limit: int = 100) -> list[Product]:
        stmt = select(Product).where(Product.category == category).offset(skip).limit(limit)
        return list(self.session.scalars(stmt).all())
