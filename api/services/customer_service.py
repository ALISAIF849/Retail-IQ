"""Customer business logic.

update() is a plain in-place field edit on the current SCD2 row — it does
NOT expire the row and insert a new version the way
etl/loader.py::load_customer_scd2 does for ETL-sourced changes. That's a
deliberate scope boundary: an admin fixing a typo'd phone number through
this API is a correction, not a new "version" of the customer worth
tracking history for. If true SCD2 versioning ever needs to be triggered
from the API, it should call the same loader logic ETL uses, not
reimplement it here.
"""

from __future__ import annotations

from api.core.exceptions import DuplicateError, NotFoundError
from api.models.customer import Customer
from api.repositories.customer_repository import CustomerRepository
from api.schemas.customer import CustomerCreate, CustomerUpdate


class CustomerService:
    def __init__(self, repository: CustomerRepository):
        self.repository = repository

    def get(self, customer_key: int) -> Customer:
        customer = self.repository.get(customer_key)
        if customer is None:
            raise NotFoundError(f"Customer {customer_key} not found")
        return customer

    def list(self, skip: int = 0, limit: int = 100) -> list[Customer]:
        return self.repository.list(skip, limit)

    def create(self, data: CustomerCreate) -> Customer:
        if self.repository.get_by_customer_id(data.customer_id) is not None:
            raise DuplicateError(f"A customer with customer_id {data.customer_id!r} already exists")
        return self.repository.create(Customer(**data.model_dump()))

    def update(self, customer_key: int, data: CustomerUpdate) -> Customer:
        customer = self.get(customer_key)
        changes = data.model_dump(exclude_unset=True)
        return self.repository.update(customer, changes)

    def deactivate(self, customer_key: int) -> Customer:
        customer = self.get(customer_key)
        return self.repository.update(customer, {"is_active": False})
