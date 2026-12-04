"""Pydantic schemas for Demand Forecasting endpoints."""

from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field

ForecastModelName = Literal["Ridge", "MA7", "Naive"]


class ForecastProductItem(BaseModel):
    sku_id: str
    product_name: str
    default_model: str


class ForecastHistoryPoint(BaseModel):
    date: str
    units_sold: float


class ForecastPoint(BaseModel):
    step: str
    date: str
    predicted_units: float
    lower_bound: float
    upper_bound: float


class ForecastMetricsSummary(BaseModel):
    model_name: str
    model_display_name: str
    overall_mae: float
    overall_rmse: float
    validation_sigma_e: float
    total_7day_forecast: float
    daily_mean_forecast: float
    recent_30day_mean: float
    reliability_label: str
    reliability_tone: str
    plain_explanation: str


class ForecastEvaluationComparisonRow(BaseModel):
    model: str
    mae: float
    rmse: float
    sigma_e: float
    total_7day_forecast: float


class ForecastResponse(BaseModel):
    sku_id: str
    product_name: str
    horizon_days: int
    history: List[ForecastHistoryPoint]
    forecast: List[ForecastPoint]
    metrics: ForecastMetricsSummary


class ForecastEvaluationResponse(BaseModel):
    sku_id: str
    product_name: str
    comparisons: List[ForecastEvaluationComparisonRow]


class ForecastGenerateRequest(BaseModel):
    sku_id: str
    model_name: ForecastModelName = "Ridge"
    history_window_days: int = Field(default=60, ge=14, le=365)
