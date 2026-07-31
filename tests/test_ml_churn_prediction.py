"""Unit tests for ml.churn_prediction feature engineering."""

import pandas as pd

from ml.churn_prediction import CHURN_THRESHOLD_DAYS, FEATURE_COLUMNS, build_churn_features


def _behavior_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "customer_key": [1, 2, 3],
            "tenure_days": [400, 100, 900],
            "frequency": [5, 2, 0],
            "monetary": [5000.0, 800.0, 0.0],
            "avg_order_value": [1000.0, 400.0, 0.0],
            "distinct_products": [4, 2, 0],
            "return_count": [0, 1, 0],
            "units_returned": [0, 1, 0],
            "recency_days": [10, CHURN_THRESHOLD_DAYS + 5, None],  # active, churned, never ordered
        }
    )


def test_recency_over_threshold_is_labeled_churned():
    X, y = build_churn_features(_behavior_df())
    assert y.tolist() == [
        0,
        1,
        1,
    ]  # customer 1 active, customer 2 churned, customer 3 (no orders) churned


def test_recency_days_is_excluded_from_features():
    X, y = build_churn_features(_behavior_df())
    assert "recency_days" not in X.columns
    assert set(X.columns) == set(FEATURE_COLUMNS)


def test_feature_matrix_has_no_nulls():
    X, y = build_churn_features(_behavior_df())
    assert not X.isna().any().any()
