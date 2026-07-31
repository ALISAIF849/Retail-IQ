"""Authentication endpoints. Routers here do nothing but translate HTTP <->
service calls — no business logic lives in this file (see
api/services/auth_service.py for all of it).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from api.dependencies import get_auth_service, get_current_user
from api.models.user import AppUser
from api.schemas.auth import Token, UserCreate, UserRead
from api.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(data: UserCreate, service: AuthService = Depends(get_auth_service)) -> AppUser:
    return service.register(data)


@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    service: AuthService = Depends(get_auth_service),
) -> Token:
    # OAuth2PasswordRequestForm's field is named `username` per the OAuth2
    # spec, even though this app authenticates by email — Swagger UI's
    # "Authorize" button generates this exact form, so the field name isn't
    # ours to change.
    user = service.authenticate(form_data.username, form_data.password)
    access_token = service.create_token_for_user(user)
    return Token(access_token=access_token)


@router.get("/me", response_model=UserRead)
def read_current_user(current_user: AppUser = Depends(get_current_user)) -> AppUser:
    return current_user
