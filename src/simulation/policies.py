"""Replenishment policy adapters for Policy A, Policy B, and Policy C.

Bridges the chronological simulation engine with the existing optimization
module (`src.optimization.service.build_recommendation`) without duplicating
mathematical formulas.
"""

from __future__ import annotations

from datetime import date
from typing import List, Optional

from src.forecasting.base import ForecastResult
from src.optimization.models import ReplenishmentRecommendation
from src.optimization.service import build_recommendation
from src.simulation.models import SimulationConfig
from src.supplier_risk.models import RiskStatus, SupplierRiskSignal

VALID_POLICIES = ("Policy A", "Policy B", "Policy C")


def _neutral_supplier_signal(
    sku_id: str,
    supplier_id: str,
    decision_date: date,
) -> SupplierRiskSignal:
    """Return a neutral normal-status signal for policies that ignore supplier risk."""
    return SupplierRiskSignal(
        supplier_id=supplier_id,
        message_id=f"NEUTRAL_{sku_id}_{decision_date.isoformat()}",
        message_date=decision_date,
        status=RiskStatus.NORMAL_STATUS,
        reported_delay_days=0,
        is_delay_confirmed=False,
        lead_time_variance=0.0,
        variance_source="NONE",
        evidence_text="Nominal baseline supplier schedule assumed.",
        confidence_score=1.0,
        is_synthetic=False,
    )


def evaluate_policy_decision(
    *,
    policy_name: str,
    sku_id: str,
    supplier_id: str,
    decision_date: date,
    historical_demands: List[float],
    forecast_result: Optional[ForecastResult],
    supplier_signal: Optional[SupplierRiskSignal],
    on_hand_inventory: float,
    pipeline_inventory: float,
    unit_cost: float,
    config: SimulationConfig,
) -> ReplenishmentRecommendation:
    """Evaluate one daily replenishment decision under Policy A, B, or C.

    Parameters
    ----------
    policy_name:
        One of 'Policy A', 'Policy B', or 'Policy C'.
    historical_demands:
        Daily demand observations strictly up to ``decision_date``.
    forecast_result:
        7-day demand forecast generated strictly from data <= ``decision_date``.
        Ignored by Policy A.
    supplier_signal:
        Parsed supplier risk signal available on ``decision_date``.
        Ignored by Policy A and Policy B.
    """
    if policy_name not in VALID_POLICIES:
        raise ValueError(f"Unsupported policy_name '{policy_name}'. Expected one of {VALID_POLICIES}.")

    if policy_name == "Policy A":
        # Fixed-threshold baseline: no demand forecasting, no supplier-risk adaptation
        neutral_sig = _neutral_supplier_signal(sku_id, supplier_id, decision_date)
        rec = build_recommendation(
            sku_id=sku_id,
            forecast_result=None,
            supplier_risk_signal=neutral_sig,
            historical_daily_demands=historical_demands,
            on_hand_inventory=on_hand_inventory,
            pipeline_inventory=pipeline_inventory,
            unit_cost=unit_cost,
            base_lead_time_days=config.base_lead_time_days,
            policy_name="Policy A",
            annual_holding_rate=config.annual_holding_rate,
            order_fixed_cost=config.order_fixed_cost,
            service_level_target=config.service_level_target,
            min_order_qty=config.min_order_qty,
            calculation_date=decision_date,
        )
        if config.fixed_rop_override is not None:
            fixed_rop = max(float(config.fixed_rop_override), 0.0)
            ip = on_hand_inventory + pipeline_inventory
            should_reorder = ip <= fixed_rop
            if should_reorder:
                import math
                raw_q = fixed_rop + rec.eoq - ip
                q_order = max(0, math.ceil(raw_q)) if raw_q > 0 else 0
                if config.min_order_qty > 0 and q_order > 0:
                    q_order = max(q_order, config.min_order_qty)
            else:
                q_order = 0
            rec = ReplenishmentRecommendation(
                **{
                    **rec.__dict__,
                    "reorder_point": fixed_rop,
                    "should_reorder": should_reorder,
                    "recommended_order_quantity": q_order,
                }
            )
        return rec

    if policy_name == "Policy B":
        # Forecast-driven policy: uses ML forecast, ignores supplier delay/disruption
        neutral_sig = _neutral_supplier_signal(sku_id, supplier_id, decision_date)
        return build_recommendation(
            sku_id=sku_id,
            forecast_result=forecast_result,
            supplier_risk_signal=neutral_sig,
            historical_daily_demands=historical_demands,
            on_hand_inventory=on_hand_inventory,
            pipeline_inventory=pipeline_inventory,
            unit_cost=unit_cost,
            base_lead_time_days=config.base_lead_time_days,
            policy_name="Policy B",
            annual_holding_rate=config.annual_holding_rate,
            order_fixed_cost=config.order_fixed_cost,
            service_level_target=config.service_level_target,
            min_order_qty=config.min_order_qty,
            calculation_date=decision_date,
            allow_missing_forecast=True,
        )

    # Policy C: Forecast + Supplier-Risk-Adaptive
    active_signal = supplier_signal or _neutral_supplier_signal(sku_id, supplier_id, decision_date)
    return build_recommendation(
        sku_id=sku_id,
        forecast_result=forecast_result,
        supplier_risk_signal=active_signal,
        historical_daily_demands=historical_demands,
        on_hand_inventory=on_hand_inventory,
        pipeline_inventory=pipeline_inventory,
        unit_cost=unit_cost,
        base_lead_time_days=config.base_lead_time_days,
        policy_name="Policy C",
        annual_holding_rate=config.annual_holding_rate,
        order_fixed_cost=config.order_fixed_cost,
        service_level_target=config.service_level_target,
        min_order_qty=config.min_order_qty,
        calculation_date=decision_date,
        allow_missing_forecast=True,
    )
