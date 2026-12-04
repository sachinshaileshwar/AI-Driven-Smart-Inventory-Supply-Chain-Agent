"""Unit tests for demand forecasting baselines, ML models, and evaluation metrics.

Adheres strictly to Prompt 4 Section 9.
"""

from datetime import date, timedelta
import math
import numpy as np
import pandas as pd
import pytest

from src.forecasting.base import ForecastResult
from src.forecasting.baselines import MA7Forecaster, NaiveForecaster, SeasonalNaiveForecaster
from src.forecasting.evaluation import (
    calculate_filtered_mape,
    calculate_mae,
    calculate_rmse,
    estimate_validation_sigma_e,
    run_chronological_evaluation_single_sku,
)
from src.forecasting.ml_forecaster import RidgeForecaster


def make_synthetic_daily_series(
    num_days: int = 50,
    start_date: date = date(2021, 1, 1),
    sku_id: str = "TEST_SKU_01",
    base_demand: float = 10.0,
) -> pd.DataFrame:
    """Create a deterministic synthetic daily sales series."""
    dates = [start_date + timedelta(days=i) for i in range(num_days)]
    # Deterministic pattern: base + weekday bonus
    demands = [base_demand + (i % 7) for i in range(num_days)]
    prices = [15.0] * num_days

    return pd.DataFrame(
        {
            "sku_id": [sku_id] * num_days,
            "sale_date": dates,
            "units_sold": demands,
            "unit_price": prices,
            "is_imputed_zero": [False] * num_days,
        }
    )


# =============================================================================
# 1. Baseline Model Tests
# =============================================================================


def test_naive_forecast_repeats_last_observation() -> None:
    """Test NaiveForecaster projects the most recent observed demand across all 7 days."""
    df = make_synthetic_daily_series(num_days=10)
    # Set known last demand
    df.loc[df.index[-1], "units_sold"] = 42.0

    forecaster = NaiveForecaster(horizon_days=7)
    forecaster.fit(df)
    res = forecaster.predict(df)

    assert isinstance(res, ForecastResult)
    assert res.horizon_days == 7
    assert len(res.point_forecasts) == 7
    assert res.point_forecasts == [42.0] * 7
    assert res.total_forecast_demand == pytest.approx(42.0 * 7)
    assert res.daily_mean_demand == pytest.approx(42.0)
    assert res.model_name == "Naive"
    assert res.forecast_date == df["sale_date"].iloc[-1]


def test_ma7_forecast_equals_manual_seven_day_average() -> None:
    """Test MA7Forecaster projects the exact 7-day arithmetic mean across all 7 days."""
    df = make_synthetic_daily_series(num_days=14)
    # Give last 7 days specific known numbers: 10, 20, 30, 40, 50, 60, 70 (mean = 40.0)
    known_vals = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0]
    df.loc[df.index[-7:], "units_sold"] = known_vals

    forecaster = MA7Forecaster(window_size=7, horizon_days=7)
    forecaster.fit(df)
    res = forecaster.predict(df)

    assert len(res.point_forecasts) == 7
    expected_mean = float(np.mean(known_vals))  # 40.0
    assert res.point_forecasts == [expected_mean] * 7
    assert res.total_forecast_demand == pytest.approx(expected_mean * 7)
    assert res.daily_mean_demand == pytest.approx(expected_mean)
    assert res.model_name == "MA7"


def test_seasonal_naive_forecast_repeats_day_of_week_pattern() -> None:
    """Test SeasonalNaiveForecaster projects day-of-week demand from 7 days prior."""
    df = make_synthetic_daily_series(num_days=14)
    known_season = [5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0]
    df.loc[df.index[-7:], "units_sold"] = known_season

    forecaster = SeasonalNaiveForecaster(season_length=7, horizon_days=7)
    forecaster.fit(df)
    res = forecaster.predict(df)

    assert res.point_forecasts == known_season
    assert res.model_name == "SeasonalNaive"


# =============================================================================
# 2. Non-Negativity and Finite Value Constraints
# =============================================================================


