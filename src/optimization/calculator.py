"""Inventory optimization formula implementations.

Implements all mathematical formulas from ARCHITECTURE.md §14 for the three
benchmark policies (A, B, C) in a deterministic, side-effect-free style.

Units
-----
- Demand:          units / day.
- Lead time:       days (integer inputs, float intermediates).
- Variance:        days² (for σ_L²).
- Standard devs:   units/day (for σ_D, σ_e); days (for σ_L).
- Costs:           $ per unit / $ per order / fraction per year (holding rate).
- Safety stock:    units (non-negative float).
- EOQ:             units (non-negative float).
"""

from __future__ import annotations

from datetime import date
import math
from typing import List, Optional

from src.optimization.models import (
    EOQResult,
    InventoryAlert,
    InventoryOptimizationInput,
    OptimizationParameters,
    ReorderPointResult,
    ReplenishmentRecommendation,
    SafetyStockResult,
)


# ---------------------------------------------------------------------------
# Internal helpers & individual formula implementations
# ---------------------------------------------------------------------------

def _compute_hist_daily_mean(daily_demands: List[float]) -> float:
    """Average daily demand over the active historical period.

    Formula: d̄_hist = (Σ D_t) / T   where T = len(daily_demands).
    """
    if not daily_demands:
        raise ValueError("daily_demands must not be empty.")
    return sum(daily_demands) / len(daily_demands)


def _compute_historical_demand_std(daily_demands: List[float], mean: float) -> float:
    """Historical daily demand standard deviation σ_D (units/day).

    Uses Bessel-corrected sample variance (N-1 denominator) when N > 1;
    returns 0.0 for a single observation. Policy A uses this value.
    """
    n = len(daily_demands)
    if n <= 1:
        return 0.0
    variance = sum((d - mean) ** 2 for d in daily_demands) / (n - 1)
    return math.sqrt(variance)


def _compute_ltd_from_forecasts(
    point_forecasts: List[float],
    effective_lead_time: int,
) -> float:
    """Compute Lead-Time Demand (LTD) using the hybrid horizon method.

    ARCHITECTURE.md §12.5:
    - Case 1: L_eff ≤ 7 →  LTD = Σ ŷ_{t+k}  for k in 1..L_eff.
    - Case 2: L_eff > 7 →  LTD = Σ ŷ_{t+1..7}  +  (L_eff - 7) × d̄_7.
    """
    if effective_lead_time <= 0:
        raise ValueError(
            f"effective_lead_time must be positive, got {effective_lead_time}"
        )
    horizon = len(point_forecasts)
    if effective_lead_time <= horizon:
        return sum(point_forecasts[:effective_lead_time])
    else:
        full_horizon_sum = sum(point_forecasts)
        d_bar_7 = full_horizon_sum / horizon
        extra_days = effective_lead_time - horizon
        return full_horizon_sum + extra_days * d_bar_7


def _compute_safety_stock_policy_a(
    z: float,
    l0: int,
    sigma_d: float,
) -> float:
    """Policy A safety stock: SS_A = Z × √(L₀) × σ_D."""
    return z * math.sqrt(float(l0)) * sigma_d


def _compute_safety_stock_policy_b(
    z: float,
    l0: int,
    sigma_e: float,
) -> float:
    """Policy B safety stock: SS_B = Z × √(L₀) × σ_e."""
    return z * math.sqrt(float(l0)) * sigma_e


def _compute_safety_stock_policy_c(
    z: float,
    l0: int,
    l_eff: int,
    sigma_e: float,
    d_bar_forecast: float,
    sigma_l_squared: float,
    is_delay_confirmed: bool,
) -> float:
    """Policy C safety stock.

    Case C.1 (Confirmed delay): SS = Z × √(L_eff) × σ_e
    Case C.2 (Potential disruption / unclassified): SS = Z × √(L₀ × σ_e² + d̄² × σ_L²)
    """
    if is_delay_confirmed:
        return z * math.sqrt(float(l_eff)) * sigma_e
    else:
        under_sqrt = float(l0) * (sigma_e ** 2) + (d_bar_forecast ** 2) * sigma_l_squared
        return z * math.sqrt(max(under_sqrt, 0.0))


