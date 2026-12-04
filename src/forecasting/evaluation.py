"""Evaluation metrics, chronological backtesting, and forecast error estimation.

Adheres strictly to ARCHITECTURE.md §2 and Prompt 4 Sections 6, 7, and 8:
- Metric implementations: MAE, RMSE, Filtered MAPE (safe on zero actual demand).
- Strictly chronological sliding-window / expanding-window evaluation (no data leakage).
- Validation residual standard deviation (sigma_e) estimation for downstream inventory safety stock.
- Per-horizon error breakdown (Days 1 through 7).
"""

from dataclasses import dataclass
from datetime import date, timedelta
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple
import numpy as np
import pandas as pd

from src.forecasting.base import BaseForecaster, ForecastResult


# =============================================================================
# Point Forecast Error Metrics
# =============================================================================


def calculate_mae(actuals: Sequence[float], predictions: Sequence[float]) -> float:
    """Calculate Mean Absolute Error (MAE).

    MAE = (1 / N) * sum(|y_i - y_hat_i|)
    """
    y_true = np.asarray(actuals, dtype=np.float64)
    y_pred = np.asarray(predictions, dtype=np.float64)
    if len(y_true) != len(y_pred):
        raise ValueError(f"Lengths do not match: actuals={len(y_true)}, predictions={len(y_pred)}")
    if len(y_true) == 0:
        return 0.0
    return float(np.mean(np.abs(y_true - y_pred)))


def calculate_rmse(actuals: Sequence[float], predictions: Sequence[float]) -> float:
    """Calculate Root Mean Squared Error (RMSE).

    RMSE = sqrt((1 / N) * sum((y_i - y_hat_i)^2))
    """
    y_true = np.asarray(actuals, dtype=np.float64)
    y_pred = np.asarray(predictions, dtype=np.float64)
    if len(y_true) != len(y_pred):
        raise ValueError(f"Lengths do not match: actuals={len(y_true)}, predictions={len(y_pred)}")
    if len(y_true) == 0:
        return 0.0
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def calculate_filtered_mape(actuals: Sequence[float], predictions: Sequence[float]) -> float:
    """Calculate Filtered Mean Absolute Percentage Error (Filtered MAPE).

    Evaluates percentage error strictly on observations where actual demand y_i > 0:
        Filtered MAPE = (100% / |{i: y_i > 0}|) * sum_{y_i > 0} (|y_i - y_hat_i| / y_i)

    If there are no observations with positive actual demand, returns float('nan').
    Never divides by zero.
    """
    y_true = np.asarray(actuals, dtype=np.float64)
    y_pred = np.asarray(predictions, dtype=np.float64)
    if len(y_true) != len(y_pred):
        raise ValueError(f"Lengths do not match: actuals={len(y_true)}, predictions={len(y_pred)}")
    if len(y_true) == 0:
        return float("nan")

    positive_mask = y_true > 0.0
    if not np.any(positive_mask):
        return float("nan")

    percentage_errors = np.abs(y_true[positive_mask] - y_pred[positive_mask]) / y_true[positive_mask]
    return float(np.mean(percentage_errors) * 100.0)


def calculate_metrics(
    actuals: Sequence[float],
    predictions: Sequence[float],
) -> Dict[str, float]:
    """Calculate MAE, RMSE, and Filtered MAPE for a set of forecasts."""
    return {
        "mae": calculate_mae(actuals, predictions),
        "rmse": calculate_rmse(actuals, predictions),
        "filtered_mape": calculate_filtered_mape(actuals, predictions),
    }


# =============================================================================
# Out-of-Sample Residual Standard Deviation (sigma_e)
# =============================================================================


