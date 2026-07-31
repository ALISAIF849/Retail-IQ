"""ML-specific exceptions."""

from __future__ import annotations


class MLError(Exception):
    """Base class for all ML module errors."""


class InsufficientDataError(MLError):
    """Raised when there isn't enough data to train or evaluate a model
    meaningfully (e.g. fewer rows than the minimum a model requires). Caught
    at the train.py CLI level and reported as a skipped model, not a crash —
    "not enough data yet" is an expected state for a pilot-stage warehouse,
    not a bug.
    """