def _compute_eoq(
    order_fixed_cost: float,
    annual_demand: float,
    annual_holding_cost_per_unit: float,
) -> float:
    """Economic Order Quantity: EOQ = √(2 K D_annual / h)."""
    if annual_demand <= 0.0:
        return 0.0
    if annual_holding_cost_per_unit <= 0.0:
        raise ValueError(
            f"annual_holding_cost_per_unit must be > 0, got {annual_holding_cost_per_unit}"
        )
    return math.sqrt(2.0 * order_fixed_cost * annual_demand / annual_holding_cost_per_unit)


def compute_order_quantity(
    rop: float,
    eoq: float,
    inventory_position: float,
    min_order_qty: int = 0,
) -> int:
    """Recommended order quantity: Q_order = max(0, ceil(ROP + EOQ - IP))."""
    raw = rop + eoq - inventory_position
    if raw <= 0.0:
        return 0
    q = math.ceil(raw)
    if min_order_qty > 0:
        q = max(q, min_order_qty)
    return q


_compute_order_quantity = compute_order_quantity


# ---------------------------------------------------------------------------
# Structured component calculators (Phase 2 & Phase 4)
# ---------------------------------------------------------------------------

def compute_effective_lead_time(
    base_lead_time_days: int,
    confirmed_delay_days: int,
    is_delay_confirmed: bool,
) -> int:
    """Compute effective lead time L_eff = L₀ + ΔL (only when confirmed)."""
    if base_lead_time_days <= 0:
        raise ValueError(f"base_lead_time_days must be > 0, got {base_lead_time_days}")
    if confirmed_delay_days < 0:
        raise ValueError(f"confirmed_delay_days must be >= 0, got {confirmed_delay_days}")
    if is_delay_confirmed:
        return base_lead_time_days + confirmed_delay_days
    return base_lead_time_days


def compute_safety_stock(
    z_score: float,
    base_lead_time_days: int,
    effective_lead_time_days: int,
    sigma_demand: float,
    forecast_daily_mean: float,
    lead_time_variance: float,
    is_delay_confirmed: bool,
    policy_name: str,
) -> SafetyStockResult:
    """Compute structured safety stock result matching policy specifications."""
    if policy_name == "Policy A":
        ss = _compute_safety_stock_policy_a(z_score, base_lead_time_days, sigma_demand)
        return SafetyStockResult(
            safety_stock=max(ss, 0.0),
            policy_name="Policy A",
            z_score=z_score,
            demand_uncertainty=sigma_demand,
            uncertainty_type="HISTORICAL_DEMAND_STD",
            lead_time_days=float(base_lead_time_days),
            lead_time_variance=0.0,
            is_bivariate=False,
            formula_str="SS_A = Z * sqrt(L_0) * sigma_D",
        )
    elif policy_name == "Policy B":
        ss = _compute_safety_stock_policy_b(z_score, base_lead_time_days, sigma_demand)
        return SafetyStockResult(
            safety_stock=max(ss, 0.0),
            policy_name="Policy B",
            z_score=z_score,
            demand_uncertainty=sigma_demand,
            uncertainty_type="FORECAST_RESIDUAL_STD",
            lead_time_days=float(base_lead_time_days),
            lead_time_variance=0.0,
            is_bivariate=False,
            formula_str="SS_B = Z * sqrt(L_0) * sigma_e",
        )
    elif policy_name == "Policy C":
        ss = _compute_safety_stock_policy_c(
            z=z_score,
            l0=base_lead_time_days,
            l_eff=effective_lead_time_days,
            sigma_e=sigma_demand,
            d_bar_forecast=forecast_daily_mean,
            sigma_l_squared=lead_time_variance,
            is_delay_confirmed=is_delay_confirmed,
        )
        if is_delay_confirmed:
            formula = "SS_C_confirmed = Z * sqrt(L_eff) * sigma_e"
            is_biv = False
            lt_used = float(effective_lead_time_days)
        else:
            formula = "SS_C_disruption = Z * sqrt(L_0 * sigma_e^2 + d_bar^2 * sigma_L^2)"
            is_biv = True
            lt_used = float(base_lead_time_days)

        return SafetyStockResult(
            safety_stock=max(ss, 0.0),
            policy_name="Policy C",
            z_score=z_score,
            demand_uncertainty=sigma_demand,
            uncertainty_type="FORECAST_RESIDUAL_STD",
            lead_time_days=lt_used,
            lead_time_variance=lead_time_variance if not is_delay_confirmed else 0.0,
            is_bivariate=is_biv,
            formula_str=formula,
        )
    else:
        raise ValueError(f"Unknown policy_name: '{policy_name}'")


