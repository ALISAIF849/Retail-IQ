from __future__ import annotations

from api.repositories.report_repository import ReportRepository


class ReportService:
    def __init__(self, repository: ReportRepository):
        self.repository = repository

    def sales_summary(self) -> dict:
        return self.repository.sales_summary()

    def top_products(self, limit: int = 10) -> list[dict]:
        return self.repository.top_products(limit)

    def revenue_by_category(self) -> list[dict]:
        return self.repository.revenue_by_category()

    def monthly_trend(self) -> list[dict]:
        return self.repository.monthly_trend()

    def revenue_by_store(self) -> list[dict]:
        return self.repository.revenue_by_store()
