"""Demand forecasting: predicts next week's total units sold from lag/
calendar features, at company-wide weekly grain (see data_access.py's
get_weekly_demand for why weekly, not daily or per-product).

A RandomForestRegressor is compared against a naive baseline (predict this
week = last week) — reporting a model's metrics without a baseline to beat
is close to meaningless; "MAE = 12 units" means nothing on its own, but
"MAE = 12 units, beating the naive baseline's 18" says something real.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sqlalchemy.engine import Engine

from ml import evaluation, persistence
from ml.data_access import get_weekly_demand
from ml.exceptions import InsufficientDataError

logger = logging.getLogger(__name__)

MODEL_NAME = "demand_forecasting"
MIN_WEEKS = 8  # below this, lag features + a train/test split can't both exist meaningfully
FEATURE_COLUMNS = [
    "lag_1",
    "lag_2",
    "lag_3",
    "rolling_mean_3",
    "week_of_year",
    "month",
    "holiday_days_in_week",
]
TARGET_COLUMN = "units_sold"


@dataclass
class TrainingResult:
    model_name: str
    n_samples: int
    n_train: int
    n_test: int
    baseline_metrics: dict
    model_metrics: dict
    artifact_path: str


def build_demand_features(weekly_df: pd.DataFrame) -> pd.DataFrame:
    """Adds lag/rolling/calendar features to a weekly demand series.

    Rows with incomplete lag history (the first 3 weeks) are dropped — a
    lag_3 feature with no data 3 weeks back isn't a missing value to impute,
    it's a row that structurally can't exist yet.
    """
    df = weekly_df.sort_values("week_start").reset_index(drop=True).copy()
    df["lag_1"] = df["units_sold"].shift(1)
    df["lag_2"] = df["units_sold"].shift(2)
    df["lag_3"] = df["units_sold"].shift(3)
    df["rolling_mean_3"] = df["units_sold"].shift(1).rolling(window=3).mean()
    df["week_of_year"] = pd.to_datetime(df["week_start"]).dt.isocalendar().week.astype(int)
    df["month"] = pd.to_datetime(df["week_start"]).dt.month

    return df.dropna(subset=["lag_1", "lag_2", "lag_3", "rolling_mean_3"]).reset_index(drop=True)


def train(engine: Engine) -> TrainingResult:
    weekly_df = get_weekly_demand(engine)
    features_df = build_demand_features(weekly_df)

    if len(weekly_df) < MIN_WEEKS:
        raise InsufficientDataError(
            f"Only {len(weekly_df)} week(s) of sales history — need at least {MIN_WEEKS} "
            "for lag features and a train/test split to both be meaningful."
        )

    X = features_df[FEATURE_COLUMNS]
    y = features_df[TARGET_COLUMN]

    # Time-based split, NOT a random shuffle — the test set must be the most
    # recent weeks, or the model would effectively be evaluated on data from
    # before some of its "training" data, which is leakage for a forecaster.
    n_test = max(1, round(len(features_df) * 0.2))
    n_train = len(features_df) - n_test
    X_train, X_test = X.iloc[:n_train], X.iloc[n_train:]
    y_train, y_test = y.iloc[:n_train], y.iloc[n_train:]

    baseline_pred = X_test["lag_1"].to_numpy()
    baseline_metrics = evaluation.regression_metrics(y_test.to_numpy(), baseline_pred)

    model = RandomForestRegressor(n_estimators=100, max_depth=4, random_state=42)
    model.fit(X_train, y_train)
    model_pred = model.predict(X_test)
    model_metrics = evaluation.regression_metrics(y_test.to_numpy(), model_pred)

    logger.info("Demand forecasting — baseline (naive) MAE: %s", baseline_metrics["mae"])
    logger.info("Demand forecasting — RandomForest MAE: %s", model_metrics["mae"])
    if model_metrics["mae"] > baseline_metrics["mae"]:
        logger.warning(
            "RandomForest did not beat the naive baseline (%.2f vs %.2f MAE) — expected at "
            "this data volume (%d weeks); persisting it anyway since train.py always persists "
            "what it trains, but do not treat this model as production-ready.",
            model_metrics["mae"],
            baseline_metrics["mae"],
            len(features_df),
        )

    artifact_path = persistence.save_model(
        model,
        MODEL_NAME,
        {
            "feature_columns": FEATURE_COLUMNS,
            "target_column": TARGET_COLUMN,
            "n_samples": len(features_df),
            "n_train": n_train,
            "n_test": n_test,
            "baseline_metrics": baseline_metrics,
            "model_metrics": model_metrics,
            "feature_importances": dict(
                zip(FEATURE_COLUMNS, np.round(model.feature_importances_, 3).tolist())
            ),
        },
    )

    return TrainingResult(
        model_name=MODEL_NAME,
        n_samples=len(features_df),
        n_train=n_train,
        n_test=n_test,
        baseline_metrics=baseline_metrics,
        model_metrics=model_metrics,
        artifact_path=str(artifact_path),
    )
