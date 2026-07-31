"""ETL-specific exceptions.

Distinct exception types let ``pipeline.py`` decide what's fatal (the source
CSV is missing entirely -> abort the run) versus what's a per-record problem
that should be logged and quarantined rather than crashing the batch.
"""

from __future__ import annotations


class ETLError(Exception):
    """Base class for all ETL errors."""


class ExtractionError(ETLError):
    """Raised when a source file can't be read at all — fatal for that entity's run."""


class DataQualityError(ETLError):
    """Raised for a single record that fails a business rule during transform
    (e.g. a fact row references a dimension natural key that doesn't exist
    yet). Caught per-record by the pipeline and quarantined, not fatal.
    """
