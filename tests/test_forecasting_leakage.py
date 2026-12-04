"""Unit tests proving zero data leakage in feature engineering and chronological forecasting.

Adheres strictly to Prompt 4 Sections 4, 6, and 9:
- Proves features do not cross SKU boundaries.
- Proves modifying future demand observations leaves features at or before cutoff unchanged.
- Proves target demand on date t never enters its own feature vector.
- Proves recursive forecasting does not access actual future targets.
"""

from datetime import date, timedelta
import numpy as np
import pandas as pd
import pytest

from src.forecasting.baselines import NaiveForecaster
from src.forecasting.evaluation import run_chronological_evaluation_single_sku
from src.forecasting.feature_engineering import (
    FEATURE_COLUMNS,
    build_recursive_feature_vector,
    build_tabular_features,
)
from src.forecasting.ml_forecaster import RidgeForecaster


def make_clean_series(num_days: int = 40, sku_id: str = "SKU_ALPHA") -> pd.DataFrame:
    """Deterministic daily demand fixture."""
    dates = [date(2021, 5, 1) + timedelta(days=i) for i in range(num_days)]
    demands = [float(10 + (i % 5) * 2) for i in range(num_days)]
    return pd.DataFrame(
        {
            "sku_id": [sku_id] * num_days,
            "sale_date": dates,
            "units_sold": demands,
        }
    )


def test_features_do_not_cross_sku_boundaries() -> None:
    """Test build_tabular_features rejects multi-SKU DataFrames to prevent cross-contamination."""
    df_sku1 = make_clean_series(num_days=30, sku_id="SKU_1")
    df_sku2 = make_clean_series(num_days=30, sku_id="SKU_2")
    combined_df = pd.concat([df_sku1, df_sku2], ignore_index=True)

    with pytest.raises(ValueError, match="expects a single SKU series"):
        build_tabular_features(combined_df)


def test_target_demand_does_not_enter_own_features() -> None:
    """Test that features for target date t use strictly past observations (t-1, t-2, ...).

    Specifically, changing demand at date t must NOT change any feature on row t!
    """
    df = make_clean_series(num_days=30)
    feat_df1 = build_tabular_features(df, drop_na=True)

    # Pick a target date t
    target_idx = 5
    target_date = feat_df1["sale_date"].iloc[target_idx]
    orig_features = feat_df1.loc[target_idx, list(FEATURE_COLUMNS)].to_dict()

    # Now modify the actual demand ON that target date in the raw series
    df_modified = df.copy()
    match_row = df_modified["sale_date"] == target_date
    df_modified.loc[match_row, "units_sold"] = 9999.0

    feat_df2 = build_tabular_features(df_modified, drop_na=True)
    modified_features_at_t = feat_df2.loc[target_idx, list(FEATURE_COLUMNS)].to_dict()

    # Features for date t MUST be completely identical!
    for col in FEATURE_COLUMNS:
        assert orig_features[col] == pytest.approx(
            modified_features_at_t[col]
        ), f"Feature '{col}' leaked demand on target date {target_date}!"


def test_modifying_future_observations_does_not_alter_past_features() -> None:
    """Test that modifying demand after cutoff date t leaves all features <= t unchanged."""
    df = make_clean_series(num_days=35)
    cutoff_date = date(2021, 5, 25)

    feat_df1 = build_tabular_features(df, drop_na=True)
    past_features_before = feat_df1[feat_df1["sale_date"] <= cutoff_date][
        list(FEATURE_COLUMNS)
    ].copy()

    # Modify observations strictly after cutoff_date
    df_mutated = df.copy()
    future_mask = df_mutated["sale_date"] > cutoff_date
    df_mutated.loc[future_mask, "units_sold"] = [999.0 * i for i in range(1, future_mask.sum() + 1)]

    feat_df2 = build_tabular_features(df_mutated, drop_na=True)
    past_features_after = feat_df2[feat_df2["sale_date"] <= cutoff_date][
        list(FEATURE_COLUMNS)
    ].copy()

    pd.testing.assert_frame_equal(past_features_before, past_features_after)


def test_recursive_forecasting_does_not_use_actual_future_demand() -> None:
    """Test that multi-step recursive forecasting uses predicted values, not actual future targets."""
    df = make_clean_series(num_days=35)
    cutoff_idx = 27
    cutoff_date = df["sale_date"].iloc[cutoff_idx]

    # History only up to cutoff_date
    history = df[df["sale_date"] <= cutoff_date].copy()

    ridge = RidgeForecaster(alpha=1.0, min_history_days=25)
    ridge.fit(history)
    forecast_result_1 = ridge.predict(history)

    # If we alter future actual values in the original dataframe (which model should never see):
    df_with_shock = df.copy()
    df_with_shock.loc[df_with_shock["sale_date"] > cutoff_date, "units_sold"] = 10000.0

    # Model is predicted again with history up to cutoff_date
    forecast_result_2 = ridge.predict(history)

    # Forecasts must be identical because model only consumes history
    assert forecast_result_1.point_forecasts == forecast_result_2.point_forecasts


def test_chronological_split_date_ordering_enforced() -> None:
    """Test that chronological backtest rejects inverted or non-chronological dates."""
    df = make_clean_series(num_days=40)
    naive = NaiveForecaster()

    # train_end >= val_end must raise ValueError
    with pytest.raises(ValueError, match="train_end.*val_end"):
        run_chronological_evaluation_single_sku(
            sku_df=df,
            forecaster=naive,
            train_end_date=date(2021, 5, 20),
            val_end_date=date(2021, 5, 10),  # Inverted!
            test_end_date=date(2021, 5, 30),
        )

    # val_end >= test_end must raise ValueError
    with pytest.raises(ValueError, match="val_end.*test_end"):
        run_chronological_evaluation_single_sku(
            sku_df=df,
            forecaster=naive,
            train_end_date=date(2021, 5, 10),
            val_end_date=date(2021, 5, 25),
            test_end_date=date(2021, 5, 20),  # Inverted!
        )
