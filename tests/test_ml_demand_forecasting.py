"""Unit tests for ml.demand_forecasting feature engineering — pure pandas
logic, no DB required.
"""

import pandas as pd

from ml.demand_forecasting import build_demand_features


def _weekly_df(n_weeks: int) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "week_start": pd.date_range("2025-01-06", periods=n_weeks, freq="W-MON"),
            "units_sold": range(10, 10 + n_weeks),
            "revenue": [float(x) * 100 for x in range(10, 10 + n_weeks)],
            "holiday_days_in_week": [0] * n_weeks,
        }
    )


def test_build_demand_features_drops_rows_without_full_lag_history():
    df = build_demand_features(_weekly_df(6))
    # First 3 weeks can't have lag_1/lag_2/lag_3 all populated.
    assert len(df) == 3


def test_build_demand_features_lag_values_are_correct():
    df = build_demand_features(_weekly_df(6))
    first_row = df.iloc[0]
    # Week 4 (index 3, units_sold=13): lag_1 should be week 3's units_sold (12).
    assert first_row["units_sold"] == 13
    assert first_row["lag_1"] == 12
    assert first_row["lag_2"] == 11
    assert first_row["lag_3"] == 10


def test_build_demand_features_rolling_mean_excludes_current_week():
    df = build_demand_features(_weekly_df(6))
    first_row = df.iloc[0]
    # rolling_mean_3 over the 3 weeks BEFORE the current one: (10+11+12)/3
    assert first_row["rolling_mean_3"] == 11.0


def test_build_demand_features_adds_calendar_columns():
    df = build_demand_features(_weekly_df(6))
    assert "week_of_year" in df.columns
    assert "month" in df.columns
    assert df["month"].between(1, 12).all()
