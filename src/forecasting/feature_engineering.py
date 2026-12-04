"""Time-series feature engineering pipeline for daily SKU retail demand forecasting.

Constructs strictly causal features:
- Lagged demand: 1, 2, 3, 7, 14, 21 days
- Rolling statistics (shifted by 1): 7-day mean, 7-day std, 14-day mean
- Calendar features: day_of_week, is_weekend, day_of_month, month

Guarantees zero data leakage:
For any target date t, all lag and rolling features are derived exclusively
from observations on or before t - 1.
"""

from datetime import date
from typing import Final, List, Tuple
import numpy as np
import pandas as pd

# Canonical feature subsets
LAG_COLUMNS: Final[Tuple[str, ...]] = (
    "lag_1",
    "lag_2",
    "lag_3",
    "lag_7",
    "lag_14",
    "lag_21",
)
ROLLING_COLUMNS: Final[Tuple[str, ...]] = (
    "rolling_mean_7",
    "rolling_std_7",
    "rolling_mean_14",
)
CALENDAR_COLUMNS: Final[Tuple[str, ...]] = (
    "day_of_week",
    "is_weekend",
    "day_of_month",
    "month",
)
FEATURE_COLUMNS: Final[Tuple[str, ...]] = (
    *LAG_COLUMNS,
    *ROLLING_COLUMNS,
    *CALENDAR_COLUMNS,
)

MIN_HISTORY_FOR_FEATURES: Final[int] = 22  # Maximum lag (21) + 1 observation


def extract_calendar_features(target_date: date) -> dict[str, float]:
    """Derive deterministic calendar features for a given date."""
    dow = target_date.weekday()  # Monday=0 ... Sunday=6
    return {
        "day_of_week": float(dow),
        "is_weekend": 1.0 if dow in (5, 6) else 0.0,
        "day_of_month": float(target_date.day),
        "month": float(target_date.month),
    }


def build_tabular_features(
    series_df: pd.DataFrame,
    target_col: str = "units_sold",
    drop_na: bool = True,
) -> pd.DataFrame:
    """Build causal tabular feature matrix for an individual SKU time series.

    Parameters
    ----------
    series_df : pd.DataFrame
        Historical records for a single SKU containing 'sale_date' and target_col.
    target_col : str
        Column name of daily sales quantity.
    drop_na : bool
        If True, drops rows with NaN values resulting from lag/rolling window warm-up.

    Returns
    -------
    pd.DataFrame
        Enriched DataFrame with FEATURE_COLUMNS and target_col, sorted chronologically.
    """
    if series_df is None or not isinstance(series_df, pd.DataFrame):
        raise ValueError("Input series_df must be a pandas DataFrame.")
    if series_df.empty:
        raise ValueError("Input series_df is empty.")
    if target_col not in series_df.columns:
        raise ValueError(f"Target column '{target_col}' not found in DataFrame.")
    if "sale_date" not in series_df.columns:
        raise ValueError("Column 'sale_date' not found in DataFrame.")

    # Guard against multi-SKU mixing
    if "sku_id" in series_df.columns and series_df["sku_id"].nunique() > 1:
        raise ValueError(
            f"build_tabular_features expects a single SKU series, but found {series_df['sku_id'].nunique()} SKUs."
        )

    df = series_df.copy()
    df["sale_date"] = pd.to_datetime(df["sale_date"]).dt.date
    df = df.sort_values("sale_date").reset_index(drop=True)

    y = pd.to_numeric(df[target_col], errors="coerce").astype(float)
    if y.isna().any():
        raise ValueError(f"Target column '{target_col}' contains non-numeric or NaN values.")

    # 1. Lags (strictly using t-1, t-2, ... so target day t cannot enter features)
    df["lag_1"] = y.shift(1)
    df["lag_2"] = y.shift(2)
    df["lag_3"] = y.shift(3)
    df["lag_7"] = y.shift(7)
    df["lag_14"] = y.shift(14)
    df["lag_21"] = y.shift(21)

    # 2. Rolling statistics shifted by 1
    # shift(1) guarantees that demand on date t does not leak into rolling windows for date t
    shifted_y = y.shift(1)
    df["rolling_mean_7"] = shifted_y.rolling(window=7, min_periods=7).mean()
    rolling_std = shifted_y.rolling(window=7, min_periods=7).std()
    df["rolling_std_7"] = rolling_std.fillna(0.0)  # Standard deviation is 0.0 for constant demand
    df["rolling_mean_14"] = shifted_y.rolling(window=14, min_periods=14).mean()

    # 3. Calendar features
    dates = pd.to_datetime(df["sale_date"])
    df["day_of_week"] = dates.dt.dayofweek.astype(float)
    df["is_weekend"] = dates.dt.dayofweek.isin([5, 6]).astype(float)
    df["day_of_month"] = dates.dt.day.astype(float)
    df["month"] = dates.dt.month.astype(float)

    if drop_na:
        df = df.dropna(subset=list(FEATURE_COLUMNS)).reset_index(drop=True)

    return df


def build_recursive_feature_vector(
    historical_demands: List[float],
    target_date: date,
) -> np.ndarray:
    """Construct a 1D feature vector for recursive multi-step prediction.

    Parameters
    ----------
    historical_demands : List[float]
        Sequence of past daily demands up to step k - 1 (including observed
        history and previously predicted recursive values).
        Must have at least MIN_HISTORY_FOR_FEATURES (22) items.
    target_date : date
        The forward calendar date being predicted.

    Returns
    -------
    np.ndarray
        1D array of length len(FEATURE_COLUMNS) matching the tabular training columns.
    """
    if len(historical_demands) < MIN_HISTORY_FOR_FEATURES:
        raise ValueError(
            f"Need at least {MIN_HISTORY_FOR_FEATURES} demand history values to compute lag_21 "
            f"and rolling features, but got {len(historical_demands)}."
        )

    # 1. Lags
    # historical_demands[-1] is demand at target_date - 1 day
    lag_1 = float(historical_demands[-1])
    lag_2 = float(historical_demands[-2])
    lag_3 = float(historical_demands[-3])
    lag_7 = float(historical_demands[-7])
    lag_14 = float(historical_demands[-14])
    lag_21 = float(historical_demands[-21])

    # 2. Rolling statistics over trailing 7 and 14 days
    last_7 = historical_demands[-7:]
    last_14 = historical_demands[-14:]

    rolling_mean_7 = float(np.mean(last_7))
    rolling_std_7 = float(np.std(last_7, ddof=1)) if len(last_7) > 1 else 0.0
    if not np.isfinite(rolling_std_7):
        rolling_std_7 = 0.0
    rolling_mean_14 = float(np.mean(last_14))

    # 3. Calendar features
    cal = extract_calendar_features(target_date)

    feature_vals = [
        lag_1,
        lag_2,
        lag_3,
        lag_7,
        lag_14,
        lag_21,
        rolling_mean_7,
        rolling_std_7,
        rolling_mean_14,
        cal["day_of_week"],
        cal["is_weekend"],
        cal["day_of_month"],
        cal["month"],
    ]

    return np.array(feature_vals, dtype=np.float64)
