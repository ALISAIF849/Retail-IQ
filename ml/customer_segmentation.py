"""Customer segmentation: unsupervised KMeans clustering on RFM features
(recency, frequency, monetary).

Deliberately a different technique from Sprint 4's mv_customer_rfm, not a
duplicate of it: the SQL materialized view assigns each customer a 1-5 score
per dimension independently via NTILE — a fixed, rule-based scheme. KMeans
instead looks at all three dimensions jointly and lets the data itself
decide where the natural group boundaries fall. Worth having both: NTILE
scores are simple, stable, and instantly explainable to a non-technical
stakeholder; clusters can surface groupings a fixed rule wouldn't (e.g. "high
frequency but low monetary" as its own segment) at the cost of being harder
to explain and re-computing differently every time the customer base shifts.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sqlalchemy.engine import Engine

from ml import evaluation, persistence
from ml.data_access import get_customer_behavior
from ml.exceptions import InsufficientDataError

logger = logging.getLogger(__name__)

MODEL_NAME = "customer_segmentation"
MIN_CUSTOMERS = 10
FEATURE_COLUMNS = ["recency_days", "frequency", "monetary"]


@dataclass
class TrainingResult:
    model_name: str
    n_samples: int
    best_k: int
    silhouette_score: float | None
    cluster_profile: pd.DataFrame
    artifact_path: str


def build_segmentation_features(behavior_df: pd.DataFrame) -> pd.DataFrame:
    """Only customers with at least one order — segmenting someone with no
    purchase history by RFM is meaningless (their recency/monetary are
    undefined, not zero)."""
    return behavior_df[behavior_df["frequency"] > 0][
        ["customer_key", *FEATURE_COLUMNS]
    ].reset_index(drop=True)


def _choose_k(X_scaled: np.ndarray, k_range: range) -> tuple[int, dict[int, float]]:
    """Picks k by silhouette score, computed for every candidate k in
    k_range so the choice is auditable (logged), not just asserted.
    """
    scores: dict[int, float] = {}
    for k in k_range:
        labels = KMeans(n_clusters=k, random_state=42, n_init=10).fit_predict(X_scaled)
        result = evaluation.clustering_metrics(X_scaled, labels)
        if result["silhouette_score"] is not None:
            scores[k] = result["silhouette_score"]
    if not scores:
        return min(k_range), {}
    best_k = max(scores, key=scores.get)
    return best_k, scores


def train(engine: Engine, as_of_date: date | None = None) -> TrainingResult:
    behavior_df = get_customer_behavior(engine, as_of_date=as_of_date)
    features_df = build_segmentation_features(behavior_df)

    if len(features_df) < MIN_CUSTOMERS:
        raise InsufficientDataError(
            f"Only {len(features_df)} customer(s) with purchase history — need at least "
            f"{MIN_CUSTOMERS} for cluster boundaries to mean anything."
        )

    X = features_df[FEATURE_COLUMNS].to_numpy()
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    max_k = min(5, len(features_df) - 1)
    best_k, silhouette_by_k = _choose_k(X_scaled, range(2, max_k + 1))
    logger.info("Segmentation — silhouette score by k: %s", silhouette_by_k)
    logger.info("Segmentation — chosen k=%d", best_k)

    model = KMeans(n_clusters=best_k, random_state=42, n_init=10)
    labels = model.fit_predict(X_scaled)
    metrics = evaluation.clustering_metrics(X_scaled, labels)

    profile = features_df.copy()
    profile["cluster"] = labels
    cluster_profile = profile.groupby("cluster")[FEATURE_COLUMNS].agg(["mean", "count"]).round(1)
    logger.info("Segmentation — cluster profile:\n%s", cluster_profile)

    # cluster_profile has a MultiIndex column (e.g. ("recency_days", "mean"))
    # from the two-level .agg() above — json.dumps rejects tuple dict keys
    # outright, so the metadata sidecar needs a flattened, string-keyed copy;
    # the DataFrame itself (with its real MultiIndex) is still what's logged
    # and returned in TrainingResult for anyone reading this in Python.
    flat_profile = cluster_profile.copy()
    flat_profile.columns = ["_".join(col) for col in flat_profile.columns]
    cluster_profile_json = {str(k): v for k, v in flat_profile.to_dict(orient="index").items()}

    # Persist the scaler alongside the model — new customers must be scaled
    # with the SAME mean/std the model was trained on, not refit each time.
    artifact_path = persistence.save_model(
        {"model": model, "scaler": scaler},
        MODEL_NAME,
        {
            "feature_columns": FEATURE_COLUMNS,
            "n_samples": len(features_df),
            "best_k": best_k,
            "silhouette_by_k": silhouette_by_k,
            "metrics": metrics,
            "cluster_profile": cluster_profile_json,
        },
    )

    return TrainingResult(
        model_name=MODEL_NAME,
        n_samples=len(features_df),
        best_k=best_k,
        silhouette_score=metrics["silhouette_score"],
        cluster_profile=cluster_profile,
        artifact_path=str(artifact_path),
    )
