"""Introspects the live `retailiq` warehouse schema and renders it as text
the LLM can ground SQL generation in.

Why introspect instead of hand-maintaining a schema description: Sprint 2's
DDL is the single source of truth for table/column names, and any drift
between a hand-written description and the real schema would show up as
plausible-looking SQL against columns that don't exist. Reading the schema
live means the prompt is always accurate, even after a future sprint adds a
column.
"""

from __future__ import annotations

import logging

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from ai.exceptions import SchemaIntrospectionError

logger = logging.getLogger(__name__)

SCHEMA_NAME = "retailiq"

_COMMENT_SQL = """
    SELECT c.relname AS object_name, obj_description(c.oid) AS object_comment
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = :schema AND c.relkind IN ('r', 'v', 'm')
"""

_COLUMN_COMMENT_SQL = """
    SELECT c.relname AS table_name, a.attname AS column_name,
           col_description(c.oid, a.attnum) AS column_comment
    FROM pg_attribute a
    JOIN pg_class c ON c.oid = a.attrelid
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = :schema AND a.attnum > 0 AND NOT a.attisdropped
"""


def get_schema_description(engine: Engine, *, include_base_tables: bool = True) -> str:
    """Render the warehouse schema as a compact text block for prompting.

    Views are listed first and flagged as preferred — they're pre-joined and
    already encode business rules (e.g. `is_current` filtering), so steering
    the LLM toward them produces both simpler and more correct SQL than
    generating fresh joins across raw fact/dimension tables every time.
    """
    try:
        inspector = inspect(engine)
        view_names = sorted(inspector.get_view_names(schema=SCHEMA_NAME))
        table_names = (
            sorted(inspector.get_table_names(schema=SCHEMA_NAME)) if include_base_tables else []
        )

        with engine.connect() as conn:
            object_comments = {
                row.object_name: row.object_comment
                for row in conn.execute(text(_COMMENT_SQL), {"schema": SCHEMA_NAME})
            }
            column_comments = {
                (row.table_name, row.column_name): row.column_comment
                for row in conn.execute(text(_COLUMN_COMMENT_SQL), {"schema": SCHEMA_NAME})
            }

        lines: list[str] = [f"Schema: {SCHEMA_NAME}"]

        if view_names:
            lines.append("\nViews (prefer these over base tables when they cover the question):")
            for view_name in view_names:
                lines.append(
                    _describe_object(inspector, view_name, object_comments, column_comments)
                )

        if table_names:
            lines.append("\nBase tables:")
            for table_name in table_names:
                lines.append(
                    _describe_object(inspector, table_name, object_comments, column_comments)
                )

        return "\n".join(lines)
    except Exception as exc:  # noqa: BLE001 - any DB/introspection failure maps to one error type
        logger.error("Failed to introspect schema '%s': %s", SCHEMA_NAME, exc)
        raise SchemaIntrospectionError(
            f"Could not introspect the '{SCHEMA_NAME}' schema — is the database reachable?"
        ) from exc


def _describe_object(inspector, name: str, object_comments: dict, column_comments: dict) -> str:
    # Schema-qualified deliberately — bare names only resolve if the
    # connecting role's search_path happens to include `retailiq`, which is
    # true by accident on local Docker Postgres (the role is itself named
    # "retailiq", matching Postgres's default "$user" search_path
    # component) and false on every other host, including Neon
    # (neondb_owner has no such coincidence). A real deploy surfaced this:
    # bare-name SQL generated fine and failed at execution with
    # `psycopg2.errors.UndefinedTable`. Qualifying names here means every
    # statement the LLM generates is correct regardless of search_path.
    comment = object_comments.get(name)
    header = f"  - {SCHEMA_NAME}.{name}" + (f": {comment}" if comment else "")
    columns = inspector.get_columns(name, schema=SCHEMA_NAME)
    column_lines = []
    for col in columns:
        col_comment = column_comments.get((name, col["name"]))
        col_text = f"{col['name']} ({col['type']})"
        if col_comment:
            col_text += f" -- {col_comment}"
        column_lines.append(f"      {col_text}")
    return header + "\n" + "\n".join(column_lines)
