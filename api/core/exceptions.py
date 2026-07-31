"""Domain exceptions — raised by services, never by routers directly.

Routers never construct an HTTPException for a business-rule failure; they
let these propagate and rely on the exception handlers registered in
api/main.py to translate them into the right HTTP status code. That
separation is what keeps services testable without FastAPI/HTTP in the
picture at all (see tests/test_api_services.py, which imports and raises
these directly against fake repositories, no HTTP involved).
"""

from __future__ import annotations


class DomainError(Exception):
    """Base class for all api/ domain errors."""


class NotFoundError(DomainError):
    """The requested entity doesn't exist. -> 404."""


class DuplicateError(DomainError):
    """A uniqueness rule was violated (e.g. SKU already exists). -> 409."""


class AuthenticationError(DomainError):
    """Login failed (bad credentials) or a token is invalid/expired. -> 401."""


class AuthorizationError(DomainError):
    """Authenticated, but not permitted to perform this action. -> 403."""
