"""Data access: pulls training data from the PostgreSQL warehouse.

Queries go directly against retailiq's fact/dim tables (via the same
SQLAlchemy engine etl.loader uses), not through analytics/'s views or
materialized views. That's a deliberate boundary, not an oversight — ML
needing different features than SQL/BI (rolling windows, per-customer
interaction matrices) shouldn't be constrained by what a view built for a
different audience happens to expose, and it keeps ml/ independently
runnable if the analytics layer's objects ever change shape.
"""

from __future__ import annotations

import logging
from datetime import date

import pandas as pd
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)


def get_weekly_demand(engine: Engine) -> pd.DataFrame:
    """Company-wide units sold and revenue, aggregated to ISO week grain.

    Week grain (not daily) deliberately — with ~30 total transactions spread
    over 6 months, a daily series is almost all zeros and not worth
    forecasting; weekly aggregation is the coarsest grain that still gives a
    meaningful, mostly-non-zero time series worth building a model on.
    """
    sql = """
        SELECT
            date_trunc('week', d.full_date)::date AS week_start,
            SUM(fs.quantity_sold) AS units_sold,
            SUM(fs.total_amount) AS revenue,
            COUNT(*) FILTER (WHERE d.is_holiday) AS holiday_days_in_week
        FROM retailiq.fact_sales fs
        JOIN retailiq.dim_date d ON d.date_key = fs.date_key
        GROUP BY date_trunc('week', d.full_date)
        ORDER BY week_start
    """
    df = pd.read_sql(sql, engine)
    logger.info("Pulled %d week(s) of demand history", len(df))
    return df


def get_customer_behavior(engine: Engine, as_of_date: date | None = None) -> pd.DataFrame:
    """One row per current customer: order/spend/return behavior as of a
    reference date.

    ``as_of_date`` defaults to CURRENT_DATE (real production behavior: "how
    do things look today") but can be pinned to a specific date — both for
    reproducible tests, and because backtesting a churn/segmentation model
    "as of N months ago" against what actually happened afterward is a
    standard, legitimate evaluation technique, not just a demo convenience.

    Used by both churn_prediction.py and customer_segmentation.py — the
    features those two models need overlap heavily (both are fundamentally
    "how has this customer behaved"), so this is computed once, here,
    instead of each model running a near-duplicate query.
    """
    reference = as_of_date if as_of_date is not None else date.today()
    sql = """
        SELECT
            c.customer_key,
            c.customer_id,
            c.loyalty_tier,
            (%(ref)s::date - c.registration_date) AS tenure_days,
            COALESCE(o.order_count, 0) AS frequency,
            COALESCE(o.total_spent, 0) AS monetary,
            COALESCE(o.avg_order_value, 0) AS avg_order_value,
            COALESCE(o.distinct_products, 0) AS distinct_products,
            COALESCE(r.return_count, 0) AS return_count,
            COALESCE(r.units_returned, 0) AS units_returned,
            (%(ref)s::date - o.last_order_date) AS recency_days
        FROM retailiq.dim_customer c
        LEFT JOIN (
            SELECT
                customer_key,
                COUNT(DISTINCT sale_id) AS order_count,
                SUM(total_amount) AS total_spent,
                SUM(total_amount) / NULLIF(COUNT(DISTINCT sale_id), 0) AS avg_order_value,
                COUNT(DISTINCT product_key) AS distinct_products,
                MAX(d.full_date) AS last_order_date
            FROM retailiq.fact_sales fs
            JOIN retailiq.dim_date d ON d.date_key = fs.date_key
            WHERE d.full_date <= %(ref)s::date
            GROUP BY customer_key
        ) o ON o.customer_key = c.customer_key
        LEFT JOIN (
            SELECT customer_key, COUNT(*) AS return_count, SUM(quantity_returned) AS units_returned
            FROM retailiq.fact_returns
            GROUP BY customer_key
        ) r ON r.customer_key = c.customer_key
        WHERE c.is_current
    """
    df = pd.read_sql(sql, engine, params={"ref": reference})
    logger.info("Pulled behavior data for %d current customer(s) as of %s", len(df), reference)
    return df


def get_customer_product_interactions(engine: Engine) -> pd.DataFrame:
    """One row per (customer, product) pair actually purchased, with total
    quantity — the interaction matrix recommendation_engine.py builds
    item-item similarity from.
    """
    sql = """
        SELECT customer_key, product_key, SUM(quantity_sold) AS total_quantity
        FROM retailiq.fact_sales
        GROUP BY customer_key, product_key
    """
    df = pd.read_sql(sql, engine)
    logger.info(
        "Pulled %d customer-product interaction(s) across %d customer(s), %d product(s)",
        len(df),
        df["customer_key"].nunique(),
        df["product_key"].nunique(),
    )
    return df


def get_product_catalog(engine: Engine) -> pd.DataFrame:
    """Product reference data (names/categories) for turning product_key
    results back into human-readable recommendations.
    """
    sql = """
        SELECT product_key, product_id, product_name, category
        FROM retailiq.dim_product
        WHERE is_active
    """
    return pd.read_sql(sql, engine)
