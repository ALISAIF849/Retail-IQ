"""AI-module-specific exceptions."""

from __future__ import annotations


class AIError(Exception):
    """Base class for all ai/ module errors."""


class LLMRequestError(AIError):
    """Raised when a call to the LLM provider fails (network, auth, rate
    limit, or a refusal) — wraps the underlying SDK exception so callers
    depend on one error type regardless of provider.
    """


class UnsafeSQLError(AIError):
    """Raised when LLM-generated SQL fails the read-only safety check in
    ai/sql_guard.py. Never bypassed, never downgraded to a warning — the
    whole point of the guard is that generated SQL runs against the real
    warehouse connection with no human review in between.
    """


class SchemaIntrospectionError(AIError):
    """Raised when the warehouse schema can't be introspected (e.g. no DB
    connection) — the NL-to-SQL prompt has no schema to ground itself in, so
    generating anyway would just invite hallucinated table/column names.
    """
