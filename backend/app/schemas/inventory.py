"""Pydantic schemas for Inventory endpoints."""

from __future__ import annotations

from typing import List
from pydantic import BaseModel


class InventoryItem(BaseModel):
    sku_id: str
    product_name: str
    supplier_id: str
    available_stock: float
    pipeline_stock: float
    inventory_position: float
    average_daily_sales: float
    expected_daily_demand: float
    expected_delivery_days: int
    base_lead_time_days: int
    reorder_point: float
    safety_stock: float
    suggested_order_qty: int
    should_reorder: bool
    unit_cost: float
    stock_status: str
    stock_condition_label: str
    supplier_risk_status: str
    supplier_status_label: str


class SalesTrendPoint(BaseModel):
    date: str
    units_sold: float


class InventoryDetailResponse(BaseModel):
    item: InventoryItem
    sales_trend: List[SalesTrendPoint]


class InventorySummaryResponse(BaseModel):
    total_products: int
    total_available_stock: int
    restock_needed_count: int
    running_low_count: int
    healthy_count: int
    out_of_stock_count: int
    average_reorder_point: float


class InventoryListResponse(BaseModel):
    total: int
    items: List[InventoryItem]
