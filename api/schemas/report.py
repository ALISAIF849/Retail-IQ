"""Pydantic schemas for read-only reporting endpoints (api/routers/reports.py).

These wrap analytics/'s SQL layer (Sprint 4), not the ORM models above —
reporting is aggregation over fact tables, which is exactly what
api/repositories/report_repository.py runs as raw SQL rather than forcing
through ORM query-building.
"""

from __future__ import annotations

from pydantic import BaseModel


class SalesSummary(BaseModel):
    total_orders: int
    total_revenue: float
    avg_order_value: float
    total_gross_margin: float
    gross_margin_pct: float


class TopProduct(BaseModel):
    product_id: str
    product_name: str
    category: str
    units_sold: int
    revenue: float


class CategoryRevenue(BaseModel):
    category: str
    units_sold: int
    revenue: float


class MonthlyRevenue(BaseModel):
    year: int
    month_num: int
    month_name: str
    orders: int
    revenue: float


class StoreRevenue(BaseModel):
    store_name: str
    region: str
    revenue: float
