"""Machine learning demand forecaster using regularized Ridge Regression.

Adheres to ARCHITECTURE.md §2 and Prompt 4 Section 5:
- Uses shared causal tabular feature pipeline (lags, rolling statistics, calendar).
- Standardizes features using StandardScaler fit strictly on training data.
- Implements recursive multi-step forecasting for days t+1 ... t+H without future target leakage.
- Enforces non-negative finite demand predictions.
- Preserves training residuals and out-of-sample validation error tracking.
"""

from datetime import date, timedelta
from typing import List, Optional
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

from src.config import RANDOM_SEED
from src.forecasting.base import BaseForecaster, ForecastResult
from src.forecasting.feature_engineering import (
    FEATURE_COLUMNS,
    MIN_HISTORY_FOR_FEATURES,
    build_recursive_feature_vector,
    build_tabular_features,
)


class RidgeForecaster(BaseForecaster):
    """L2-regularized linear demand forecaster with recursive multi-step roll-forward.

    Parameters
    ----------
    alpha : float
        Regularization strength (default: 1.0). Larger values enforce stronger L2 shrinkage.
    horizon_days : int
        Forecast horizon in days (default: 7).
    min_history_days : int
        Minimum calendar observations required to train (default: 28 days).
    random_state : int
        Random seed for reproducibility (default: 42).
    """

    def __init__(
        self,
        alpha: float = 1.0,
        horizon_days: int = 7,
        min_history_days: int = 28,
        random_state: int = RANDOM_SEED,
    ) -> None:
        super().__init__(model_name="Ridge", horizon_days=horizon_days)
        if alpha < 0.0:
            raise ValueError(f"alpha must be non-negative, got {alpha}")
        if min_history_days < MIN_HISTORY_FOR_FEATURES:
            raise ValueError(
                f"min_history_days ({min_history_days}) must be at least "
                f"MIN_HISTORY_FOR_FEATURES ({MIN_HISTORY_FOR_FEATURES})"
            )

        self.alpha: float = alpha
        self.min_history_days: int = min_history_days
        self.random_state: int = random_state

        self.scaler: StandardScaler = StandardScaler()
        self.model: Ridge = Ridge(alpha=self.alpha, random_state=self.random_state)
        self.train_residuals: List[float] = []
        self.train_rmse: float = 0.0

    def fit(self, history: pd.DataFrame, target_col: str = "units_sold") -> "RidgeForecaster":
        """Fit scaler and Ridge regression parameters on historical training records only.

        Parameters
        ----------
        history : pd.DataFrame
            Single SKU daily series with 'sale_date' and target_col.
        target_col : str
            Target sales quantity column name.
        """
        valid_df = self._validate_history(
            history,
            min_rows=self.min_history_days,
            target_col=target_col,
        )

        tabular_df = build_tabular_features(valid_df, target_col=target_col, drop_na=True)
        if len(tabular_df) < 5:
            raise ValueError(
                f"Insufficient training observations after warm-up: {len(tabular_df)} rows. "
                f"Need at least 5 training samples."
            )

        X = tabular_df[list(FEATURE_COLUMNS)].values
        y = tabular_df[target_col].values

        # Fit scaler exclusively on training data
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled, y)

        # Calculate training predictions and residuals
        y_train_pred_raw = self.model.predict(X_scaled)
        y_train_pred = np.clip(y_train_pred_raw, 0.0, None)
        residuals = y - y_train_pred

        self.train_residuals = residuals.tolist()
        self.train_rmse = float(np.sqrt(np.mean(residuals**2)))
        self.is_fitted = True

        return self

    def predict(
        self,
        history: pd.DataFrame,
        target_col: str = "units_sold",
    ) -> ForecastResult:
        """Generate an H-day recursive forecast using fitted Ridge model.

        Parameters
        ----------
        history : pd.DataFrame
            Recent historical observations ending at the forecast cutoff date t.
            Must contain at least MIN_HISTORY_FOR_FEATURES (22) daily observations.
        target_col : str
            Target sales quantity column name.

        Returns
        -------
        ForecastResult
            Validated 7-day point forecasts.
        """
        if not self.is_fitted:
            raise RuntimeError(
                f"Model '{self.model_name}' has not been fitted yet. Call fit() before predict()."
            )

        valid_df = self._validate_history(
            history,
            min_rows=MIN_HISTORY_FOR_FEATURES,
            target_col=target_col,
        )

        forecast_date: date = valid_df["sale_date"].iloc[-1]
        sku_id: str = (
            str(valid_df["sku_id"].iloc[-1]) if "sku_id" in valid_df.columns else "UNKNOWN_SKU"
        )

        # Initialize recursive roll-forward demand buffer with observed history
        demand_buffer = valid_df[target_col].astype(float).tolist()

        point_forecasts: List[float] = []

        # Recursive multi-step prediction: step 1 ... H
        for step in range(1, self.horizon_days + 1):
            target_date = forecast_date + timedelta(days=step)

            # Construct feature vector using history and prior predictions
            feat_vec = build_recursive_feature_vector(demand_buffer, target_date=target_date)

            # Transform using fitted scaler (NEVER refit)
            feat_vec_scaled = self.scaler.transform(feat_vec.reshape(1, -1))

            # Predict raw value and apply non-negative constraint
            raw_pred = float(self.model.predict(feat_vec_scaled)[0])
            pred_clean = max(0.0, raw_pred)

            point_forecasts.append(pred_clean)
            # Roll forward: append prediction to buffer for subsequent steps
            demand_buffer.append(pred_clean)

        return self._build_result(sku_id, forecast_date, point_forecasts)