def estimate_validation_sigma_e(
    validation_actuals: Sequence[float],
    validation_predictions: Sequence[float],
) -> float:
    """Estimate empirical forecast residual standard deviation (sigma_e) from validation data.

    In accordance with ARCHITECTURE.md §14.2 and Prompt 4 Section 8:
        sigma_e = sqrt((1 / M) * sum((y_val - y_hat_val)^2))   [Validation RMSE]

    Residual Distinction:
    ---------------------
    - Training Residuals: In-sample fitting errors (y_train - y_hat_train) on historical
      data (t <= train_end_date). Measured on the training partition to verify fit, but
      NEVER used for safety stock sizing because in-sample errors underestimate uncertainty.
    - Validation Residuals: Out-of-sample multi-step errors (y_val - y_hat_val) across
      expanding-window forecast origins strictly between train_end_date and val_end_date.
      This empirical standard deviation (units: units/day) is supplied as sigma_e to
      downstream inventory safety stock formulas (Policy B and Policy C).
    - Final Test Residuals: Out-of-sample forecast errors (y_test - y_hat_test) generated
      on the untouched final test partition (val_end_date < t <= test_end_date). Used
      strictly to compare model generalization accuracy; NEVER used to estimate sigma_e.

    Important Statistical Note:
    ---------------------------
    This empirical residual standard deviation (sigma_e) represents historical out-of-sample
    point forecast error uncertainty. It is NOT claimed to be a calibrated prediction
    interval (e.g., does not assume Gaussian errors or guarantee exact statistical coverage).
    """
    rmse = calculate_rmse(validation_actuals, validation_predictions)
    return float(rmse)


# =============================================================================
# Chronological Multi-Step Backtesting
# =============================================================================


@dataclass(frozen=True)
class HorizonEvaluation:
    """Summary of per-horizon forecast error."""

    horizon_step: int  # 1 to H
    mae: float
    rmse: float
    sample_count: int


@dataclass(frozen=True)
class EvaluationSummary:
    """Consolidated model evaluation across test cutoffs."""

    model_name: str
    sku_id: str
    overall_mae: float
    overall_rmse: float
    overall_filtered_mape: float
    validation_sigma_e: float
    evaluated_origins_count: int
    total_predictions_count: int
    per_horizon_mae: List[float]


