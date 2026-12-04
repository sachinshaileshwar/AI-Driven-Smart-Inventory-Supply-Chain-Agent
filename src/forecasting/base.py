"""Common forecasting abstractions, data contracts, and base forecaster interface.

Defines the ForecastResult dataclass adhering strictly to ARCHITECTURE.md §8.1
and provides the BaseForecaster abstract class with validation and non-negativity guarantees.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
import math
from typing import Any, List, Sequence
import pandas as pd


@dataclass(frozen=True)
class ForecastResult:
    """Immutable forecasting result payload matching ARCHITECTURE.md §8.1."""

    sku_id: str
    forecast_date: date
    horizon_days: int
    point_forecasts: List[float]  # Daily demand predictions for t+1 ... t+H
    total_forecast_demand: float  # Sum of predicted demand across horizon
    daily_mean_demand: float  # Expected daily demand over horizon
    forecast_std_error: float  # Historical validation RMSE / residual std (sigma_e)
    model_name: str  # e.g., "Naive", "MA7", "Ridge"

    def __post_init__(self) -> None:
        if self.horizon_days <= 0:
            raise ValueError(f"horizon_days must be positive, got {self.horizon_days}")
        if len(self.point_forecasts) != self.horizon_days:
            raise ValueError(
                f"point_forecasts length ({len(self.point_forecasts)}) does not match "
                f"horizon_days ({self.horizon_days})"
            )
        for i, val in enumerate(self.point_forecasts):
            if not math.isfinite(val):
                raise ValueError(f"Non-finite forecast value at index {i}: {val}")
            if val < 0.0:
                raise ValueError(f"Negative forecast value at index {i}: {val}")
        if self.forecast_std_error < 0.0 or not math.isfinite(self.forecast_std_error):
            raise ValueError(f"forecast_std_error must be finite and >= 0, got {self.forecast_std_error}")

    def to_dict(self) -> dict[str, Any]:
        """Convert result to dictionary representation."""
        return {
            "sku_id": self.sku_id,
            "forecast_date": self.forecast_date.isoformat(),
            "horizon_days": self.horizon_days,
            "point_forecasts": list(self.point_forecasts),
            "total_forecast_demand": round(self.total_forecast_demand, 4),
            "daily_mean_demand": round(self.daily_mean_demand, 4),
            "forecast_std_error": round(self.forecast_std_error, 4),
            "model_name": self.model_name,
        }


class BaseForecaster(ABC):
    """Abstract base class for SKU daily demand forecasters."""

    def __init__(self, model_name: str, horizon_days: int = 7) -> None:
        if horizon_days <= 0:
            raise ValueError(f"horizon_days must be positive, got {horizon_days}")
        self.model_name: str = model_name
        self.horizon_days: int = horizon_days
        self.is_fitted: bool = False
        self.sigma_e: float = 0.0  # Validation residual error standard deviation (units/day)

    def set_sigma_e(self, sigma_e: float) -> None:
        """Set the empirical out-of-sample validation residual standard deviation.

        Parameters
        ----------
        sigma_e : float
            Validation residual RMSE (units/day). Must be finite and non-negative.
        """
        if not math.isfinite(sigma_e) or sigma_e < 0.0:
            raise ValueError(f"sigma_e must be non-negative and finite, got {sigma_e}")
        self.sigma_e = float(sigma_e)

    def _validate_history(
        self,
        history: pd.DataFrame,
        min_rows: int,
        target_col: str = "units_sold",
    ) -> pd.DataFrame:
        """Validate input historical sales time series for an SKU.

        Parameters
        ----------
        history : pd.DataFrame
            DataFrame containing 'sale_date' and target_col.
        min_rows : int
            Minimum number of rows required by the model.
        target_col : str
            Name of target demand column.

        Returns
        -------
        pd.DataFrame
            Sorted, validated copy of history with standardized date objects.
        """
        if history is None or not isinstance(history, pd.DataFrame):
            raise ValueError("Input history must be a pandas DataFrame.")
        if history.empty:
            raise ValueError("Input history DataFrame is empty.")
        if target_col not in history.columns:
            raise ValueError(f"Required target column '{target_col}' not found in history.")
        if "sale_date" not in history.columns:
            raise ValueError("Required column 'sale_date' not found in history.")
        if len(history) < min_rows:
            raise ValueError(
                f"Model '{self.model_name}' requires at least {min_rows} historical observations, "
                f"but received {len(history)}."
            )

        df = history.copy()
        # Parse dates and convert to python date objects
        df["sale_date"] = pd.to_datetime(df["sale_date"]).dt.date
        df = df.sort_values("sale_date").reset_index(drop=True)

        # Validate that single-SKU series contains at most one observation per date
        if df["sale_date"].duplicated().any():
            raise ValueError(
                "Duplicate sale_date detected in single-SKU history series; "
                "each calendar date must appear at most once."
            )

        # Validate target column numeric values
        target_series = pd.to_numeric(df[target_col], errors="coerce")
        if target_series.isna().any():
            raise ValueError(f"Target column '{target_col}' contains missing or non-numeric values.")

        df[target_col] = target_series.astype(float)
        return df

    def _enforce_non_negative_finite(self, raw_preds: Sequence[float]) -> List[float]:
        """Enforce non-negativity and finite constraint on predicted values."""
        if len(raw_preds) != self.horizon_days:
            raise ValueError(
                f"Generated {len(raw_preds)} predictions, expected exactly {self.horizon_days}."
            )
        clean_preds: List[float] = []
        for val in raw_preds:
            fval = float(val)
            if not math.isfinite(fval):
                raise ValueError(f"Model '{self.model_name}' produced a non-finite prediction: {fval}")
            clean_preds.append(max(0.0, fval))
        return clean_preds

    def _build_result(
        self,
        sku_id: str,
        forecast_date: date,
        point_forecasts: Sequence[float],
    ) -> ForecastResult:
        """Construct a validated ForecastResult instance."""
        clean_preds = self._enforce_non_negative_finite(point_forecasts)
        total_demand = sum(clean_preds)
        daily_mean = total_demand / len(clean_preds) if clean_preds else 0.0

        return ForecastResult(
            sku_id=str(sku_id),
            forecast_date=forecast_date,
            horizon_days=self.horizon_days,
            point_forecasts=clean_preds,
            total_forecast_demand=float(total_demand),
            daily_mean_demand=float(daily_mean),
            forecast_std_error=float(self.sigma_e),
            model_name=self.model_name,
        )

    @abstractmethod
    def fit(self, history: pd.DataFrame, target_col: str = "units_sold") -> "BaseForecaster":
        """Fit model parameters on historical observations only."""
        pass

    @abstractmethod
    def predict(
        self,
        history: pd.DataFrame,
        target_col: str = "units_sold",
    ) -> ForecastResult:
        """Generate an H-day daily demand forecast for the SKU."""
        pass
