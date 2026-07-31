"""Model persistence: joblib for the fitted estimator, a JSON sidecar for
everything about the training run that isn't the estimator itself.

The metadata sidecar (trained_at, metrics, params, row counts) is what makes
an artifact self-describing — anyone loading retailiq_churn.joblib six
months from now can answer "how good was this, and on how much data" from
retailiq_churn_metadata.json without re-running training or digging through
logs.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib

from configs.settings import get_settings

logger = logging.getLogger(__name__)


def save_model(model: Any, name: str, metadata: dict) -> Path:
    """Persist a fitted model + its metadata. Returns the model file path."""
    artifact_dir = get_settings().ml_artifact_dir
    artifact_dir.mkdir(parents=True, exist_ok=True)

    model_path = artifact_dir / f"{name}.joblib"
    metadata_path = artifact_dir / f"{name}_metadata.json"

    joblib.dump(model, model_path)

    full_metadata = {
        "model_name": name,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        **metadata,
    }
    metadata_path.write_text(json.dumps(full_metadata, indent=2, default=str))

    logger.info("Saved model '%s' -> %s (+ metadata)", name, model_path)
    return model_path


def load_model(name: str) -> tuple[Any, dict]:
    """Load a previously persisted model and its metadata."""
    artifact_dir = get_settings().ml_artifact_dir
    model_path = artifact_dir / f"{name}.joblib"
    metadata_path = artifact_dir / f"{name}_metadata.json"

    if not model_path.exists():
        raise FileNotFoundError(
            f"No persisted model found at {model_path} — has it been trained yet?"
        )

    model = joblib.load(model_path)
    metadata = json.loads(metadata_path.read_text()) if metadata_path.exists() else {}
    logger.info(
        "Loaded model '%s' from %s (trained_at=%s)", name, model_path, metadata.get("trained_at")
    )
    return model, metadata
