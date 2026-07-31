"""Extraction: read a source CSV into a pandas DataFrame.

Source CSVs simulate extracts from an upstream operational system (POS,
CRM, inventory management) that lives outside this repository — in a real
deployment this module would be the only place that knows the source is
CSV at all; swapping it for an API or a source-database extractor later
would not require touching validate/clean/transform/load.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from etl.exceptions import ExtractionError

logger = logging.getLogger(__name__)


def extract_csv(file_path: Path) -> pd.DataFrame:
    """Read a CSV file into a DataFrame. Raises ExtractionError if it's missing."""
    if not file_path.exists():
        raise ExtractionError(f"Source file not found: {file_path}")

    # dtype=str deliberately disables pandas' automatic type inference. Left
    # to itself, pandas silently infers a column like postal_code as int64
    # because every value happens to look numeric — and Pydantic's `str`
    # fields then reject that int outright (unlike its `int`/`float` fields,
    # which do accept numeric strings). Reading everything as text and
    # letting Pydantic do all type coercion, consistently, in validators.py
    # is far more predictable than trusting pandas to guess correctly.
    df = pd.read_csv(file_path, dtype=str)
    # pandas represents missing cells as NaN (a float), which downstream
    # Pydantic validation doesn't treat as "field not provided" the way it
    # treats None. Normalizing here means every later stage only ever sees
    # real values or None, never NaN.
    df = df.where(pd.notnull(df), None)
    logger.info("Extracted %d rows from %s", len(df), file_path.name)
    return df


def filter_since_watermark(
    df: pd.DataFrame, watermark_column: str, since: pd.Timestamp | None
) -> pd.DataFrame:
    """Keep only rows updated after ``since`` (incremental extraction).

    ``since=None`` (no prior successful run recorded) means a full load —
    every row is kept.
    """
    if since is None:
        return df

    timestamps = pd.to_datetime(df[watermark_column])
    filtered = df[timestamps > since]
    logger.info(
        "Incremental filter on %s > %s: %d/%d rows kept",
        watermark_column,
        since,
        len(filtered),
        len(df),
    )
    return filtered
