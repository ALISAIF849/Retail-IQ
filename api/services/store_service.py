"""Store business logic.

close_store() deliberately calls analytics/sql/003_functions_and_procedures.sql's
sp_close_store procedure via a raw CALL instead of reimplementing "deactivate
the store AND deactivate every employee still assigned to it" here in
Python. That cascading business rule already exists, already tested
(Sprint 4), one layer down — duplicating it in the service layer would mean
two implementations of the same rule that could quietly drift apart.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import text

from api.core.exceptions import DuplicateError, NotFoundError
from api.database import engine
from api.models.store import Store
from api.repositories.store_repository import StoreRepository
from api.schemas.store import StoreCreate, StoreUpdate


class StoreService:
    def __init__(self, repository: StoreRepository):
        self.repository = repository

    def get(self, store_key: int) -> Store:
        store = self.repository.get(store_key)
        if store is None:
            raise NotFoundError(f"Store {store_key} not found")
        return store

    def list(self, skip: int = 0, limit: int = 100) -> list[Store]:
        return self.repository.list(skip, limit)

    def create(self, data: StoreCreate) -> Store:
        if self.repository.get_by_store_id(data.store_id) is not None:
            raise DuplicateError(f"A store with store_id {data.store_id!r} already exists")
        return self.repository.create(Store(**data.model_dump()))

    def update(self, store_key: int, data: StoreUpdate) -> Store:
        store = self.get(store_key)
        changes = data.model_dump(exclude_unset=True)
        return self.repository.update(store, changes)

    def close_store(self, store_key: int, close_date: date | None = None) -> Store:
        """sp_close_store contains its own internal COMMIT (Sprint 4,
        needed so it can run as an atomic unit independent of any caller's
        transaction). Calling it through the ORM Session's connection fails
        with "invalid transaction termination" — the Session always wraps
        execute() in its own transaction, and a procedure's internal COMMIT
        is only legal when the CALL is truly the top-level statement of its
        OWN transaction (see analytics/README.md's identical finding for
        the psql-multi-statement case; this is the same underlying rule
        hit from Python instead of psql). Fixed by running the CALL on a
        separate autocommit connection, entirely outside the Session's
        transaction, then refreshing the ORM object to see the committed
        change.
        """
        store = self.get(store_key)
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.execute(
                text("CALL retailiq.sp_close_store(:store_id, :close_date)"),
                {"store_id": store.store_id, "close_date": close_date or date.today()},
            )
        self.repository.session.refresh(store)
        return store
