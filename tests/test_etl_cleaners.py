"""Unit tests for etl.cleaners — pure pandas logic, no database required."""

import pandas as pd

from etl.cleaners import clean, drop_duplicates, drop_missing_required, strip_whitespace


def test_drop_missing_required_removes_blank_and_null():
    df = pd.DataFrame(
        {"id": ["1", "2", "3"], "name": ["Alice", "", None]},
    )
    result = drop_missing_required(df, ["name"])
    assert list(result["id"]) == ["1"]


def test_drop_missing_required_ignores_optional_columns():
    df = pd.DataFrame({"id": ["1", "2"], "name": ["Alice", "Bob"], "note": [None, "x"]})
    result = drop_missing_required(df, ["name"])
    assert len(result) == 2


def test_drop_duplicates_keeps_first_occurrence():
    df = pd.DataFrame({"id": ["1", "1", "2"], "name": ["Alice", "Alice", "Bob"]})
    result = drop_duplicates(df, subset=["id"])
    assert list(result["id"]) == ["1", "2"]


def test_drop_duplicates_empty_dataframe_is_noop():
    df = pd.DataFrame({"id": [], "name": []})
    result = drop_duplicates(df)
    assert result.empty


def test_strip_whitespace_trims_string_columns_only():
    df = pd.DataFrame({"name": ["  Alice  ", "Bob"], "age": [30, 40]})
    result = strip_whitespace(df)
    assert list(result["name"]) == ["Alice", "Bob"]
    assert list(result["age"]) == [30, 40]


def test_clean_runs_full_sequence():
    df = pd.DataFrame(
        {
            "id": ["1", "1", "2", "3"],
            "name": [" Alice ", " Alice ", "Bob", None],
        }
    )
    result = clean(df, required_columns=["name"], dedupe_subset=["id"])
    assert list(result["id"]) == ["1", "2"]
    assert list(result["name"]) == ["Alice", "Bob"]
