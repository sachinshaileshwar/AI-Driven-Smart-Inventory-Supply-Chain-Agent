"""Pydantic schemas for Policy Performance & Simulation endpoints."""

from __future__ import annotations

from typing import Any, Dict, List
from pydantic import BaseModel, Field


class PolicyComparisonRow(BaseModel):
    policy_name: str
    display_name: str
    sku_count: int
    simulation_days: int
    total_demand: float
    units_fulfilled: float
    units_unfulfilled: float
    stockout_days: int
    stockout_frequency: float
    fill_rate: float
    average_inventory: float
    total_holding_cost: float
    average_daily_holding_cost: float
    ordering_cost: float
    stockout_cost: float
    total_inventory_cost: float
    number_of_purchase_orders: int
    average_replenishment_lead_time: float


class SKUSimulationMetricRow(BaseModel):
    sku_id: str
    product_name: str
    policy_name: str
    total_demand: float
    units_fulfilled: float
    units_unfulfilled: float
    stockout_days: int
    stockout_frequency: float
    fill_rate: float
    average_inventory: float
    total_holding_cost: float
    ordering_cost: float
    stockout_cost: float
    total_inventory_cost: float
    number_of_purchase_orders: int
    average_replenishment_lead_time: float


class PolicyComparisonResponse(BaseModel):
    selected_policy: str
    start_date: str
    end_date: str
    simulation_days: int
    skus_evaluated: List[str]
    config: Dict[str, Any]
    policies: List[PolicyComparisonRow]
    sku_results: List[SKUSimulationMetricRow]


class PolicySimulateRequest(BaseModel):
    top_n_skus: int = Field(default=5, ge=1, le=20)
    service_level: float = Field(default=0.95, gt=0.5, lt=1.0)
    base_lead_time_days: int = Field(default=7, ge=1, le=60)
    random_seed: int = Field(default=42, ge=0)
