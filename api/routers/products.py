"""Product CRUD endpoints. Reads are public (a product catalog is
browsable); writes require a logged-in user; deactivation (the API's
"delete" — see api/services/product_service.py) requires admin.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status

from api.dependencies import get_current_user, get_product_service, require_admin
from api.models.product import Product
from api.schemas.product import ProductCreate, ProductRead, ProductUpdate
from api.services.product_service import ProductService

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=list[ProductRead])
def list_products(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    category: str | None = None,
    service: ProductService = Depends(get_product_service),
) -> list[Product]:
    return service.list(skip=skip, limit=limit, category=category)


@router.get("/{product_key}", response_model=ProductRead)
def get_product(
    product_key: int, service: ProductService = Depends(get_product_service)
) -> Product:
    return service.get(product_key)


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(
    data: ProductCreate,
    service: ProductService = Depends(get_product_service),
    _current_user=Depends(get_current_user),
) -> Product:
    return service.create(data)


@router.put("/{product_key}", response_model=ProductRead)
def update_product(
    product_key: int,
    data: ProductUpdate,
    service: ProductService = Depends(get_product_service),
    _current_user=Depends(get_current_user),
) -> Product:
    return service.update(product_key, data)


@router.delete("/{product_key}", response_model=ProductRead)
def deactivate_product(
    product_key: int,
    service: ProductService = Depends(get_product_service),
    _current_user=Depends(require_admin),
) -> Product:
    return service.deactivate(product_key)