def compute_reorder_point(
    lead_time_demand: float,
    safety_stock: float,
    effective_lead_time_days: int,
) -> ReorderPointResult:
    """Compute structured reorder point result: ROP = LTD + SS."""
    rop = max(lead_time_demand + safety_stock, 0.0)
    return ReorderPointResult(
        reorder_point=rop,
        lead_time_demand=lead_time_demand,
        safety_stock=safety_stock,
        effective_lead_time_days=effective_lead_time_days,
        formula_str="ROP = LTD + SS",
    )


def compute_eoq(
    order_fixed_cost: float,
    annual_demand: float,
    unit_cost: float,
    annual_holding_rate: float,
) -> EOQResult:
    """Compute structured Economic Order Quantity: EOQ = √(2 K D_annual / h)."""
    h = unit_cost * annual_holding_rate
    eoq_val = _compute_eoq(order_fixed_cost, annual_demand, h)
    return EOQResult(
        eoq=eoq_val,
        annual_demand=annual_demand,
        order_fixed_cost=order_fixed_cost,
        annual_holding_cost_per_unit=h,
        unit_cost=unit_cost,
        annual_holding_rate=annual_holding_rate,
        formula_str="EOQ = sqrt(2 * K * D_annual / (c * i))",
    )


def generate_inventory_alerts(
    sku_id: str,
    supplier_id: Optional[str],
    on_hand: float,
    safety_stock: float,
    should_reorder: bool,
    supplier_risk_status: str,
    confirmed_delay_days: int,
    lead_time_variance: float,
    history_len: int,
    forecast_std_error: float,
) -> List[InventoryAlert]:
    """Generate rule-based alerts for supply chain and inventory events."""
    alerts: List[InventoryAlert] = []

    # 1. Critical out of stock or low inventory
    if on_hand <= 0.0:
        alerts.append(
            InventoryAlert(
                alert_type="LOW_INVENTORY",
                severity="CRITICAL",
                message=f"Stockout detected: SKU '{sku_id}' has 0 on-hand units available.",
                sku_id=sku_id,
                supplier_id=supplier_id,
            )
        )
    elif on_hand <= safety_stock:
        alerts.append(
            InventoryAlert(
                alert_type="LOW_INVENTORY",
                severity="HIGH",
                message=f"Low buffer: On-hand inventory ({on_hand:.1f}) is at or below safety stock ({safety_stock:.1f}).",
                sku_id=sku_id,
                supplier_id=supplier_id,
            )
        )

    # 2. Reorder required
    if should_reorder:
        alerts.append(
            InventoryAlert(
                alert_type="REORDER_REQUIRED",
                severity="HIGH",
                message=f"Replenishment trigger: Inventory position is below reorder point threshold.",
                sku_id=sku_id,
                supplier_id=supplier_id,
            )
        )

    # 3. Confirmed supplier delay
    if supplier_risk_status == "CONFIRMED_DELAY" and confirmed_delay_days > 0:
        alerts.append(
            InventoryAlert(
                alert_type="CONFIRMED_SUPPLIER_DELAY",
                severity="HIGH",
                message=f"Confirmed logistics delay: Supplier confirmed delivery delayed by {confirmed_delay_days} days.",
                sku_id=sku_id,
                supplier_id=supplier_id,
            )
        )

    # 4. Potential supplier disruption
    if supplier_risk_status == "POTENTIAL_DISRUPTION":
        alerts.append(
            InventoryAlert(
                alert_type="POTENTIAL_SUPPLIER_DISRUPTION",
                severity="MEDIUM",
                message=f"Potential disruption warning: Lead-time uncertainty applied (sigma_L^2 = {lead_time_variance:.2f} days^2).",
                sku_id=sku_id,
                supplier_id=supplier_id,
            )
        )

    # 5. Data confidence / insufficiency
    if history_len < 7:
        alerts.append(
            InventoryAlert(
                alert_type="INSUFFICIENT_DATA",
                severity="MEDIUM",
                message=f"Limited history: Only {history_len} historical sales observations available.",
                sku_id=sku_id,
                supplier_id=supplier_id,
            )
        )
    elif forecast_std_error == 0.0:
        alerts.append(
            InventoryAlert(
                alert_type="INSUFFICIENT_DATA",
                severity="INFO",
                message="Zero residual error reported for forecast model; safety buffer uses deterministic terms only.",
                sku_id=sku_id,
                supplier_id=supplier_id,
            )
        )

    return alerts


