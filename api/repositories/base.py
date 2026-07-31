"""Generic CRUD repository — the only layer in this codebase that imports
SQLAlchemy's Session/select directly for app-level (non-ETL, non-ML) code.

``delete()`` here is a genuine hard delete. Products/Customers/Stores don't
actually want that (deleting a product a historical sale references would
break referential integrity) — that's a business decision, so it lives in
the SERVICE layer, which calls ``update(obj, {"is_active": False})``
instead of ``delete()``. The repository stays a dumb, honest, generic data
-access interface; deciding what "delete" means for a given entity is not
its job.
"""

from __future__ import annotations

from typing import Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

ModelType = TypeVar("ModelType")


class BaseRepository(Generic[ModelType]):
    model: type[ModelType]

    def __init__(self, session: Session):
        self.session = session

    def get(self, pk_value: int) -> ModelType | None:
        return self.session.get(self.model, pk_value)

    def list(self, skip: int = 0, limit: int = 100) -> list[ModelType]:
        stmt = select(self.model).offset(skip).limit(limit)
        return list(self.session.scalars(stmt).all())

    def create(self, obj: ModelType) -> ModelType:
        self.session.add(obj)
        self.session.commit()
        self.session.refresh(obj)
        return obj

    def update(self, obj: ModelType, changes: dict) -> ModelType:
        for field, value in changes.items():
            setattr(obj, field, value)
        self.session.commit()
        self.session.refresh(obj)
        return obj

    def delete(self, obj: ModelType) -> None:
        """Hard delete. See module docstring — app services generally
        should NOT call this for warehouse dimensions; it's here because a
        generic repository that can't delete isn't a CRUD repository, and
        some callers (e.g. tests cleaning up fixture data) legitimately do
        want a real delete.
        """
        self.session.delete(obj)
        self.session.commit()
