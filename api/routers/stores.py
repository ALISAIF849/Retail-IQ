"""Store CRUD endpoints, plus a POST .../close action endpoint that calls
Sprint 4's sp_close_store procedure (see api/services/store_service.py) —
a deliberate example of an endpoint that's a business ACTION, not a plain
field update, and is modeled as its own route rather than overloaded onto
PUT.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from api.dependencies import get_current_user, get_store_service, require_admin
from api.models.store import Store
from api.schemas.store import StoreCreate, StoreRead, StoreUpdate
from api.services.store_service import StoreService

router = APIRouter(prefix="/stores", tags=["Stores"])


class StoreCloseRequest(BaseModel):
    close_date: date | None = None


@router.get("", response_model=list[StoreRead])
def list_stores(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    service: StoreService = Depends(get_store_service),
) -> list[Store]:
    return service.list(skip=skip, limit=limit)


@router.get("/{store_key}", response_model=StoreRead)
def get_store(store_key: int, service: StoreService = Depends(get_store_service)) -> Store:
    return service.get(store_key)


@router.post("", response_model=StoreRead, status_code=status.HTTP_201_CREATED)
def create_store(
    data: StoreCreate,
    service: StoreService = Depends(get_store_service),
    _current_user=Depends(get_current_user),
) -> Store:
    return service.create(data)


@router.put("/{store_key}", response_model=StoreRead)
def update_store(
    store_key: int,
    data: StoreUpdate,
    service: StoreService = Depends(get_store_service),
    _current_user=Depends(get_current_user),
) -> Store:
    return service.update(store_key, data)


@router.post("/{store_key}/close", response_model=StoreRead)
def close_store(
    store_key: int,
    body: StoreCloseRequest | None = None,
    service: StoreService = Depends(get_store_service),
    _current_user=Depends(require_admin),
) -> Store:
    close_date = body.close_date if body is not None else None
    return service.close_store(store_key, close_date)
