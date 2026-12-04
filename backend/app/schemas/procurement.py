"""Pydantic schemas for Procurement Recommendations endpoints."""

from __future__ import annotations

from typing import List
from pydantic import BaseModel


class ProcurementRecommendationItem(BaseModel):
    sku_id: str
    product_name: str
    supplier_id: str
    current_stock: float
    pipeline_stock: float
    inventory_position: float
    restock_warning_level: float
    suggested_quantity: int
    should_reorder: bool
    priority: str
    priority_label: str
    reason: str
    supplier_risk_status: str
    supplier_status_label: str
    expected_delivery_days: int
    unit_cost: float
    estimated_order_cost: float
    technical_explanation: str


class ProcurementRecommendationsResponse(BaseModel):
    total_evaluated: int
    orders_suggested: int
    total_suggested_units: int
    estimated_total_cost: float
    advisory_notice: str
    recommendations: List[ProcurementRecommendationItem]
