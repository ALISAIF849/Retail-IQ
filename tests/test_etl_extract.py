"""Unit tests for etl.extract — CSV reading and incremental watermark filtering."""

from pathlib import Path

import pandas as pd
import pytest

from etl.exceptions import ExtractionError
from etl.extract import extract_csv, filter_since_watermark


def test_extract_csv_reads_rows(tmp_path: Path):
    csv_path = tmp_path / "sample.csv"
    csv_path.write_text("id,name\n1,Alice\n2,Bob\n")

    df = extract_csv(csv_path)

    assert len(df) == 2
    assert list(df["name"]) == ["Alice", "Bob"]


def test_extract_csv_missing_file_raises_extraction_error(tmp_path: Path):
    with pytest.raises(ExtractionError):
        extract_csv(tmp_path / "does_not_exist.csv")


def test_extract_csv_converts_empty_cells_to_none(tmp_path: Path):
    csv_path = tmp_path / "sample.csv"
    csv_path.write_text("id,note\n1,\n2,hello\n")

    df = extract_csv(csv_path)

    assert df.loc[0, "note"] is None


def test_filter_since_watermark_none_returns_all_rows():
    df = pd.DataFrame({"updated_at": ["2025-01-01T00:00:00Z", "2025-02-01T00:00:00Z"]})
    result = filter_since_watermark(df, "updated_at", since=None)
    assert len(result) == 2


def test_filter_since_watermark_keeps_only_newer_rows():
    df = pd.DataFrame({"updated_at": ["2025-01-01T00:00:00Z", "2025-03-01T00:00:00Z"]})
    since = pd.Timestamp("2025-02-01T00:00:00Z")

    result = filter_since_watermark(df, "updated_at", since=since)

    assert len(result) == 1
    assert result.iloc[0]["updated_at"] == "2025-03-01T00:00:00Z"
