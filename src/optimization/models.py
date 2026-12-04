"""Inventory optimization and decision support data contracts.

Defines immutable typed models for:
- InventoryOptimizationInput (alias: OptimizationParameters)
- SafetyStockResult
- ReorderPointResult
- EOQResult
- InventoryAlert
- ReplenishmentRecommendation (alias: InventoryRecommendation)

All mathematical models and assumptions strictly adhere to ARCHITECTURE.md §8.1,
§14.1, §14.2, and §14.3.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import math
from typing import List, Optional


# ---------------------------------------------------------------------------
# Valid policy names
# ---------------------------------------------------------------------------
VALID_POLICIES = frozenset({"Policy A", "Policy B", "Policy C"})


# ---------------------------------------------------------------------------
# Service-level Z-score lookup
# ---------------------------------------------------------------------------
SERVICE_LEVEL_Z_MAP: dict[float, float] = {
    0.80: 0.842,
    0.85: 1.036,
    0.90: 1.282,
    0.95: 1.645,
    0.99: 2.326,
}


def service_level_to_z(target: float) -> float:
    """Return the Z-score for a target cycle service level.

    Performs an exact look-up for the five standard levels in
    ``SERVICE_LEVEL_Z_MAP`` and falls back to linear interpolation for
    values in between. Values outside [0.80, 0.99] raise ``ValueError``.

    Parameters
    ----------
    target:
        Target cycle service level in (0, 1), e.g. 0.95 for 95%.

    Returns
    -------
    float
        Corresponding Z-score (dimensionless).
    """
    if not math.isfinite(target) or not (0.0 < target < 1.0):
        raise ValueError(
            f"service_level_target must be a finite float strictly in (0, 1), got {target}"
        )
    if target in SERVICE_LEVEL_Z_MAP:
        return SERVICE_LEVEL_Z_MAP[target]
    sorted_levels = sorted(SERVICE_LEVEL_Z_MAP)
    if target < sorted_levels[0] or target > sorted_levels[-1]:
        raise ValueError(
            f"service_level_target {target} is outside the supported range "
            f"[{sorted_levels[0]}, {sorted_levels[-1]}]. "
            f"Supported exact values: {sorted_levels}"
        )
    for lo, hi in zip(sorted_levels, sorted_levels[1:]):
        if lo <= target <= hi:
            z_lo = SERVICE_LEVEL_Z_MAP[lo]
            z_hi = SERVICE_LEVEL_Z_MAP[hi]
            alpha = (target - lo) / (hi - lo)
            return z_lo + alpha * (z_hi - z_lo)
    raise ValueError(f"Cannot map service_level_target={target} to a Z-score.")


# ---------------------------------------------------------------------------
# Sub-component Results & Alerts
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SafetyStockResult:
    """Structured result of safety stock computation.

    Units
    -----
    - safety_stock:       units (non-negative float)
    - z_score:            dimensionless
    - demand_uncertainty: units/day (σ_D for Policy A, σ_e for Policy B/C)
    - lead_time_days:     days (L₀ or L_eff)
    - lead_time_variance: days² (σ_L²)
    """

    safety_stock: float
    policy_name: str
    z_score: float
    demand_uncertainty: float
    uncertainty_type: str  # "HISTORICAL_DEMAND_STD" or "FORECAST_RESIDUAL_STD"
    lead_time_days: float
    lead_time_variance: float
    is_bivariate: bool
    formula_str: str


@dataclass(frozen=True)
class ReorderPointResult:
    """Structured result of Reorder Point (ROP) computation.

    Formula: ROP = LTD + SS

    Units
    -----
    - reorder_point:            units (non-negative float)
    - lead_time_demand:         units (forecasted demand over effective lead time)
    - safety_stock:             units
    - effective_lead_time_days: days (L_eff = L₀ + ΔL)
    """

    reorder_point: float
    lead_time_demand: float
    safety_stock: float
    effective_lead_time_days: int
    formula_str: str


@dataclass(frozen=True)
class EOQResult:
    """Structured result of Economic Order Quantity (EOQ) computation.

    Formula: EOQ = √(2 K D_annual / h), where h = c × i

    Units
    -----
    - eoq:                          units
    - annual_demand:                units/year (D_annual = d̄ × 365)
    - order_fixed_cost:             $/order (K)
    - annual_holding_cost_per_unit: $/unit/year (h = c × i)
    - unit_cost:                    $/unit (c)
    - annual_holding_rate:          fraction/year (i)
    """

    eoq: float
    annual_demand: float
    order_fixed_cost: float
    annual_holding_cost_per_unit: float
    unit_cost: float
    annual_holding_rate: float
    formula_str: str


@dataclass(frozen=True)
class InventoryAlert:
    """Structured operational inventory or supply chain alert.

    Alert Types
    -----------
    - LOW_INVENTORY: On-hand stock is at or below safety stock.
    - REORDER_REQUIRED: Inventory position is at or below reorder point.
    - CONFIRMED_SUPPLIER_DELAY: Supplier confirmed an explicit delivery delay.
    - POTENTIAL_SUPPLIER_DISRUPTION: Qualitative disruption reported without confirmed delay.
    - INSUFFICIENT_DATA: Missing or truncated history/forecast reducing recommendation confidence.
    """

    alert_type: str
    severity: str  # "CRITICAL", "HIGH", "MEDIUM", "INFO"
    message: str
    sku_id: str
    supplier_id: Optional[str] = None


# ---------------------------------------------------------------------------
# Input Data Contract: InventoryOptimizationInput (alias: OptimizationParameters)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class InventoryOptimizationInput:
    """Typed input payload required to perform single-SKU inventory optimization.

    Units
    -----
    - Costs:             $ per unit (c), $ per order (K), fraction per year (i).
    - Demand:            units / day.
    - Lead times:        days.
    - Variance:          days² (for lead-time variance).
    - Service level:     fraction in (0, 1).
    - Z:                 dimensionless normal-distribution Z-score.
    """

    # Identification
    sku_id: str

    # Demand information
    historical_daily_demands: List[float]
    forecast_point_forecasts: List[float]
    forecast_std_error: float  # σ_e (units/day)

    # Supplier lead-time information
    base_lead_time_days: int  # L₀ (days)
    confirmed_delay_days: int  # ΔL (days; 0 if normal or disruption)
    lead_time_variance: float  # σ_L² (days²)
    variance_source: str  # "EMPIRICAL_HISTORICAL", "CONFIGURED_EXPERIMENTAL_TIER", "NONE"

    # Current inventory position
    on_hand_inventory: float  # OH (units)
    pipeline_inventory: float  # PO (units)

    # Service level
    service_level_target: float  # e.g., 0.95
    z_score: float  # e.g., 1.645

    # Cost parameters
    unit_cost: float  # c ($/unit)
    annual_holding_rate: float  # i (fraction/year, e.g. 0.20)
    order_fixed_cost: float  # K ($/order)
    min_order_qty: int  # minimum units per order (0 if none)

    # Context & Risk Provenance
    supplier_risk_status: str  # "CONFIRMED_DELAY", "POTENTIAL_DISRUPTION", "NORMAL_STATUS", "UNCLASSIFIED"
    supplier_risk_evidence: str
    policy_name: str  # "Policy A", "Policy B", "Policy C"

    # Optional metadata
    product_name: Optional[str] = None
    supplier_id: Optional[str] = None

    def __post_init__(self) -> None:
        self._validate()

    def _validate(self) -> None:
        """Enforce strict domain invariant constraints across all fields."""
        if not self.sku_id or not self.sku_id.strip():
            raise ValueError("sku_id must be a non-empty string.")

        if self.policy_name not in VALID_POLICIES:
            raise ValueError(
                f"policy_name must be one of {sorted(VALID_POLICIES)}, got '{self.policy_name}'."
            )

        if not self.historical_daily_demands:
            raise ValueError("historical_daily_demands must not be empty.")
        for i, d in enumerate(self.historical_daily_demands):
            if not math.isfinite(d):
                raise ValueError(f"historical_daily_demands[{i}] is non-finite: {d}")
            if d < 0.0:
                raise ValueError(f"historical_daily_demands[{i}] is negative: {d}")

        if not self.forecast_point_forecasts:
            raise ValueError("forecast_point_forecasts must not be empty.")
        for i, f in enumerate(self.forecast_point_forecasts):
            if not math.isfinite(f):
                raise ValueError(f"forecast_point_forecasts[{i}] is non-finite: {f}")
            if f < 0.0:
                raise ValueError(f"forecast_point_forecasts[{i}] is negative: {f}")

        if not math.isfinite(self.forecast_std_error) or self.forecast_std_error < 0.0:
            raise ValueError(
                f"forecast_std_error must be finite and >= 0, got {self.forecast_std_error}"
            )

        if self.base_lead_time_days <= 0:
            raise ValueError(
                f"base_lead_time_days must be positive, got {self.base_lead_time_days}"
            )
        if self.confirmed_delay_days < 0:
            raise ValueError(
                f"confirmed_delay_days must be >= 0, got {self.confirmed_delay_days}"
            )

        if not math.isfinite(self.lead_time_variance) or self.lead_time_variance < 0.0:
            raise ValueError(
                f"lead_time_variance must be finite and >= 0, got {self.lead_time_variance}"
            )
        valid_sources = {"EMPIRICAL_HISTORICAL", "CONFIGURED_EXPERIMENTAL_TIER", "NONE"}
        if self.variance_source not in valid_sources:
            raise ValueError(
                f"variance_source must be one of {valid_sources}, got '{self.variance_source}'."
            )

        if not math.isfinite(self.on_hand_inventory) or self.on_hand_inventory < 0.0:
            raise ValueError(
                f"on_hand_inventory must be finite and >= 0, got {self.on_hand_inventory}"
            )
        if not math.isfinite(self.pipeline_inventory) or self.pipeline_inventory < 0.0:
            raise ValueError(
                f"pipeline_inventory must be finite and >= 0, got {self.pipeline_inventory}"
            )

        if not math.isfinite(self.service_level_target) or not (0.0 < self.service_level_target < 1.0):
            raise ValueError(
                f"service_level_target must be in (0, 1), got {self.service_level_target}"
            )
        if not math.isfinite(self.z_score) or self.z_score <= 0.0:
            raise ValueError(f"z_score must be finite and > 0, got {self.z_score}")

        if not math.isfinite(self.unit_cost) or self.unit_cost <= 0.0:
            raise ValueError(f"unit_cost must be finite and > 0, got {self.unit_cost}")
        if not math.isfinite(self.annual_holding_rate) or self.annual_holding_rate <= 0.0:
            raise ValueError(
                f"annual_holding_rate must be finite and > 0, got {self.annual_holding_rate}"
            )
        if not math.isfinite(self.order_fixed_cost) or self.order_fixed_cost <= 0.0:
            raise ValueError(
                f"order_fixed_cost must be finite and > 0, got {self.order_fixed_cost}"
            )
        if self.min_order_qty < 0:
            raise ValueError(f"min_order_qty must be >= 0, got {self.min_order_qty}")

        if not self.supplier_risk_evidence or not self.supplier_risk_evidence.strip():
            raise ValueError("supplier_risk_evidence must be a non-empty string.")


# Backwards-compatibility alias
OptimizationParameters = InventoryOptimizationInput


# ---------------------------------------------------------------------------
# Output Data Contract: ReplenishmentRecommendation (alias: InventoryRecommendation)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ReplenishmentRecommendation:
    """Structured, explainable replenishment recommendation output.

    Contains all calculated quantities, sub-component results, alerts,
    recommendation priority, and natural-language audit trail.
    """

    # Identification
    sku_id: str
    calculation_date: date
    policy_name: str

    # Lead-time summary
    base_lead_time_days: int
    confirmed_delay_days: int
    effective_lead_time_days: int

    # Demand summary
    hist_daily_mean_demand: float
    forecast_daily_mean: float
    lead_time_demand: float

    # Uncertainty
    forecast_std_error: float
    lead_time_variance: float
    variance_source: str

    # Core optimization outputs
    safety_stock: float
    reorder_point: float
    eoq: float
    holding_cost_annual_per_unit: float

    # Inventory position
    on_hand_inventory: float
    pipeline_inventory: float
    inventory_position: float

    # Decision
    should_reorder: bool
    recommended_order_quantity: int

    # Supplier risk context
    supplier_risk_status: str
    supplier_risk_evidence: str

    # Audit trail & Warnings
    explanation: str
    warnings: List[str]

    # Enhanced Decision Support & Alerting fields
    product_name: Optional[str] = None
    supplier_id: Optional[str] = None
    recommendation_priority: str = "NONE"  # "CRITICAL", "HIGH", "MEDIUM", "LOW", "NONE"
    alerts: List[InventoryAlert] = field(default_factory=list)
    safety_stock_result: Optional[SafetyStockResult] = None
    reorder_point_result: Optional[ReorderPointResult] = None
    eoq_result: Optional[EOQResult] = None
    inputs: Optional[InventoryOptimizationInput] = None


# Backwards-compatibility alias
InventoryRecommendation = ReplenishmentRecommendation
