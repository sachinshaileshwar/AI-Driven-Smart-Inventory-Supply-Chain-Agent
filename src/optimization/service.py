"""Inventory optimization decision support service.

Bridges demand forecasting, supplier delivery risk signals, inventory snapshots,
and classical inventory optimization formulas to generate auditable replenishment
recommendations and operational alerts.

Guarantees & Constraints
------------------------
- Only uses visible parsed supplier risk signals; never touches latent simulation ground truth.
- Supplier signals must be verified to belong to the correct supplier and relevant SKU.
- Forecast demand and residual uncertainty are preserved without lookahead leakage.
- Handles missing forecasts gracefully when configured or under Policy A.
- Recommends procurement order quantities without falsely claiming an order was executed.
"""

from __future__ import annotations

import dataclasses
from datetime import date
import math
from typing import Optional

from src.config import (
    DEFAULT_ANNUAL_HOLDING_RATE,
    DEFAULT_ORDER_FIXED_COST,
    DEFAULT_SERVICE_LEVEL_Z,
)
from src.forecasting.base import ForecastResult
from src.optimization.calculator import _compute_hist_daily_mean, _compute_historical_demand_std, calculate
from src.optimization.models import (
    InventoryAlert,
    InventoryOptimizationInput,
    OptimizationParameters,
    ReplenishmentRecommendation,
    service_level_to_z,
)
from src.supplier_risk.models import RiskStatus, SupplierRiskSignal


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def build_recommendation(
    sku_id: str,
    forecast_result: Optional[ForecastResult],
    supplier_risk_signal: SupplierRiskSignal,
    historical_daily_demands: list[float],
    on_hand_inventory: float,
    pipeline_inventory: float,
    unit_cost: float,
    base_lead_time_days: int,
    *,
    policy_name: str = "Policy C",
    annual_holding_rate: float = DEFAULT_ANNUAL_HOLDING_RATE,
    order_fixed_cost: float = DEFAULT_ORDER_FIXED_COST,
    service_level_target: float = 0.95,
    min_order_qty: int = 0,
    calculation_date: Optional[date] = None,
    product_name: Optional[str] = None,
    expected_supplier_id: Optional[str] = None,
    allow_missing_forecast: bool = False,
) -> ReplenishmentRecommendation:
    """Generate an inventory replenishment recommendation and decision support analysis.

    Parameters
    ----------
    sku_id:
        SKU identifier.
    forecast_result:
        ForecastResult from demand forecasting engine. If None, requires
        allow_missing_forecast=True or policy_name='Policy A'.
    supplier_risk_signal:
        Parsed SupplierRiskSignal for the SKU's supplier.
    historical_daily_demands:
        Chronological list of non-negative daily sales values covering the
        SKU's active trading period.
    on_hand_inventory:
        Current physical stock on hand (units, >= 0).
    pipeline_inventory:
        Outstanding purchase orders already placed and in transit (units, >= 0).
    unit_cost:
        Unit purchase cost c ($/unit, > 0).
    base_lead_time_days:
        Nominal supplier lead time L₀ (days, > 0).
    policy_name:
        Replenishment policy ('Policy A', 'Policy B', or 'Policy C').
    annual_holding_rate:
        Annual holding cost fraction i (e.g. 0.20 for 20%).
    order_fixed_cost:
        Fixed administrative setup cost per replenishment order K.
    service_level_target:
        Target cycle service level (e.g. 0.95 for 95% service level).
    min_order_qty:
        Minimum order quantity in units (0 = no minimum).
    calculation_date:
        Date label for the recommendation.
    product_name:
        Optional human-readable description for reporting.
    expected_supplier_id:
        Optional supplier identifier to assert supplier association integrity.
    allow_missing_forecast:
        If True, falls back to historical demand average when forecast is missing.

    Returns
    -------
    ReplenishmentRecommendation
        Fully structured, explainable recommendation with alerts and audit trail.
    """
    # ------------------------------------------------------------------
    # 1. Product & Supplier Association Verification
    # ------------------------------------------------------------------
    if expected_supplier_id is not None:
        if supplier_risk_signal.supplier_id != expected_supplier_id:
            raise ValueError(
                f"Supplier association mismatch: signal belongs to '{supplier_risk_signal.supplier_id}', "
                f"expected '{expected_supplier_id}' for SKU '{sku_id}'."
            )

    signal_sku = getattr(supplier_risk_signal, "sku_id", None)
    if signal_sku is not None and signal_sku != sku_id:
        raise ValueError(
            f"Supplier risk signal SKU mismatch: signal references SKU '{signal_sku}', "
            f"but recommendation requested for SKU '{sku_id}'."
        )

    # ------------------------------------------------------------------
    # 2. Demand Forecast Ingestion & Provenance Handling
    # ------------------------------------------------------------------
    if forecast_result is not None:
        if forecast_result.sku_id != sku_id:
            raise ValueError(
                f"sku_id mismatch: requested '{sku_id}' but forecast_result.sku_id is '{forecast_result.sku_id}'."
            )
        forecast_points = list(forecast_result.point_forecasts)
        forecast_std_error = forecast_result.forecast_std_error
    else:
        # Handle missing forecast
        if not allow_missing_forecast and policy_name != "Policy A":
            raise ValueError(
                f"forecast_result is missing for SKU '{sku_id}' under {policy_name}. "
                "Provide a valid ForecastResult or set allow_missing_forecast=True."
            )
        # Fallback to historical demand average
        hist_mean = _compute_hist_daily_mean(historical_daily_demands)
        hist_std = _compute_historical_demand_std(historical_daily_demands, hist_mean)
        forecast_points = [max(0.0, hist_mean)] * 7
        forecast_std_error = hist_std

    # ------------------------------------------------------------------
    # 3. Guard against synthetic ground-truth leakage
    # ------------------------------------------------------------------
    for attr in ("ground_truth_delay_days", "ground_truth_status"):
        if hasattr(supplier_risk_signal, attr):
            raise ValueError(
                f"supplier_risk_signal contains latent ground-truth field '{attr}' "
                "which must never be accessed by optimization."
            )

    # ------------------------------------------------------------------
    # 4. Extract supplier delivery risk parameters
    # ------------------------------------------------------------------
    status: RiskStatus = supplier_risk_signal.status

    if status == RiskStatus.CONFIRMED_DELAY:
        confirmed_delay_days = int(supplier_risk_signal.reported_delay_days or 0)
        lead_time_variance = 0.0
        variance_source = "NONE"
    elif status in (RiskStatus.POTENTIAL_DISRUPTION, RiskStatus.UNCLASSIFIED):
        confirmed_delay_days = 0
        lead_time_variance = supplier_risk_signal.lead_time_variance
        variance_source = supplier_risk_signal.variance_source
    elif status == RiskStatus.NORMAL_STATUS:
        confirmed_delay_days = 0
        lead_time_variance = 0.0
        variance_source = "NONE"
    else:
        raise ValueError(f"Unrecognised RiskStatus value: '{status}'.")

    # ------------------------------------------------------------------
    # 5. Service-level Z-score resolution
    # ------------------------------------------------------------------
    try:
        z_score = service_level_to_z(service_level_target)
    except ValueError:
        z_score = DEFAULT_SERVICE_LEVEL_Z

    # ------------------------------------------------------------------
    # 6. Basic input validation
    # ------------------------------------------------------------------
    if not math.isfinite(on_hand_inventory) or on_hand_inventory < 0.0:
        raise ValueError(f"on_hand_inventory must be finite and >= 0, got {on_hand_inventory}")
    if not math.isfinite(pipeline_inventory) or pipeline_inventory < 0.0:
        raise ValueError(f"pipeline_inventory must be finite and >= 0, got {pipeline_inventory}")
    if not math.isfinite(unit_cost) or unit_cost <= 0.0:
        raise ValueError(f"unit_cost must be finite and > 0, got {unit_cost}")
    if base_lead_time_days <= 0:
        raise ValueError(f"base_lead_time_days must be positive, got {base_lead_time_days}")

    # ------------------------------------------------------------------
    # 7. Construct Optimization Input & Execute Calculation
    # ------------------------------------------------------------------
    params = InventoryOptimizationInput(
        sku_id=sku_id,
        historical_daily_demands=list(historical_daily_demands),
        forecast_point_forecasts=forecast_points,
        forecast_std_error=forecast_std_error,
        base_lead_time_days=base_lead_time_days,
        confirmed_delay_days=confirmed_delay_days,
        lead_time_variance=lead_time_variance,
        variance_source=variance_source,
        on_hand_inventory=float(on_hand_inventory),
        pipeline_inventory=float(pipeline_inventory),
        service_level_target=service_level_target,
        z_score=z_score,
        unit_cost=float(unit_cost),
        annual_holding_rate=annual_holding_rate,
        order_fixed_cost=order_fixed_cost,
        min_order_qty=min_order_qty,
        supplier_risk_status=status.value,
        supplier_risk_evidence=supplier_risk_signal.evidence_text,
        policy_name=policy_name,
        product_name=product_name,
        supplier_id=supplier_risk_signal.supplier_id,
    )

    rec = calculate(params, calculation_date=calculation_date)
    if forecast_result is None:
        missing_alert = InventoryAlert(
            alert_type="INSUFFICIENT_DATA",
            severity="MEDIUM",
            message=f"Missing demand forecast for SKU '{sku_id}'; fallback to historical demand average applied.",
            sku_id=sku_id,
            supplier_id=supplier_risk_signal.supplier_id,
        )
        alerts_list = list(rec.alerts) + [missing_alert]
        rec = dataclasses.replace(rec, alerts=alerts_list)

    return rec