def determine_recommendation_priority(
    should_reorder: bool,
    on_hand: float,
    safety_stock: float,
    inventory_position: float,
    confirmed_delay_days: int,
) -> str:
    """Determine priority tier for procurement recommendation."""
    if on_hand <= 0.0 or inventory_position <= 0.0:
        return "CRITICAL"
    if should_reorder:
        if on_hand <= safety_stock or confirmed_delay_days > 0:
            return "HIGH"
        return "MEDIUM"
    if on_hand <= safety_stock:
        return "LOW"
    return "NONE"


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------

def calculate(
    params: InventoryOptimizationInput,
    calculation_date: Optional[date] = None,
) -> ReplenishmentRecommendation:
    """Run full deterministic inventory optimization for one SKU under the chosen policy.

    Parameters
    ----------
    params:
        Validated InventoryOptimizationInput (or OptimizationParameters) instance.
    calculation_date:
        Date label for the recommendation (defaults to date.today()).

    Returns
    -------
    ReplenishmentRecommendation
        Immutable structured recommendation containing all quantities, results,
        alerts, priority, and formatted mathematical audit trail.
    """
    if calculation_date is None:
        calculation_date = date.today()

    warnings: List[str] = []

    # 1. Historical demand metrics
    hist_daily_mean = _compute_hist_daily_mean(params.historical_daily_demands)
    sigma_d = _compute_historical_demand_std(params.historical_daily_demands, hist_daily_mean)

    if hist_daily_mean == 0.0:
        warnings.append(
            "Average historical daily demand is zero. Safety stock and EOQ will be 0."
        )
    if len(params.historical_daily_demands) < 7:
        warnings.append(
            f"Only {len(params.historical_daily_demands)} historical observations "
            "available; safety stock estimate may be unreliable."
        )
    if params.forecast_std_error == 0.0:
        warnings.append(
            "forecast_std_error is 0.0. Safety stock for Policy B/C will be "
            "computed with zero forecast uncertainty."
        )

    # 2. Effective lead time
    is_delay_confirmed = (
        params.supplier_risk_status == "CONFIRMED_DELAY"
        and params.confirmed_delay_days > 0
    )
    l_eff = compute_effective_lead_time(
        base_lead_time_days=params.base_lead_time_days,
        confirmed_delay_days=params.confirmed_delay_days,
        is_delay_confirmed=is_delay_confirmed,
    )

    # 3. Lead-time demand (LTD)
    ltd = _compute_ltd_from_forecasts(params.forecast_point_forecasts, l_eff)
    forecast_daily_mean = ltd / l_eff if l_eff > 0 else 0.0

    # 4. Safety stock calculation
    sigma_demand = sigma_d if params.policy_name == "Policy A" else params.forecast_std_error
    ss_result = compute_safety_stock(
        z_score=params.z_score,
        base_lead_time_days=params.base_lead_time_days,
        effective_lead_time_days=l_eff,
        sigma_demand=sigma_demand,
        forecast_daily_mean=forecast_daily_mean,
        lead_time_variance=params.lead_time_variance,
        is_delay_confirmed=is_delay_confirmed,
        policy_name=params.policy_name,
    )
    ss = ss_result.safety_stock

    # 5. Reorder point calculation
    ltd_for_rop = (hist_daily_mean * float(params.base_lead_time_days)) if params.policy_name == "Policy A" else ltd
    rop_result = compute_reorder_point(
        lead_time_demand=ltd_for_rop,
        safety_stock=ss,
        effective_lead_time_days=l_eff,
    )
    rop = rop_result.reorder_point

    # 6. EOQ calculation
    d_for_eoq = hist_daily_mean if params.policy_name == "Policy A" else (
        sum(params.forecast_point_forecasts) / len(params.forecast_point_forecasts)
    )
    annual_demand = d_for_eoq * 365.0
    eoq_result = compute_eoq(
        order_fixed_cost=params.order_fixed_cost,
        annual_demand=annual_demand,
        unit_cost=params.unit_cost,
        annual_holding_rate=params.annual_holding_rate,
    )
    eoq = eoq_result.eoq
    h = eoq_result.annual_holding_cost_per_unit

    # 7. Inventory position and replenishment decision
    ip = params.on_hand_inventory + params.pipeline_inventory
    should_reorder = ip <= rop
    if should_reorder:
        q_recommended = _compute_order_quantity(rop, eoq, ip, params.min_order_qty)
    else:
        q_recommended = 0

    # 8. Recommendation priority & alerts
    priority = determine_recommendation_priority(
        should_reorder=should_reorder,
        on_hand=params.on_hand_inventory,
        safety_stock=ss,
        inventory_position=ip,
        confirmed_delay_days=params.confirmed_delay_days,
    )

    alerts = generate_inventory_alerts(
        sku_id=params.sku_id,
        supplier_id=params.supplier_id,
        on_hand=params.on_hand_inventory,
        safety_stock=ss,
        should_reorder=should_reorder,
        supplier_risk_status=params.supplier_risk_status,
        confirmed_delay_days=params.confirmed_delay_days,
        lead_time_variance=params.lead_time_variance,
        history_len=len(params.historical_daily_demands),
        forecast_std_error=params.forecast_std_error,
    )

    # 9. Natural-language explanation
    uncertainty_str = (
        f"historical demand std sigma_D = {sigma_d:.4f}"
        if params.policy_name == "Policy A"
        else f"{ss_result.formula_str} (sigma_e = {params.forecast_std_error:.4f})"
    )

    explanation = _build_explanation(
        params=params,
        hist_daily_mean=hist_daily_mean,
        sigma_d=sigma_d,
        l_eff=l_eff,
        ltd=ltd_for_rop,
        ss=ss,
        rop=rop,
        eoq=eoq,
        h=h,
        annual_demand=annual_demand,
        ip=ip,
        should_reorder=should_reorder,
        q_recommended=q_recommended,
        uncertainty_source=uncertainty_str,
        forecast_daily_mean=forecast_daily_mean,
    )

    # Sanity checks
    for label, val in [("safety_stock", ss), ("reorder_point", rop), ("eoq", eoq)]:
        if not math.isfinite(val):
            raise ValueError(f"Non-finite value computed for {label}: {val}")

    return ReplenishmentRecommendation(
        sku_id=params.sku_id,
        calculation_date=calculation_date,
        policy_name=params.policy_name,
        base_lead_time_days=params.base_lead_time_days,
        confirmed_delay_days=params.confirmed_delay_days,
        effective_lead_time_days=l_eff,
        hist_daily_mean_demand=hist_daily_mean,
        forecast_daily_mean=forecast_daily_mean,
        lead_time_demand=ltd_for_rop,
        forecast_std_error=params.forecast_std_error,
        lead_time_variance=params.lead_time_variance,
        variance_source=params.variance_source,
        safety_stock=ss,
        reorder_point=rop,
        eoq=eoq,
        holding_cost_annual_per_unit=h,
        on_hand_inventory=params.on_hand_inventory,
        pipeline_inventory=params.pipeline_inventory,
        inventory_position=ip,
        should_reorder=should_reorder,
        recommended_order_quantity=q_recommended,
        supplier_risk_status=params.supplier_risk_status,
        supplier_risk_evidence=params.supplier_risk_evidence,
        explanation=explanation,
        warnings=warnings,
        product_name=params.product_name,
        supplier_id=params.supplier_id,
        recommendation_priority=priority,
        alerts=alerts,
        safety_stock_result=ss_result,
        reorder_point_result=rop_result,
        eoq_result=eoq_result,
        inputs=params,
    )


