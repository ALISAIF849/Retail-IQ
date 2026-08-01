"""Unit tests for ai.schema_context's pure rendering logic.

get_schema_description() itself is DB-dependent (real SQLAlchemy inspection
against the live warehouse) and is validated by actually running it against
Postgres, the same convention every prior sprint's DB-touching code follows
rather than mocking SQLAlchemy's inspector wholesale. What's unit-testable
without a database is the text-rendering step, _describe_object — covered
here with a fake inspector that returns the same shapes the real one would.
"""

from ai.schema_context import _describe_object


class _FakeInspector:
    def __init__(self, columns):
        self._columns = columns

    def get_columns(self, name, schema=None):
        return self._columns


def test_describe_object_includes_object_and_column_comments():
    inspector = _FakeInspector(
        columns=[
            {"name": "product_key", "type": "INTEGER"},
            {"name": "product_name", "type": "VARCHAR(200)"},
        ]
    )
    object_comments = {"dim_product": "Product dimension"}
    column_comments = {("dim_product", "product_name"): "Human-readable product name"}

    text = _describe_object(inspector, "dim_product", object_comments, column_comments)

    assert "dim_product: Product dimension" in text
    assert "product_key (INTEGER)" in text
    assert "product_name (VARCHAR(200)) -- Human-readable product name" in text


def test_describe_object_without_comments_still_lists_columns():
    inspector = _FakeInspector(columns=[{"name": "id", "type": "INTEGER"}])

    text = _describe_object(inspector, "some_table", {}, {})

    assert "some_table" in text
    assert "id (INTEGER)" in text


def test_describe_object_schema_qualifies_the_name():
    """Regression test for a real bug: bare object names only resolved on
    connections whose search_path happened to include `retailiq` (true by
    accident locally, false on Neon) — see this function's own comment.
    """
    inspector = _FakeInspector(columns=[{"name": "id", "type": "INTEGER"}])

    text = _describe_object(inspector, "dim_product", {}, {})

    assert "retailiq.dim_product" in text
    assert "- dim_product" not in text  # would match the unqualified name only
