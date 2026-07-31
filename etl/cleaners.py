"""Cleaning: structural row-level cleanup with pandas, run before validation.

Cleaning handles what's cheap and mechanical to detect (a blank required
cell, an exact duplicate row) so the more expensive, rule-aware Pydantic
validation stage (validators.py) only has to reason about well-formed rows.
"""

from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)


def drop_missing_required(df: pd.DataFrame, required_columns: list[str]) -> pd.DataFrame:
    """Drop rows where any required column is null or an empty/whitespace string."""
    if df.empty:
        return df

    mask = pd.Series(True, index=df.index)
    for col in required_columns:
        is_missing = df[col].isna() | (df[col].astype(str).str.strip() == "")
        mask &= ~is_missing

    dropped = len(df) - mask.sum()
    if dropped:
        logger.warning(
            "Dropped %d row(s) missing a required value in %s", dropped, required_columns
        )
    return df[mask]


def drop_duplicates(df: pd.DataFrame, subset: list[str] | None = None) -> pd.DataFrame:
    """Drop exact duplicate rows (or duplicates on a natural-key subset), keeping the first."""
    if df.empty:
        return df

    deduped = df.drop_duplicates(subset=subset, keep="first")
    dropped = len(df) - len(deduped)
    if dropped:
        logger.warning("Dropped %d duplicate row(s)%s", dropped, f" on {subset}" if subset else "")
    return deduped


def strip_whitespace(df: pd.DataFrame) -> pd.DataFrame:
    """Strip leading/trailing whitespace from every string column."""
    df = df.copy()
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].apply(lambda v: v.strip() if isinstance(v, str) else v)
    return df


def clean(
    df: pd.DataFrame, required_columns: list[str], dedupe_subset: list[str] | None = None
) -> pd.DataFrame:
    """Run the full cleaning sequence: whitespace -> missing values -> duplicates."""
    df = strip_whitespace(df)
    df = drop_missing_required(df, required_columns)
    df = drop_duplicates(df, subset=dedupe_subset)
    return df
