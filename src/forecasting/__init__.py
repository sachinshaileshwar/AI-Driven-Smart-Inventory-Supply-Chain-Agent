"""Module 2: Demand Forecasting package.

Exposes base interfaces, baseline predictors, machine learning models,
feature engineering tools, and evaluation metrics.
"""

from src.forecasting.base import BaseForecaster, ForecastResult
from src.forecasting.baselines import (
    MA7Forecaster,
    NaiveForecaster,
    SeasonalNaiveForecaster,
)
from src.forecasting.evaluation import (
    EvaluationSummary,
    HorizonEvaluation,
    calculate_filtered_mape,
    calculate_mae,
    calculate_metrics,
    calculate_rmse,
    estimate_validation_sigma_e,
    run_chronological_evaluation_single_sku,
)
from src.forecasting.feature_engineering import (
    CALENDAR_COLUMNS,
    FEATURE_COLUMNS,
    LAG_COLUMNS,
    MIN_HISTORY_FOR_FEATURES,
    ROLLING_COLUMNS,
    build_recursive_feature_vector,
    build_tabular_features,
    extract_calendar_features,
)
from src.forecasting.ml_forecaster import RidgeForecaster

__all__ = [
    "BaseForecaster",
    "ForecastResult",
    "NaiveForecaster",
    "MA7Forecaster",
    "SeasonalNaiveForecaster",
    "RidgeForecaster",
    "FEATURE_COLUMNS",
    "LAG_COLUMNS",
    "ROLLING_COLUMNS",
    "CALENDAR_COLUMNS",
    "MIN_HISTORY_FOR_FEATURES",
    "build_tabular_features",
    "build_recursive_feature_vector",
    "extract_calendar_features",
    "calculate_mae",
    "calculate_rmse",
    "calculate_filtered_mape",
    "calculate_metrics",
    "estimate_validation_sigma_e",
    "run_chronological_evaluation_single_sku",
    "EvaluationSummary",
    "HorizonEvaluation",
]
