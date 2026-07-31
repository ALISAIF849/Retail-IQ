"""FastAPI dependency-injection wiring: routers ask for a *_service via
Depends(); this module is the only place that knows how to assemble a
service from a repository from a database session. Swapping a repository's
implementation (e.g. for a test double) only ever means overriding one of
these functions via app.dependency_overrides, never editing a router.
"""

from __future__ import annotations

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from api.core.exceptions import AuthorizationError
from api.database import get_db
from api.models.user import AppUser
from api.repositories.customer_repository import CustomerRepository
from api.repositories.product_repository import ProductRepository
from api.repositories.report_repository import ReportRepository
from api.repositories.store_repository import StoreRepository
from api.repositories.user_repository import UserRepository
from api.services.auth_service import AuthService
from api.services.customer_service import CustomerService
from api.services.product_service import ProductService
from api.services.report_service import ReportService
from api.services.store_service import StoreService

# tokenUrl is what Swagger UI's "Authorize" button POSTs to — must match
# the login route registered in api/routers/auth.py exactly.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_product_service(db: Session = Depends(get_db)) -> ProductService:
    return ProductService(ProductRepository(db))


def get_customer_service(db: Session = Depends(get_db)) -> CustomerService:
    return CustomerService(CustomerRepository(db))


def get_store_service(db: Session = Depends(get_db)) -> StoreService:
    return StoreService(StoreRepository(db))


def get_auth_service(db: Session = Depends(get_db)) -> AuthService:
    return AuthService(UserRepository(db))


def get_report_service(db: Session = Depends(get_db)) -> ReportService:
    return ReportService(ReportRepository(db))


def get_current_user(
    token: str = Depends(oauth2_scheme),
    auth_service: AuthService = Depends(get_auth_service),
) -> AppUser:
    """Resolves the JWT bearer token to a live, active user row on every
    request — the token only proves identity (see security.py), so
    authorization state (is_active, role) is always re-checked against the
    database rather than trusted from the token payload, which could be
    stale for the token's whole (up to 60-minute) lifetime otherwise.
    """
    return auth_service.get_user_from_token(token)


def require_admin(user: AppUser = Depends(get_current_user)) -> AppUser:
    if user.role != "admin":
        raise AuthorizationError("This action requires admin privileges")
    return user
