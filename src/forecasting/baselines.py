"""Statistical baseline forecasting models: Naive, 7-Day Moving Average (MA7), and Seasonal Naive.

Adheres strictly to ARCHITECTURE.md §2 and Prompt 4 Section 3.

Handling of Missing Calendar Dates:
-----------------------------------
All baseline models (Naive, MA7, SeasonalNaive) operate on continuous daily series
produced by upstream calendar regularization (e.g., `src.data.preprocessor`). Missing
non-trading calendar dates within an active SKU's commercial lifespan are explicitly
imputed with zero sales (`units_sold = 0.0, is_imputed_zero = True`). If an unregularized
series containing missing dates were provided, MA7 would compute an arithmetic mean
over the previous 7 recorded transaction events rather than the previous 7 calendar
days, artificially inflating the true daily rate. Therefore, upstream calendar
regularization is mandatory, and the forecasters validate that input histories maintain
strict chronological order without duplicate calendar dates.
"""

from typing import Optional
import numpy as np
import pandas as pd

from src.forecasting.base import BaseForecaster, ForecastResult


class NaiveForecaster(BaseForecaster):
    """Naive demand baseline forecaster.

    Repeats the most recent observed daily demand value across all forward
    forecast days in the horizon:
        d_hat_{t+k} = d_t  for k = 1, ..., H
    """

    def __init__(self, horizon_days: int = 7) -> None:
        super().__init__(model_name="Naive", horizon_days=horizon_days)

    def fit(self, history: pd.DataFrame, target_col: str = "units_sold") -> "NaiveForecaster":
        """Validate input series and mark model as fitted.

        Requires at least 1 historical observation.
        """
        valid_df = self._validate_history(history, min_rows=1, target_col=target_col)
        self.is_fitted = True
        return self

    def predict(
        self,
        history: pd.DataFrame,
        target_col: str = "units_sold",
    ) -> ForecastResult:
        """Generate an H-day forecast repeating the most recent daily demand observation."""
        valid_df = self._validate_history(history, min_rows=1, target_col=target_col)
        self.is_fitted = True

        last_observed_demand = float(valid_df[target_col].iloc[-1])
        forecast_date = valid_df["sale_date"].iloc[-1]
        sku_id = str(valid_df["sku_id"].iloc[-1]) if "sku_id" in valid_df.columns else "UNKNOWN_SKU"

        point_forecasts = [last_observed_demand] * self.horizon_days
        return self._build_result(sku_id, forecast_date, point_forecasts)


class MA7Forecaster(BaseForecaster):
    """Seven-day Moving Average (MA7) demand baseline forecaster.

    Calculates the arithmetic mean of the most recent 7 observed daily demand
    values and projects it as the daily forecast for each forward day:
        d_hat_{t+k} = (1 / 7) * sum_{i=0}^6 d_{t-i}  for k = 1, ..., H
    """

    def __init__(self, window_size: int = 7, horizon_days: int = 7) -> None:
        super().__init__(model_name="MA7", horizon_days=horizon_days)
        if window_size <= 0:
            raise ValueError(f"window_size must be positive, got {window_size}")
        self.window_size: int = window_size

    def fit(self, history: pd.DataFrame, target_col: str = "units_sold") -> "MA7Forecaster":
        """Validate input series has at least window_size observations."""
        valid_df = self._validate_history(history, min_rows=self.window_size, target_col=target_col)
        self.is_fitted = True
        return self

    def predict(
        self,
        history: pd.DataFrame,
        target_col: str = "units_sold",
    ) -> ForecastResult:
        """Generate an H-day forecast projecting the 7-day trailing moving average."""
        valid_df = self._validate_history(history, min_rows=self.window_size, target_col=target_col)
        self.is_fitted = True

        recent_values = valid_df[target_col].iloc[-self.window_size :].values
        ma_demand = float(np.mean(recent_values))

        forecast_date = valid_df["sale_date"].iloc[-1]
        sku_id = str(valid_df["sku_id"].iloc[-1]) if "sku_id" in valid_df.columns else "UNKNOWN_SKU"

        point_forecasts = [ma_demand] * self.horizon_days
        return self._build_result(sku_id, forecast_date, point_forecasts)


class SeasonalNaiveForecaster(BaseForecaster):
    """Optional 7-day Seasonal Naive baseline.

    Repeats the day-of-week demand from exactly 7 days prior:
        d_hat_{t+k} = d_{t - 7 + k}  for k = 1, ..., 7
    Provided as an auxiliary reference; does not replace Naive or MA7.
    """

    def __init__(self, season_length: int = 7, horizon_days: int = 7) -> None:
        super().__init__(model_name="SeasonalNaive", horizon_days=horizon_days)
        if season_length != horizon_days:
            raise ValueError("SeasonalNaive currently requires season_length == horizon_days")
        self.season_length: int = season_length

    def fit(self, history: pd.DataFrame, target_col: str = "units_sold") -> "SeasonalNaiveForecaster":
        valid_df = self._validate_history(history, min_rows=self.season_length, target_col=target_col)
        self.is_fitted = True
        return self

    def predict(
        self,
        history: pd.DataFrame,
        target_col: str = "units_sold",
    ) -> ForecastResult:
        valid_df = self._validate_history(history, min_rows=self.season_length, target_col=target_col)
        self.is_fitted = True

        recent_season = valid_df[target_col].iloc[-self.season_length :].tolist()
        forecast_date = valid_df["sale_date"].iloc[-1]
        sku_id = str(valid_df["sku_id"].iloc[-1]) if "sku_id" in valid_df.columns else "UNKNOWN_SKU"

        return self._build_result(sku_id, forecast_date, recent_season)
