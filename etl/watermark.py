"""Incremental-load watermark tracking (retailiq.etl_load_watermark).

Two functions: read the watermark left by the last successful run before
extracting, write a new one after loading. Together with idempotent upsert
(loader.py), this is what makes re-running the pipeline safe — a failed or
partial run simply doesn't advance the watermark, so the next run re-pulls
whatever wasn't confirmed loaded.
"""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)


def get_watermark(engine: Engine, entity_name: str) -> datetime | None:
    """Return the last successful run's watermark for an entity, or None
    (meaning: no prior successful run — do a full load).
    """
    query = text(
        "SELECT last_loaded_at FROM retailiq.etl_load_watermark "
        "WHERE entity_name = :entity_name AND last_run_status = 'SUCCESS'"
    )
    with engine.connect() as conn:
        row = conn.execute(query, {"entity_name": entity_name}).first()
    return row[0] if row else None


def set_watermark(
    engine: Engine,
    entity_name: str,
    last_loaded_at: datetime,
    rows_loaded: int,
    rows_quarantined: int,
    status: str,
) -> None:
    """Upsert the watermark row for an entity after a pipeline run."""
    stmt = text(
        """
        INSERT INTO retailiq.etl_load_watermark
            (entity_name, last_loaded_at, last_run_status,
             rows_loaded, rows_quarantined, updated_at)
        VALUES
            (:entity_name, :last_loaded_at, :status, :rows_loaded, :rows_quarantined, now())
        ON CONFLICT (entity_name) DO UPDATE SET
            last_loaded_at = EXCLUDED.last_loaded_at,
            last_run_status = EXCLUDED.last_run_status,
            rows_loaded = EXCLUDED.rows_loaded,
            rows_quarantined = EXCLUDED.rows_quarantined,
            updated_at = now()
        """
    )
    with engine.begin() as conn:
        conn.execute(
            stmt,
            {
                "entity_name": entity_name,
                "last_loaded_at": last_loaded_at,
                "status": status,
                "rows_loaded": rows_loaded,
                "rows_quarantined": rows_quarantined,
            },
        )
    logger.info(
        "Watermark updated: %s -> %s (%s, %d loaded, %d quarantined)",
        entity_name,
        last_loaded_at,
        status,
        rows_loaded,
        rows_quarantined,
    )
