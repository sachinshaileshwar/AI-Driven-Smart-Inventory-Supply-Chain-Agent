"""Pydantic schemas for Dashboard endpoints."""

from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel

from backend.app.schemas.common import OptimizationSettings


class DemandSeriesPoint(BaseModel):
    date: str
    actual_units: Optional[float] = None
    forecast_units: Optional[float] = None


class SupplierClassificationSlice(BaseModel):
    status: str
    label: str
    count: int


class HealthMetricBar(BaseModel):
    label: str
    percentage: float
    status: str


class AttentionProductItem(BaseModel):
    sku_id: str
    product_name: str
    available_stock: float
    reorder_point: float
    suggested_order_qty: int
    supplier_status: str
    supplier_label: str
    action_needed: str


class DashboardOverviewResponse(BaseModel):
    products_tracked: int
    total_stock_available: int
    products_to_restock: int
    supplier_issues: int
    active_alerts_count: int
    last_updated: str
    settings: OptimizationSettings
    demand_series: List[DemandSeriesPoint]
    supplier_breakdown: List[SupplierClassificationSlice]
    attention_items: List[AttentionProductItem]


class DashboardAlertItem(BaseModel):
    sku_id: str
    product_name: str
    supplier_id: str
    alert_type: str
    severity: str
    title: str
    message: str


class DashboardAlertsResponse(BaseModel):
    total_alerts: int
    alerts: List[DashboardAlertItem]


class InventoryHealthResponse(BaseModel):
    total_products: int
    healthy_count: int
    running_low_count: int
    restock_needed_count: int
    out_of_stock_count: int
    health_bars: List[HealthMetricBar]


class RecentActivityItem(BaseModel):
    sku_id: str
    product_name: str
    supplier_id: str
    event_date: str
    classification: str
    label: str
    summary: str
    is_synthetic: bool


class RecentActivityResponse(BaseModel):
    items: List[RecentActivityItem]
