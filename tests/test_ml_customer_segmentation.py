"""Unit tests for ml.customer_segmentation feature engineering."""

import pandas as pd

from ml.customer_segmentation import build_segmentation_features


def test_customers_with_no_purchase_history_are_excluded():
    behavior_df = pd.DataFrame(
        {
            "customer_key": [1, 2, 3],
            "recency_days": [10.0, 20.0, None],
            "frequency": [3, 1, 0],
            "monetary": [500.0, 100.0, 0.0],
        }
    )
    result = build_segmentation_features(behavior_df)
    assert list(result["customer_key"]) == [1, 2]


def test_output_columns_match_expected_feature_set():
    behavior_df = pd.DataFrame(
        {
            "customer_key": [1],
            "recency_days": [5.0],
            "frequency": [2],
            "monetary": [200.0],
            "extra_column_not_used": ["ignore me"],
        }
    )
    result = build_segmentation_features(behavior_df)
    assert set(result.columns) == {"customer_key", "recency_days", "frequency", "monetary"}