def test_models_enforce_non_negative_finite_predictions() -> None:
    """Test that all models enforce non-negative, finite predictions even with distorted inputs."""
    df = make_synthetic_daily_series(num_days=35)
    # Introduce negative observation (which should be non-neg clipped in forecast)
    df.loc[df.index[-1], "units_sold"] = 0.0

    models = [
        NaiveForecaster(horizon_days=7),
        MA7Forecaster(horizon_days=7),
        RidgeForecaster(alpha=1.0, horizon_days=7, min_history_days=28),
    ]

    for model in models:
        model.fit(df)
        res = model.predict(df)
        assert len(res.point_forecasts) == 7
        assert all(math.isfinite(val) for val in res.point_forecasts)
        assert all(val >= 0.0 for val in res.point_forecasts)
        assert res.total_forecast_demand >= 0.0
        assert res.daily_mean_demand >= 0.0


# =============================================================================
# 3. Metric Calculations (Hand-Calculated Benchmarks)
# =============================================================================


def test_mae_and_rmse_match_hand_calculated_examples() -> None:
    """Test MAE and RMSE against hand-calculated ground-truth numbers.

    Actuals: [10, 20, 30]
    Predictions: [12, 18, 33]
    Errors: [-2, +2, -3]
    Absolute Errors: [2, 2, 3] -> MAE = 7 / 3 = 2.3333...
    Squared Errors: [4, 4, 9] -> MSE = 17 / 3 = 5.6666... -> RMSE = sqrt(5.6666...) = 2.38047...
    """
    actuals = [10.0, 20.0, 30.0]
    predictions = [12.0, 18.0, 33.0]

    mae = calculate_mae(actuals, predictions)
    rmse = calculate_rmse(actuals, predictions)

    expected_mae = 7.0 / 3.0
    expected_rmse = math.sqrt(17.0 / 3.0)

    assert mae == pytest.approx(expected_mae, abs=1e-5)
    assert rmse == pytest.approx(expected_rmse, abs=1e-5)


def test_filtered_mape_handles_zero_actual_demand_safely() -> None:
    """Test Filtered MAPE handles zero actual demand without ZeroDivisionError.

    Actuals: [0, 10, 0, 20]
    Predictions: [5, 12, 0, 15]
    Positive actuals: [10, 20]
    Positive predictions: [12, 15]
    Percentage errors: |10 - 12| / 10 = 0.20 (20%), |20 - 15| / 20 = 0.25 (25%)
    Expected filtered MAPE = (20 + 25) / 2 = 22.5%
    """
    actuals = [0.0, 10.0, 0.0, 20.0]
    predictions = [5.0, 12.0, 0.0, 15.0]

    filtered_mape = calculate_filtered_mape(actuals, predictions)
    assert filtered_mape == pytest.approx(22.5, abs=1e-5)

    # All zeros case: must safely return NaN, never raise ZeroDivisionError
    all_zero_actuals = [0.0, 0.0, 0.0]
    res_nan = calculate_filtered_mape(all_zero_actuals, [1.0, 2.0, 3.0])
    assert math.isnan(res_nan)


# =============================================================================
# 4. Error Handling and Input Validation
# =============================================================================


def test_models_reject_insufficient_history() -> None:
    """Test forecasters raise informative ValueError on short or empty series."""
    empty_df = pd.DataFrame(columns=["sale_date", "units_sold"])

    naive = NaiveForecaster()
    with pytest.raises(ValueError, match="empty"):
        naive.fit(empty_df)

    ma7 = MA7Forecaster(window_size=7)
    short_df = make_synthetic_daily_series(num_days=5)
    with pytest.raises(ValueError, match="requires at least 7 historical observations"):
        ma7.fit(short_df)

    ridge = RidgeForecaster(min_history_days=28)
    medium_df = make_synthetic_daily_series(num_days=20)
    with pytest.raises(ValueError, match="requires at least 28 historical observations"):
        ridge.fit(medium_df)


def test_ridge_predict_requires_fitting_first() -> None:
    """Test calling predict on unfitted RidgeForecaster raises RuntimeError."""
    df = make_synthetic_daily_series(num_days=30)
    ridge = RidgeForecaster()
    with pytest.raises(RuntimeError, match="has not been fitted yet"):
        ridge.predict(df)


