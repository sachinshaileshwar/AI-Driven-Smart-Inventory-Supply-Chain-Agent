"""Pydantic schemas for Inventory Optimization endpoints."""

from __future__ import annotations

from typing import List
from pydantic import BaseModel

from backend.app.schemas.common import OptimizationSettings


class OptimizationDetailResponse(BaseModel):
    sku_id: str
    product_name: str
    supplier_id: str
    policy_name: str
    forecast_model: str
    current_stock: float
    pipeline_stock: float
    inventory_position: float
    extra_safety_buffer: float
    restock_warning_level: float
    suggested_order_size: float
    recommended_order_quantity: int
    should_reorder: bool
    expected_delivery_days: int
    base_lead_time_days: int
    average_daily_sales: float
    expected_daily_sales: float
    supplier_risk_status: str
    supplier_status_label: str
    recommendation_headline: str
    recommendation_detail: str
    supplier_notice: str
    unit_cost: float
    holding_cost_annual: float
    order_fixed_cost: float
    service_level_target: float
    forecast_sigma_e: float
    lead_time_variance: float
    technical_explanation: str


class OptimizationRecalculateResponse(BaseModel):
    status: str
    completed_at: str
    duration_seconds: float
    skus_processed: int
    settings: OptimizationSettings
    warnings: List[str]
