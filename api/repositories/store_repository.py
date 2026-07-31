from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models.store import Store
from api.repositories.base import BaseRepository


class StoreRepository(BaseRepository[Store]):
    model = Store

    def __init__(self, session: Session):
        super().__init__(session)

    def get_by_store_id(self, store_id: str) -> Store | None:
        stmt = select(Store).where(Store.store_id == store_id)
        return self.session.scalars(stmt).first()