# =============================================================================
# 5. Determinism and Constant-Demand Verification
# =============================================================================


def test_deterministic_output_on_repeated_runs() -> None:
    """Test that repeated runs with identical inputs produce bit-identical outputs."""
    df = make_synthetic_daily_series(num_days=35)

    ridge1 = RidgeForecaster(alpha=1.0, random_state=42)
    ridge1.fit(df)
    res1 = ridge1.predict(df)

    ridge2 = RidgeForecaster(alpha=1.0, random_state=42)
    ridge2.fit(df)
    res2 = ridge2.predict(df)

    assert res1.point_forecasts == res2.point_forecasts
    assert res1.total_forecast_demand == res2.total_forecast_demand
    assert res1.daily_mean_demand == res2.daily_mean_demand


def test_constant_zero_demand_handling() -> None:
    """Test that constant zero demand produces constant zero forecasts without NaN or crash."""
    dates = [date(2021, 1, 1) + timedelta(days=i) for i in range(35)]
    df = pd.DataFrame(
        {
            "sku_id": ["ZERO_SKU"] * 35,
            "sale_date": dates,
            "units_sold": [0.0] * 35,
            "unit_price": [10.0] * 35,
        }
    )

    models = [
        NaiveForecaster(horizon_days=7),
        MA7Forecaster(horizon_days=7),
        RidgeForecaster(alpha=1.0, horizon_days=7, min_history_days=28),
    ]

    for model in models:
        model.fit(df)
        res = model.predict(df)
        assert res.point_forecasts == [0.0] * 7
        assert res.total_forecast_demand == 0.0


# =============================================================================
# 6. Chronological Evaluation End-to-End Test
# =============================================================================


def test_chronological_evaluation_end_to_end_synthetic() -> None:
    """Test run_chronological_evaluation_single_sku executes smoothly on synthetic series."""
    df = make_synthetic_daily_series(num_days=60, start_date=date(2021, 1, 1))

    train_end = date(2021, 1, 31)
    val_end = date(2021, 2, 14)
    test_end = date(2021, 3, 1)

    forecaster = RidgeForecaster(alpha=1.0, min_history_days=28)
    summary = run_chronological_evaluation_single_sku(
        sku_df=df,
        forecaster=forecaster,
        train_end_date=train_end,
        val_end_date=val_end,
        test_end_date=test_end,
        horizon_days=7,
        stride_days=7,
    )

    assert summary.model_name == "Ridge"
    assert summary.sku_id == "TEST_SKU_01"
    assert summary.overall_mae >= 0.0
    assert summary.overall_rmse >= 0.0
    assert summary.validation_sigma_e >= 0.0
    assert len(summary.per_horizon_mae) == 7
    assert summary.evaluated_origins_count > 0


# =============================================================================
# 7. Additional Contract and Edge-Case Validations
# =============================================================================


