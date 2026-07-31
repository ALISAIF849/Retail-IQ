"""Read-only reporting queries — raw SQL via SQLAlchemy Core (`text()`), not
the ORM. Aggregation across fact tables doesn't map naturally onto
ORM query-building, and there's no entity being persisted here to justify
the ORM's unit-of-work machinery — same reasoning etl/loader.py and
ml/data_access.py already used for their own read/write SQL.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session


class ReportRepository:
    def __init__(self, session: Session):
        self.session = session

    def sales_summary(self) -> dict:
        sql = text(
            """
            SELECT
                COUNT(DISTINCT fs.sale_id) AS total_orders,
                COALESCE(SUM(fs.total_amount), 0) AS total_revenue,
                COALESCE(SUM(fs.total_amount) / NULLIF(COUNT(DISTINCT fs.sale_id), 0), 0)
                    AS avg_order_value,
                COALESCE(SUM((fs.unit_price - p.unit_cost) * fs.quantity_sold), 0)
                    AS total_gross_margin
            FROM retailiq.fact_sales fs
            JOIN retailiq.dim_product p ON p.product_key = fs.product_key
            """
        )
        row = self.session.execute(sql).mappings().first()
        total_revenue = float(row["total_revenue"])
        total_gross_margin = float(row["total_gross_margin"])
        gross_margin_pct = (total_gross_margin / total_revenue) if total_revenue else 0.0

        return {
            "total_orders": row["total_orders"],
            "total_revenue": total_revenue,
            "avg_order_value": float(row["avg_order_value"]),
            "total_gross_margin": total_gross_margin,
            "gross_margin_pct": round(gross_margin_pct, 4),
        }

    def top_products(self, limit: int = 10) -> list[dict]:
        sql = text(
            """
            SELECT
                p.product_id,
                p.product_name,
                p.category,
                SUM(fs.quantity_sold) AS units_sold,
                SUM(fs.total_amount) AS revenue
            FROM retailiq.fact_sales fs
            JOIN retailiq.dim_product p ON p.product_key = fs.product_key
            GROUP BY p.product_id, p.product_name, p.category
            ORDER BY revenue DESC
            LIMIT :limit
            """
        )
        rows = self.session.execute(sql, {"limit": limit}).mappings().all()
        return [dict(row) for row in rows]
