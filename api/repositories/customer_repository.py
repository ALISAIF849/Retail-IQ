"""Every read in this repository is scoped to is_current = TRUE — the API
should never surface a superseded SCD2 version as if it were a real,
addressable customer record. get()/list() override the generic base
specifically to enforce that, so it's impossible for a router to
accidentally bypass it by calling the generic method.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models.customer import Customer
from api.repositories.base import BaseRepository


class CustomerRepository(BaseRepository[Customer]):
    model = Customer

    def __init__(self, session: Session):
        super().__init__(session)

    def get(self, pk_value: int) -> Customer | None:
        stmt = select(Customer).where(
            Customer.customer_key == pk_value, Customer.is_current.is_(True)
        )
        return self.session.scalars(stmt).first()

    def list(self, skip: int = 0, limit: int = 100) -> list[Customer]:
        stmt = select(Customer).where(Customer.is_current.is_(True)).offset(skip).limit(limit)
        return list(self.session.scalars(stmt).all())

    def get_by_customer_id(self, customer_id: str) -> Customer | None:
        stmt = select(Customer).where(
            Customer.customer_id == customer_id, Customer.is_current.is_(True)
        )
        return self.session.scalars(stmt).first()
