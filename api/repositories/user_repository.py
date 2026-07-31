from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models.user import AppUser
from api.repositories.base import BaseRepository


class UserRepository(BaseRepository[AppUser]):
    model = AppUser

    def __init__(self, session: Session):
        super().__init__(session)

    def get_by_email(self, email: str) -> AppUser | None:
        stmt = select(AppUser).where(AppUser.email == email)
        return self.session.scalars(stmt).first()
