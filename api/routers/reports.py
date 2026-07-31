"""Read-only reporting endpoints over the analytics layer. Public reads,
same as the catalog GET endpoints — these expose aggregates, not any single
customer's private data.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from api.dependencies import get_report_service
from api.schemas.report import SalesSummary, TopProduct
from api.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/sales-summary", response_model=SalesSummary)
def sales_summary(service: ReportService = Depends(get_report_service)) -> dict:
    return service.sales_summary()


@router.get("/top-products", response_model=list[TopProduct])
def top_products(
    limit: int = Query(default=10, ge=1, le=100),
    service: ReportService = Depends(get_report_service),
) -> list[dict]:
    return service.top_products(limit=limit)
