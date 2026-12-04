"""Inventory simulation and three-policy comparison module.

Provides chronological multi-day discrete-event inventory simulation for
Policy A (Fixed-Threshold), Policy B (Forecast-Driven), and Policy C
(Forecast + Supplier-Risk-Adaptive) with zero future-data leakage.
"""

from src.simulation.engine import run_sku_simulation
from src.simulation.metrics import compute_policy_metrics, compute_sku_metrics
from src.simulation.models import (
    DailySimulationRecord,
    PolicyComparisonReport,
    PolicySimulationResult,
    PurchaseOrder,
    SimulationConfig,
    SKUSimulationResult,
    SupplierScheduleEvent,
)
from src.simulation.service import SimulationService, run_three_policy_comparison

__all__ = [
    "SimulationConfig",
    "PurchaseOrder",
    "SupplierScheduleEvent",
    "DailySimulationRecord",
    "SKUSimulationResult",
    "PolicySimulationResult",
    "PolicyComparisonReport",
    "run_sku_simulation",
    "compute_sku_metrics",
    "compute_policy_metrics",
    "SimulationService",
    "run_three_policy_comparison",
]