def _build_explanation(
    params: InventoryOptimizationInput,
    hist_daily_mean: float,
    sigma_d: float,
    l_eff: int,
    ltd: float,
    ss: float,
    rop: float,
    eoq: float,
    h: float,
    annual_demand: float,
    ip: float,
    should_reorder: bool,
    q_recommended: int,
    uncertainty_source: str,
    forecast_daily_mean: float,
) -> str:
    lines = [
        f"=== Inventory Optimization: {params.sku_id} | {params.policy_name} ===",
        "",
        "— Demand —",
        f"  Historical mean daily demand  d̄_hist = {hist_daily_mean:.4f} units/day",
        f"  Historical demand std (σ_D)         = {sigma_d:.4f} units/day",
        f"  Forecast mean daily demand    d̄_fc   = {forecast_daily_mean:.4f} units/day",
        f"  Forecast residual std (σ_e)          = {params.forecast_std_error:.4f} units/day",
        "",
        "— Lead Time —",
        f"  Base lead time L₀                    = {params.base_lead_time_days} days",
        f"  Confirmed delay ΔL                   = {params.confirmed_delay_days} days",
        f"  Effective lead time L_eff            = {l_eff} days",
        f"  Lead-time variance σ_L²              = {params.lead_time_variance:.4f} days²"
        f"  ({params.variance_source})",
        "",
        "— Supplier Risk —",
        f"  Status: {params.supplier_risk_status}",
        f"  Evidence: \"{params.supplier_risk_evidence}\"",
        "",
        "— Lead-Time Demand (LTD) —",
        f"  LTD = {ltd:.4f} units",
        "",
        "— Safety Stock —",
        f"  Z (service level {params.service_level_target:.0%}) = {params.z_score:.4f}",
        f"  Uncertainty: {uncertainty_source}",
        f"  SS = {ss:.4f} units",
        "",
        "— Reorder Point —",
        f"  ROP = LTD + SS = {ltd:.4f} + {ss:.4f} = {rop:.4f} units",
        "",
        "— EOQ —",
        f"  Unit cost c                           = ${params.unit_cost:.4f}",
        f"  Annual holding rate i                 = {params.annual_holding_rate:.2%}",
        f"  Holding cost per unit h = c×i         = ${h:.6f}/unit/year",
        f"  Annual demand D_annual                = {annual_demand:.2f} units/year",
        f"  Ordering cost K                       = ${params.order_fixed_cost:.2f}",
        f"  EOQ = √(2KD/h) = {eoq:.4f} units",
        "",
        "— Inventory Position & Decision —",
        f"  On-hand OH                            = {params.on_hand_inventory:.2f} units",
        f"  Pipeline PO                           = {params.pipeline_inventory:.2f} units",
        f"  Inventory Position IP = OH + PO       = {ip:.2f} units",
        f"  ROP                                   = {rop:.4f} units",
        f"  IP {'≤' if should_reorder else '>'} ROP → {'REORDER' if should_reorder else 'NO ORDER'}",
    ]

    if should_reorder:
        lines += [
            f"  Q_order = max(0, ceil(ROP + EOQ - IP))",
            f"          = max(0, ceil({rop:.4f} + {eoq:.4f} - {ip:.2f}))",
            f"          = {q_recommended} units",
        ]
        if params.min_order_qty > 0:
            lines.append(
                f"  (minimum order quantity of {params.min_order_qty} units applied)"
            )
    else:
        lines.append(
            "  Inventory position covers the reorder target; no order placed."
        )

    return "\n".join(lines)