def test_forecast_result_contract_validation() -> None:
    """Test ForecastResult dataclass enforces strict type, shape, and value invariants."""
    today = date(2021, 6, 1)

    # 1. Invalid horizon_days <= 0
    with pytest.raises(ValueError, match="horizon_days must be positive"):
        ForecastResult(
            sku_id="SKU_1",
            forecast_date=today,
            horizon_days=0,
            point_forecasts=[],
            total_forecast_demand=0.0,
            daily_mean_demand=0.0,
            forecast_std_error=1.0,
            model_name="Naive",
        )

    # 2. Length mismatch
    with pytest.raises(ValueError, match="length.*does not match"):
        ForecastResult(
            sku_id="SKU_1",
            forecast_date=today,
            horizon_days=7,
            point_forecasts=[10.0] * 5,  # Only 5 values for 7-day horizon
            total_forecast_demand=50.0,
            daily_mean_demand=10.0,
            forecast_std_error=1.0,
            model_name="Naive",
        )

    # 3. Negative forecast value
    with pytest.raises(ValueError, match="Negative forecast value"):
        ForecastResult(
            sku_id="SKU_1",
            forecast_date=today,
            horizon_days=7,
            point_forecasts=[10.0, 5.0, -1.0, 8.0, 10.0, 12.0, 15.0],
            total_forecast_demand=59.0,
            daily_mean_demand=8.42,
            forecast_std_error=1.0,
            model_name="Naive",
        )

    # 4. Non-finite forecast value
    with pytest.raises(ValueError, match="Non-finite forecast value"):
        ForecastResult(
            sku_id="SKU_1",
            forecast_date=today,
            horizon_days=7,
            point_forecasts=[10.0, 5.0, float("nan"), 8.0, 10.0, 12.0, 15.0],
            total_forecast_demand=59.0,
            daily_mean_demand=8.42,
            forecast_std_error=1.0,
            model_name="Naive",
        )

    # 5. Negative forecast_std_error
    with pytest.raises(ValueError, match="forecast_std_error must be finite and >= 0"):
        ForecastResult(
            sku_id="SKU_1",
            forecast_date=today,
            horizon_days=7,
            point_forecasts=[10.0] * 7,
            total_forecast_demand=70.0,
            daily_mean_demand=10.0,
            forecast_std_error=-0.5,
            model_name="Naive",
        )

    # 6. Valid serialization to_dict()
    valid_res = ForecastResult(
        sku_id="SKU_TEST",
        forecast_date=today,
        horizon_days=7,
        point_forecasts=[10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0],
        total_forecast_demand=175.0,
        daily_mean_demand=25.0,
        forecast_std_error=2.5,
        model_name="Ridge",
    )
    d = valid_res.to_dict()
    assert d["sku_id"] == "SKU_TEST"
    assert d["forecast_date"] == "2021-06-01"
    assert d["horizon_days"] == 7
    assert d["total_forecast_demand"] == 175.0
    assert d["model_name"] == "Ridge"


def test_duplicate_dates_in_single_sku_rejected() -> None:
    """Test that single-SKU series with duplicate sale_date raises ValueError."""
    df = make_synthetic_daily_series(num_days=10)
    # Duplicate the last date
    dup_row = df.iloc[[-1]].copy()
    df_with_dup = pd.concat([df, dup_row], ignore_index=True)

    naive = NaiveForecaster()
    with pytest.raises(ValueError, match="Duplicate sale_date detected"):
        naive.fit(df_with_dup)


def test_estimate_validation_sigma_e_hand_calculated() -> None:
    """Test estimate_validation_sigma_e matches hand-calculated validation RMSE.

    Validation actuals: [10, 20, 30, 40]
    Validation predictions: [12, 18, 34, 38]
    Errors: [-2, +2, -4, +2]
    Squared errors: [4, 4, 16, 4] -> sum = 28 -> mean = 7.0
    Expected RMSE = sqrt(7.0) = 2.645751...
    """
    actuals = [10.0, 20.0, 30.0, 40.0]
    preds = [12.0, 18.0, 34.0, 38.0]
    sigma_e = estimate_validation_sigma_e(actuals, preds)
    assert sigma_e == pytest.approx(math.sqrt(7.0), abs=1e-5)
    assert sigma_e >= 0.0


def test_downward_trend_ridge_forecast_clipped_to_zero() -> None:
    """Test that steep downward demand series results in non-negative clipped forecasts (zero, not negative)."""
    dates = [date(2021, 1, 1) + timedelta(days=i) for i in range(35)]
    demands = [max(0.0, 100.0 - 3.0 * i) for i in range(35)]
    df = pd.DataFrame(
        {
            "sku_id": ["STEEP_DROP_SKU"] * 35,
            "sale_date": dates,
            "units_sold": demands,
            "unit_price": [10.0] * 35,
        }
    )

    ridge = RidgeForecaster(alpha=0.1, horizon_days=7, min_history_days=28)
    ridge.fit(df)
    res = ridge.predict(df)

    assert len(res.point_forecasts) == 7
    for val in res.point_forecasts:
        assert val >= 0.0
        assert math.isfinite(val)
