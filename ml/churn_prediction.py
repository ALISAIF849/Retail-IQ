"""Customer churn prediction: binary classification — will this customer
churn (no purchase in CHURN_THRESHOLD_DAYS)?

Evaluated with Leave-One-Out cross-validation, not a single train/test
split. With ~15 customers, a single 80/20 split leaves 3 test rows — the
resulting metric would swing wildly depending on which 3 customers happened
to land in the test set. LOO-CV trains on N-1 and predicts the 1 held-out
customer, N times, then evaluates over all N out-of-fold predictions
together — the statistically correct response to small N, not a workaround.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import LeaveOneOut, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy.engine import Engine

from ml import evaluation, persistence
from ml.data_access import get_customer_behavior
from ml.exceptions import InsufficientDataError

logger = logging.getLogger(__name__)

MODEL_NAME = "churn_prediction"
MIN_CUSTOMERS = 10
CHURN_THRESHOLD_DAYS = 90
FEATURE_COLUMNS = [
    "tenure_days",
    "frequency",
    "monetary",
    "avg_order_value",
    "distinct_products",
    "return_count",
    "units_returned",
]
# NOTE: recency_days is deliberately excluded from FEATURE_COLUMNS — it's
# what the label is derived from, so including it would be leaking the
# answer into the input.


@dataclass
class TrainingResult:
    model_name: str
    n_samples: int
    churn_rate: float
    metrics: dict
    artifact_path: str


def build_churn_features(behavior_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Returns (X, y). Customers with no orders at all (recency_days is
    null — there's no last order to measure recency from) are labeled
    churned=1: never having purchased is not "active."
    """
    df = behavior_df.copy()
    df["churned"] = (
        df["recency_days"].isna() | (df["recency_days"] > CHURN_THRESHOLD_DAYS)
    ).astype(int)

    X = df[FEATURE_COLUMNS].fillna(0)
    y = df["churned"]
    return X, y


def train(engine: Engine, as_of_date: date | None = None) -> TrainingResult:
    behavior_df = get_customer_behavior(engine, as_of_date=as_of_date)

    if len(behavior_df) < MIN_CUSTOMERS:
        raise InsufficientDataError(
            f"Only {len(behavior_df)} current customer(s) — need at least {MIN_CUSTOMERS} "
            "for Leave-One-Out cross-validation to produce a stable-enough estimate."
        )

    X, y = build_churn_features(behavior_df)

    if y.nunique() < 2:
        raise InsufficientDataError(
            "All customers fall into a single churn class (all churned or all active) — "
            "no meaningful classifier can be trained until both classes are represented."
        )

    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(random_state=42, class_weight="balanced")),
        ]
    )

    loo = LeaveOneOut()
    y_pred = cross_val_predict(pipeline, X, y, cv=loo)
    y_proba = cross_val_predict(pipeline, X, y, cv=loo, method="predict_proba")[:, 1]

    metrics = evaluation.classification_metrics(y.to_numpy(), y_pred, y_proba)
    churn_rate = round(y.mean(), 3)

    logger.info("Churn prediction — %d customers, churn rate %.1f%%", len(y), churn_rate * 100)
    logger.info("Churn prediction — LOO-CV metrics: %s", metrics)

    # Final model fit on ALL data for persistence — LOO-CV was for honest
    # evaluation only; the saved model should use every available sample.
    pipeline.fit(X, y)

    artifact_path = persistence.save_model(
        pipeline,
        MODEL_NAME,
        {
            "feature_columns": FEATURE_COLUMNS,
            "churn_threshold_days": CHURN_THRESHOLD_DAYS,
            "n_samples": len(y),
            "churn_rate": churn_rate,
            "evaluation_method": "Leave-One-Out cross-validation",
            "metrics": metrics,
        },
    )

    return TrainingResult(
        model_name=MODEL_NAME,
        n_samples=len(y),
        churn_rate=churn_rate,
        metrics=metrics,
        artifact_path=str(artifact_path),
    )
