"""Typed data models for the chronological inventory simulation engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional

from src.supplier_risk.models import SupplierRiskSignal


@dataclass(frozen=True)
class SimulationConfig:
    """Configuration parameters shared identically across Policy A, B, and C."""

    base_lead_time_days: int = 7
    service_level_target: float = 0.95
    annual_holding_rate: float = 0.20
    order_fixed_cost: float = 50.0
    stockout_penalty_multiplier: float = 2.0
    random_seed: int = 42
    forecast_horizon_days: int = 7
    min_order_qty: int = 0
    fixed_rop_override: Optional[float] = None

    def __post_init__(self) -> None:
        if self.base_lead_time_days <= 0:
            raise ValueError("base_lead_time_days must be > 0.")
        if not (0.5 < self.service_level_target < 1.0):
            raise ValueError("service_level_target must be in (0.5, 1.0).")
        if self.annual_holding_rate <= 0.0:
            raise ValueError("annual_holding_rate must be > 0.")
        if self.order_fixed_cost < 0.0:
            raise ValueError("order_fixed_cost must be >= 0.")
        if self.stockout_penalty_multiplier < 0.0:
            raise ValueError("stockout_penalty_multiplier must be >= 0.")


@dataclass
class PurchaseOrder:
    """Represents a single replenishment purchase order in the simulation."""

    po_id: str
    sku_id: str
    policy_name: str
    order_date: date
    quantity: int
    expected_delivery_date: date
    actual_delivery_date: date
    nominal_lead_time_days: int
    expected_lead_time_days: int
    actual_lead_time_days: int
    realized_delay_days: int = 0
    arrived: bool = False


@dataclass(frozen=True)
class SupplierScheduleEvent:
    """Daily supplier condition combining visible parsed signal and latent delay.

    Strictly separates what the decision policy may observe (`visible_signal`)
    from what the physical world realizes when an order is placed
    (`realized_delay_days`).
    """

    event_date: date
    visible_signal: SupplierRiskSignal
    realized_delay_days: int = 0


@dataclass(frozen=True)
class DailySimulationRecord:
    """Complete state and cost ledger for one SKU on one simulation day."""

    sim_date: date
    day_index: int
    sku_id: str
    policy_name: str
    opening_inventory: float
    arriving_units: float
    available_inventory: float
    daily_demand: float
    demand_fulfilled: float
    demand_unfulfilled: float
    closing_inventory: float
    pipeline_inventory: float
    inventory_position: float
    reorder_point: float
    safety_stock: float
    eoq: float
    order_placed: bool
    order_quantity: int
    order_placement_date: Optional[date]
    expected_delivery_date: Optional[date]
    actual_delivery_date: Optional[date]
    supplier_risk_status: str
    reported_delay_days: Optional[int]
    realized_delay_days: int
    effective_lead_time_days: int
    holding_cost: float
    ordering_cost: float
    stockout_cost: float
    total_daily_cost: float


@dataclass(frozen=True)
class SKUSimulationMetrics:
    """Aggregated performance metrics for a single SKU under one policy."""

    sku_id: str
    policy_name: str
    simulation_days: int
    total_demand: float
    units_fulfilled: float
    units_unfulfilled: float
    stockout_days: int
    stockout_frequency: float
    stockout_units: float
    fill_rate: float
    average_inventory: float
    total_holding_cost: float
    average_daily_holding_cost: float
    ordering_cost: float
    stockout_cost: float
    total_inventory_cost: float
    number_of_purchase_orders: int
    average_replenishment_lead_time: float


@dataclass
class SKUSimulationResult:
    """Full simulation trace and metrics for one SKU under one policy."""

    sku_id: str
    policy_name: str
    initial_inventory: float
    unit_cost: float
    daily_records: List[DailySimulationRecord]
    purchase_orders: List[PurchaseOrder]
    metrics: SKUSimulationMetrics


@dataclass
class PolicySimulationResult:
    """Aggregated simulation results across all evaluated SKUs for one policy."""

    policy_name: str
    start_date: date
    end_date: date
    simulation_days: int
    sku_count: int
    total_demand: float
    units_fulfilled: float
    units_unfulfilled: float
    stockout_days: int
    stockout_frequency: float
    stockout_units: float
    fill_rate: float
    average_inventory: float
    total_holding_cost: float
    average_daily_holding_cost: float
    ordering_cost: float
    stockout_cost: float
    total_inventory_cost: float
    number_of_purchase_orders: int
    average_replenishment_lead_time: float
    sku_results: List[SKUSimulationResult] = field(default_factory=list)


@dataclass
class PolicyComparisonReport:
    """Structured side-by-side comparison of Policy A, Policy B, and Policy C."""

    created_at: str
    start_date: str
    end_date: str
    simulation_days: int
    skus_evaluated: List[str]
    config: Dict[str, Any]
    policies: Dict[str, PolicySimulationResult]
    comparison_rows: List[Dict[str, Any]]
    artifact_paths: Dict[str, str] = field(default_factory=dict)