def run_chronological_evaluation_single_sku(
    sku_df: pd.DataFrame,
    forecaster: BaseForecaster,
    train_end_date: date,
    val_end_date: date,
    test_end_date: date,
    horizon_days: int = 7,
    stride_days: int = 7,
    target_col: str = "units_sold",
) -> EvaluationSummary:
    """Run chronological expanding-window evaluation for one SKU.

    Protocol:
    1. Training set: dates <= train_end_date.
       The forecaster is fitted strictly on this historical partition.
    2. Validation set: train_end_date < dates <= val_end_date.
       Generates out-of-sample 7-day predictions across validation window origins.
       Estimates validation sigma_e (residual RMSE) and configures forecaster.sigma_e.
    3. Final Test set: val_end_date < dates <= test_end_date.
       Generates test 7-day predictions across test window origins.
       Computes overall test MAE, RMSE, Filtered MAPE, and per-horizon MAE.

    Parameters
    ----------
    sku_df : pd.DataFrame
        Continuous daily series for a single SKU.
    forecaster : BaseForecaster
        Model instance to fit and evaluate.
    train_end_date, val_end_date, test_end_date : date
        Strict chronological boundary dates.
    horizon_days : int
        Forecast horizon in days (default: 7).
    stride_days : int
        Step size in days between successive forecast origin dates (default: 7).
        Evaluation Protocol Note:
        - When stride_days == horizon_days (default: 7), forecast windows [origin+1 ... origin+7]
          are strictly contiguous and non-overlapping. Each calendar date in the evaluation
          period is predicted and evaluated exactly once, avoiding artificial multi-counting.
        - If stride_days < horizon_days (e.g. stride_days=1 for daily sliding origin), forecast
          windows overlap, and intermediate dates are evaluated across multiple horizons.
          The default stride_days=7 prevents double-counting and minimizes computational load.
    target_col : str
        Demand column name.
    """
    if train_end_date >= val_end_date or val_end_date >= test_end_date:
        raise ValueError(
            f"Dates must satisfy train_end ({train_end_date}) < val_end ({val_end_date}) < test_end ({test_end_date})"
        )

    df = sku_df.copy()
    df["sale_date"] = pd.to_datetime(df["sale_date"]).dt.date
    df = df.sort_values("sale_date").reset_index(drop=True)

    sku_id = str(df["sku_id"].iloc[0]) if "sku_id" in df.columns else "UNKNOWN_SKU"

    # 1. Training Partition
    train_data = df[df["sale_date"] <= train_end_date].copy()
    if len(train_data) < 7:
        raise ValueError(
            f"Insufficient training observations ({len(train_data)}) before {train_end_date}."
        )

    # Fit model on training partition only
    forecaster.fit(train_data, target_col=target_col)

    # Date to demand lookup for fast forward-target slicing
    date_to_row = dict(zip(df["sale_date"], df[target_col].astype(float)))
    unique_dates = sorted(list(date_to_row.keys()))
    min_date = unique_dates[0]

    # 2. Validation Phase (estimate out-of-sample sigma_e)
    # Origins are dates t where target window [t+1 ... t+H] lies within (train_end, val_end]
    val_origins: List[date] = []
    curr_origin = train_end_date
    while True:
        test_window_end = curr_origin + timedelta(days=horizon_days)
        if test_window_end > val_end_date:
            break
        val_origins.append(curr_origin)
        curr_origin += timedelta(days=stride_days)

    val_actuals: List[float] = []
    val_preds: List[float] = []

    for origin in val_origins:
        # History available at cutoff origin: strictly <= origin
        history_at_origin = df[df["sale_date"] <= origin].copy()
        if len(history_at_origin) < 7:
            continue

        result = forecaster.predict(history_at_origin, target_col=target_col)

        # Retrieve ground-truth actuals for target window [origin+1 ... origin+H]
        window_actuals = [
            date_to_row.get(origin + timedelta(days=step), 0.0)
            for step in range(1, horizon_days + 1)
        ]

        val_actuals.extend(window_actuals)
        val_preds.extend(result.point_forecasts)

    # Compute validation residual error standard deviation (units/day)
    if val_actuals:
        val_sigma_e = estimate_validation_sigma_e(val_actuals, val_preds)
    else:
        # Fallback to training RMSE if validation window is too short
        val_sigma_e = float(getattr(forecaster, "train_rmse", 1.0))

    # Set forecaster's empirical uncertainty estimate
    forecaster.set_sigma_e(val_sigma_e)

    # 3. Final Test Phase (strictly in test period)
    test_origins: List[date] = []
    curr_origin = val_end_date
    while True:
        test_window_end = curr_origin + timedelta(days=horizon_days)
        if test_window_end > test_end_date:
            break
        test_origins.append(curr_origin)
        curr_origin += timedelta(days=stride_days)

    test_actuals: List[float] = []
    test_preds: List[float] = []
    horizon_step_errors: Dict[int, List[float]] = {step: [] for step in range(1, horizon_days + 1)}

    for origin in test_origins:
        # Strictly history <= origin
        history_at_origin = df[df["sale_date"] <= origin].copy()
        result = forecaster.predict(history_at_origin, target_col=target_col)

        window_actuals = [
            date_to_row.get(origin + timedelta(days=step), 0.0)
            for step in range(1, horizon_days + 1)
        ]

        test_actuals.extend(window_actuals)
        test_preds.extend(result.point_forecasts)

        for step in range(1, horizon_days + 1):
            act = window_actuals[step - 1]
            pred = result.point_forecasts[step - 1]
            horizon_step_errors[step].append(abs(act - pred))

    overall_mae = calculate_mae(test_actuals, test_preds)
    overall_rmse = calculate_rmse(test_actuals, test_preds)
    overall_filtered_mape = calculate_filtered_mape(test_actuals, test_preds)

    per_horizon_mae = [
        float(np.mean(horizon_step_errors[step])) if horizon_step_errors[step] else 0.0
        for step in range(1, horizon_days + 1)
    ]

    return EvaluationSummary(
        model_name=forecaster.model_name,
        sku_id=sku_id,
        overall_mae=overall_mae,
        overall_rmse=overall_rmse,
        overall_filtered_mape=overall_filtered_mape,
        validation_sigma_e=val_sigma_e,
        evaluated_origins_count=len(test_origins),
        total_predictions_count=len(test_actuals),
        per_horizon_mae=per_horizon_mae,
    )
