"""Unit tests for ml.persistence — save/load round trip, no DB needed."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from ml import persistence


@pytest.fixture(autouse=True)
def _artifact_dir(monkeypatch, tmp_path: Path):
    """Redirect ml_artifact_dir to a temp directory for every test in this file."""
    monkeypatch.setattr(
        persistence, "get_settings", lambda: SimpleNamespace(ml_artifact_dir=tmp_path)
    )
    return tmp_path


def test_save_and_load_round_trip():
    model = {"coef": [1, 2, 3]}  # any picklable object stands in for a real estimator here

    persistence.save_model(model, "test_model", {"n_samples": 42, "metrics": {"mae": 1.5}})
    loaded_model, metadata = persistence.load_model("test_model")

    assert loaded_model == model
    assert metadata["n_samples"] == 42
    assert metadata["metrics"]["mae"] == 1.5
    assert metadata["model_name"] == "test_model"
    assert "trained_at" in metadata


def test_load_missing_model_raises_file_not_found():
    with pytest.raises(FileNotFoundError, match="has it been trained yet"):
        persistence.load_model("does_not_exist")


def test_save_model_creates_artifact_directory(monkeypatch, tmp_path: Path):
    nested_dir = tmp_path / "nested" / "artifacts"
    monkeypatch.setattr(
        persistence, "get_settings", lambda: SimpleNamespace(ml_artifact_dir=nested_dir)
    )

    persistence.save_model({"x": 1}, "test_model", {})

    assert (nested_dir / "test_model.joblib").exists()
    assert (nested_dir / "test_model_metadata.json").exists()
