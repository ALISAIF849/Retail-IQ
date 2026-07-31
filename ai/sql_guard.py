"""Validates that LLM-generated SQL is a single, read-only statement before
it's ever allowed to run against the real warehouse connection.

This is the one non-negotiable safety boundary in the whole ai/ module: an
LLM occasionally "being helpful" by adding an UPDATE, or a prompt-injection
attempt hidden in a user's question, must never reach the database. There is
no bypass flag and no "trust mode" — every generated statement passes
through here before execution, full stop.
"""

from __future__ import annotations

import re

from ai.exceptions import UnsafeSQLError

# Statement-type keywords that must never appear in generated SQL, even
# nested inside a CTE — a read-only analytics assistant has no legitimate
# reason to ever emit any of these.
_FORBIDDEN_KEYWORDS = (
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "TRUNCATE",
    "GRANT",
    "REVOKE",
    "CREATE",
    "CALL",
    "COPY",
    "VACUUM",
    "EXECUTE",
    "MERGE",
    "REFRESH",
)
_FORBIDDEN_PATTERN = re.compile(r"\b(" + "|".join(_FORBIDDEN_KEYWORDS) + r")\b", re.IGNORECASE)
_ALLOWED_START_PATTERN = re.compile(r"^\s*(SELECT|WITH)\b", re.IGNORECASE)
_COMMENT_PATTERN = re.compile(r"--[^\n]*|/\*.*?\*/", re.DOTALL)


def validate_read_only_sql(sql: str) -> str:
    """Return the cleaned statement if it's safe to run; raise otherwise.

    Deliberately conservative rather than clever: this doesn't attempt a
    full SQL parse (no new parser dependency), just three cheap, strict
    checks. A false rejection (safe SQL blocked) just means asking the
    question differently; a false acceptance (unsafe SQL let through) means
    a write against the production warehouse — the asymmetry is exactly why
    the checks err toward rejecting anything ambiguous.
    """
    if not sql or not sql.strip():
        raise UnsafeSQLError("Generated SQL was empty.")

    stripped = _COMMENT_PATTERN.sub(" ", sql).strip()
    # Allow (and drop) exactly one trailing semicolon; anything left after
    # that is a second statement, which is rejected outright below.
    if stripped.endswith(";"):
        stripped = stripped[:-1].rstrip()

    if ";" in stripped:
        raise UnsafeSQLError(
            "Generated SQL contains multiple statements — only a single "
            "SELECT/WITH statement is allowed."
        )

    if not _ALLOWED_START_PATTERN.match(stripped):
        raise UnsafeSQLError(
            "Generated SQL must start with SELECT or WITH — got: " f"{stripped[:40]!r}"
        )

    forbidden_match = _FORBIDDEN_PATTERN.search(stripped)
    if forbidden_match:
        raise UnsafeSQLError(
            f"Generated SQL contains a forbidden keyword: {forbidden_match.group(0).upper()}"
        )

    return stripped
