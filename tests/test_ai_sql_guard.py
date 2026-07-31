"""Unit tests for ai.sql_guard — the one non-bypassable safety boundary
between LLM-generated SQL and the real warehouse connection. No DB, no LLM.
"""

import pytest

from ai.exceptions import UnsafeSQLError
from ai.sql_guard import validate_read_only_sql


def test_accepts_plain_select():
    sql = "SELECT product_name FROM retailiq.dim_product WHERE is_active"
    assert validate_read_only_sql(sql) == sql


def test_accepts_with_cte():
    sql = "WITH totals AS (SELECT 1 AS n) SELECT n FROM totals"
    assert validate_read_only_sql(sql) == sql


def test_strips_exactly_one_trailing_semicolon():
    sql = "SELECT 1;"
    assert validate_read_only_sql(sql) == "SELECT 1"


def test_is_case_insensitive_on_leading_keyword():
    sql = "select 1"
    assert validate_read_only_sql(sql) == "select 1"


def test_rejects_empty_sql():
    with pytest.raises(UnsafeSQLError):
        validate_read_only_sql("")

    with pytest.raises(UnsafeSQLError):
        validate_read_only_sql("   ")


def test_rejects_statement_not_starting_with_select_or_with():
    with pytest.raises(UnsafeSQLError):
        validate_read_only_sql("EXPLAIN SELECT 1")


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM retailiq.dim_product",
        "UPDATE retailiq.dim_product SET is_active = false",
        "DROP TABLE retailiq.dim_product",
        "SELECT 1; DELETE FROM retailiq.dim_product",
        "WITH x AS (DELETE FROM retailiq.dim_product RETURNING 1) SELECT * FROM x",
        "CALL retailiq.sp_close_store(1, '2026-01-01')",
        "SELECT 1 FROM retailiq.dim_product; TRUNCATE retailiq.fact_sales",
    ],
)
def test_rejects_any_write_or_multi_statement_sql(sql):
    with pytest.raises(UnsafeSQLError):
        validate_read_only_sql(sql)


def test_rejects_multiple_select_statements():
    with pytest.raises(UnsafeSQLError):
        validate_read_only_sql("SELECT 1; SELECT 2")


def test_forbidden_keyword_inside_a_comment_is_ignored():
    # Comments are inert - they never execute - so a keyword appearing only
    # inside a SQL comment is not a real write attempt and shouldn't be
    # rejected. The guard strips comments before scanning specifically so
    # this doesn't produce a false positive.
    sql = "SELECT 1 -- DROP TABLE later maybe"
    assert validate_read_only_sql(sql) == "SELECT 1"


def test_forbidden_keyword_outside_a_comment_is_still_rejected():
    sql = "SELECT 1; DROP TABLE retailiq.dim_product -- not just a comment"
    with pytest.raises(UnsafeSQLError):
        validate_read_only_sql(sql)
