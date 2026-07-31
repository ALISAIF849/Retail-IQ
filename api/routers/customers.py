"""Customer CRUD endpoints. Same read/write/admin split as products.py —
see api/services/customer_service.py for why update() never creates a new
SCD2 version.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status

from api.dependencies import get_current_user, get_customer_service, require_admin
from api.models.customer import Customer
from api.schemas.customer import CustomerCreate, CustomerRead, CustomerUpdate
from api.services.customer_service import CustomerService

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("", response_model=list[CustomerRead])
def list_customers(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    service: CustomerService = Depends(get_customer_service),
) -> list[Customer]:
    return service.list(skip=skip, limit=limit)


@router.get("/{customer_key}", response_model=CustomerRead)
def get_customer(
    customer_key: int, service: CustomerService = Depends(get_customer_service)
) -> Customer:
    return service.get(customer_key)


@router.post("", response_model=CustomerRead, status_code=status.HTTP_201_CREATED)
def create_customer(
    data: CustomerCreate,
    service: CustomerService = Depends(get_customer_service),
    _current_user=Depends(get_current_user),
) -> Customer:
    return service.create(data)


@router.put("/{customer_key}", response_model=CustomerRead)
def update_customer(
    customer_key: int,
    data: CustomerUpdate,
    service: CustomerService = Depends(get_customer_service),
    _current_user=Depends(get_current_user),
) -> Customer:
    return service.update(customer_key, data)


@router.delete("/{customer_key}", response_model=CustomerRead)
def deactivate_customer(
    customer_key: int,
    service: CustomerService = Depends(get_customer_service),
    _current_user=Depends(require_admin),
) -> Customer:
    return service.deactivate(customer_key)
