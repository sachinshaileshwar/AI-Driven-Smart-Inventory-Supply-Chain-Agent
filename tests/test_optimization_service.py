"""Integration tests for src/optimization/service.py.

Tests verify that build_recommendation correctly:
- Bridges ForecastResult and SupplierRiskSignal into InventoryRecommendation.
- Routes each RiskStatus to the right lead-time / variance logic.
- Rejects mismatched SKU IDs and invalid scalar inputs.
- Never accesses synthetic ground-truth fields.
- Produces deterministic, finite results.
"""

from __future__ import annotations

import math
from datetime import date

import pytest

from src.forecasting.base import ForecastResult
from src.optimization.service import build_recommendation
from src.supplier_risk.models import RiskStatus, SupplierRiskSignal


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

CALC_DATE = date(2021, 12, 1)

FORECAST_NORMAL = ForecastResult(
    sku_id="SKU_001",
    forecast_date=CALC_DATE,
    horizon_days=7,
    point_forecasts=[10.0, 11.0, 9.0, 10.0, 10.0, 11.0, 10.0],
    total_forecast_demand=71.0,
    daily_mean_demand=71.0 / 7,
    forecast_std_error=2.0,
    model_name="Ridge",
)

HIST_DEMANDS = [20.0, 22.0, 18.0, 21.0, 19.0, 20.0, 20.0]

SIGNAL_NORMAL = SupplierRiskSignal(
    supplier_id="SUP_001",
    message_id="MSG_001",
    message_date=CALC_DATE,
    status=RiskStatus.NORMAL_STATUS,
    reported_delay_days=0,
    is_delay_confirmed=False,
    lead_time_variance=0.0,
    variance_source="NONE",
    evidence_text="Order dispatched on schedule.",
    confidence_score=1.0,
    is_synthetic=False,
)

SIGNAL_CONFIRMED_DELAY = SupplierRiskSignal(
    supplier_id="SUP_001",
    message_id="MSG_002",
    message_date=CALC_DATE,
    status=RiskStatus.CONFIRMED_DELAY,
    reported_delay_days=3,
    is_delay_confirmed=True,
    lead_time_variance=0.0,
    variance_source="NONE",
    evidence_text="Shipment delayed by 3 days.",
    confidence_score=1.0,
    is_synthetic=False,
)

SIGNAL_POTENTIAL = SupplierRiskSignal(
    supplier_id="SUP_001",
    message_id="MSG_003",
    message_date=CALC_DATE,
    status=RiskStatus.POTENTIAL_DISRUPTION,
    reported_delay_days=None,
    is_delay_confirmed=False,
    lead_time_variance=4.0,
    variance_source="CONFIGURED_EXPERIMENTAL_TIER",
    evidence_text="Port congestion may affect delivery.",
    confidence_score=0.95,
    is_synthetic=False,
)

SIGNAL_UNCLASSIFIED = SupplierRiskSignal(
    supplier_id="SUP_001",
    message_id="MSG_004",
    message_date=CALC_DATE,
    status=RiskStatus.UNCLASSIFIED,
    reported_delay_days=None,
    is_delay_confirmed=False,
    lead_time_variance=4.0,
    variance_source="CONFIGURED_EXPERIMENTAL_TIER",
    evidence_text="Thank you for your order.",
    confidence_score=0.0,
    is_synthetic=False,
)


def _rec(
    signal: SupplierRiskSignal = SIGNAL_NORMAL,
    forecast: ForecastResult = FORECAST_NORMAL,
    on_hand: float = 30.0,
    pipeline: float = 10.0,
    policy: str = "Policy C",
):
    return build_recommendation(
        sku_id="SKU_001",
        forecast_result=forecast,
        supplier_risk_signal=signal,
        historical_daily_demands=HIST_DEMANDS,
        on_hand_inventory=on_hand,
        pipeline_inventory=pipeline,
        unit_cost=10.0,
        base_lead_time_days=5,
        policy_name=policy,
        calculation_date=CALC_DATE,
    )


# ---------------------------------------------------------------------------
# 15. Correct use of ForecastResult and SupplierRiskSignal
# ---------------------------------------------------------------------------

class TestIntegrationForecastAndRisk:
    def test_sku_id_propagated(self):
        rec = _rec()
        assert rec.sku_id == "SKU_001"

    def test_forecast_std_error_propagated(self):
        rec = _rec()
        assert rec.forecast_std_error == pytest.approx(2.0)

    def test_evidence_text_propagated(self):
        rec = _rec(signal=SIGNAL_NORMAL)
        assert "schedule" in rec.supplier_risk_evidence.lower()

    def test_risk_status_propagated(self):
        rec = _rec(signal=SIGNAL_CONFIRMED_DELAY)
        assert rec.supplier_risk_status == "CONFIRMED_DELAY"


# ---------------------------------------------------------------------------
# Normal supplier status
# ---------------------------------------------------------------------------

class TestNormalStatus:
    def test_normal_l_eff_equals_l0(self):
        rec = _rec(signal=SIGNAL_NORMAL)
        assert rec.effective_lead_time_days == 5

    def test_normal_zero_variance(self):
        rec = _rec(signal=SIGNAL_NORMAL)
        assert rec.lead_time_variance == pytest.approx(0.0)

    def test_normal_zero_confirmed_delay(self):
        rec = _rec(signal=SIGNAL_NORMAL)
        assert rec.confirmed_delay_days == 0


# ---------------------------------------------------------------------------
# Confirmed delay
# ---------------------------------------------------------------------------

class TestConfirmedDelay:
    def test_confirmed_delay_l_eff(self):
        rec = _rec(signal=SIGNAL_CONFIRMED_DELAY)
        # L_eff = L₀ + ΔL = 5 + 3 = 8
        assert rec.effective_lead_time_days == 8

    def test_confirmed_delay_days_field(self):
        rec = _rec(signal=SIGNAL_CONFIRMED_DELAY)
        assert rec.confirmed_delay_days == 3

    def test_confirmed_delay_no_variance(self):
        rec = _rec(signal=SIGNAL_CONFIRMED_DELAY)
        assert rec.lead_time_variance == pytest.approx(0.0)

    def test_confirmed_delay_larger_ss_than_normal(self):
        rec_normal = _rec(signal=SIGNAL_NORMAL)
        rec_delay = _rec(signal=SIGNAL_CONFIRMED_DELAY)
        assert rec_delay.safety_stock > rec_normal.safety_stock


# ---------------------------------------------------------------------------
# Potential disruption (must use variance, not invented delay)
# ---------------------------------------------------------------------------

class TestPotentialDisruption:
    def test_potential_disruption_l_eff_equals_l0(self):
        rec = _rec(signal=SIGNAL_POTENTIAL)
        assert rec.effective_lead_time_days == 5  # No delay added

    def test_potential_disruption_has_variance(self):
        rec = _rec(signal=SIGNAL_POTENTIAL)
        assert rec.lead_time_variance == pytest.approx(4.0)

    def test_potential_disruption_larger_ss_than_normal(self):
        rec_normal = _rec(signal=SIGNAL_NORMAL)
        rec_pot = _rec(signal=SIGNAL_POTENTIAL)
        assert rec_pot.safety_stock > rec_normal.safety_stock

    def test_potential_disruption_variance_source(self):
        rec = _rec(signal=SIGNAL_POTENTIAL)
        assert rec.variance_source == "CONFIGURED_EXPERIMENTAL_TIER"


# ---------------------------------------------------------------------------
# UNCLASSIFIED supplier message
# ---------------------------------------------------------------------------

class TestUnclassifiedMessage:
    def test_unclassified_l_eff_equals_l0(self):
        rec = _rec(signal=SIGNAL_UNCLASSIFIED)
        assert rec.effective_lead_time_days == 5

    def test_unclassified_has_positive_variance(self):
        rec = _rec(signal=SIGNAL_UNCLASSIFIED)
        assert rec.lead_time_variance > 0.0

    def test_unclassified_safety_stock_greater_than_normal(self):
        rec_normal = _rec(signal=SIGNAL_NORMAL)
        rec_unc = _rec(signal=SIGNAL_UNCLASSIFIED)
        assert rec_unc.safety_stock > rec_normal.safety_stock

    def test_unclassified_risk_status_label(self):
        rec = _rec(signal=SIGNAL_UNCLASSIFIED)
        assert rec.supplier_risk_status == "UNCLASSIFIED"


# ---------------------------------------------------------------------------
# Existing purchase orders (pipeline)
# ---------------------------------------------------------------------------

class TestPipelineInventory:
    def test_pipeline_reduces_order_quantity(self):
        rec_no_pipeline = _rec(on_hand=30.0, pipeline=0.0)
        rec_with_pipeline = _rec(on_hand=30.0, pipeline=50.0)
        # Higher IP (more pipeline) → smaller or no order
        assert rec_with_pipeline.recommended_order_quantity <= rec_no_pipeline.recommended_order_quantity

    def test_large_pipeline_prevents_order(self):
        rec = _rec(on_hand=30.0, pipeline=500.0)
        assert rec.should_reorder is False
        assert rec.recommended_order_quantity == 0


# ---------------------------------------------------------------------------
# 16. No access to synthetic ground-truth fields
# ---------------------------------------------------------------------------

class TestNoGroundTruthAccess:
    def test_signal_has_no_ground_truth_attr(self):
        """SupplierRiskSignal must not expose ground_truth_delay_days."""
        assert not hasattr(SIGNAL_CONFIRMED_DELAY, "ground_truth_delay_days")
        assert not hasattr(SIGNAL_NORMAL, "ground_truth_status")

    def test_recommendation_does_not_expose_ground_truth(self):
        rec = _rec()
        assert not hasattr(rec, "ground_truth_delay_days")
        assert not hasattr(rec, "ground_truth_status")


# ---------------------------------------------------------------------------
# Invalid inputs
# ---------------------------------------------------------------------------

class TestInvalidInputsService:
    def test_sku_mismatch_raises(self):
        wrong_forecast = ForecastResult(
            sku_id="SKU_999",
            forecast_date=CALC_DATE,
            horizon_days=7,
            point_forecasts=[10.0] * 7,
            total_forecast_demand=70.0,
            daily_mean_demand=10.0,
            forecast_std_error=2.0,
            model_name="Naive",
        )
        with pytest.raises(ValueError, match="sku_id mismatch"):
            build_recommendation(
                sku_id="SKU_001",
                forecast_result=wrong_forecast,
                supplier_risk_signal=SIGNAL_NORMAL,
                historical_daily_demands=HIST_DEMANDS,
                on_hand_inventory=30.0,
                pipeline_inventory=0.0,
                unit_cost=10.0,
                base_lead_time_days=5,
                calculation_date=CALC_DATE,
            )

    def test_negative_on_hand_raises(self):
        with pytest.raises(ValueError):
            _rec(on_hand=-5.0)

    def test_non_finite_pipeline_raises(self):
        with pytest.raises(ValueError):
            _rec(pipeline=float("inf"))

    def test_zero_lead_time_raises(self):
        with pytest.raises(ValueError):
            build_recommendation(
                sku_id="SKU_001",
                forecast_result=FORECAST_NORMAL,
                supplier_risk_signal=SIGNAL_NORMAL,
                historical_daily_demands=HIST_DEMANDS,
                on_hand_inventory=30.0,
                pipeline_inventory=0.0,
                unit_cost=10.0,
                base_lead_time_days=0,
                calculation_date=CALC_DATE,
            )

    def test_zero_unit_cost_raises(self):
        with pytest.raises(ValueError):
            build_recommendation(
                sku_id="SKU_001",
                forecast_result=FORECAST_NORMAL,
                supplier_risk_signal=SIGNAL_NORMAL,
                historical_daily_demands=HIST_DEMANDS,
                on_hand_inventory=30.0,
                pipeline_inventory=0.0,
                unit_cost=0.0,
                base_lead_time_days=5,
                calculation_date=CALC_DATE,
            )


# ---------------------------------------------------------------------------
# 17. Deterministic identical outputs for identical inputs
# ---------------------------------------------------------------------------

class TestDeterminism:
    def test_identical_outputs(self):
        rec1 = _rec()
        rec2 = _rec()
        assert rec1.safety_stock == rec2.safety_stock
        assert rec1.reorder_point == rec2.reorder_point
        assert rec1.eoq == rec2.eoq
        assert rec1.recommended_order_quantity == rec2.recommended_order_quantity

    def test_all_outputs_finite(self):
        rec = _rec()
        assert math.isfinite(rec.safety_stock)
        assert math.isfinite(rec.reorder_point)
        assert math.isfinite(rec.eoq)
        assert math.isfinite(rec.inventory_position)

    def test_explanation_non_empty(self):
        rec = _rec()
        assert len(rec.explanation) > 50  # Meaningful text

    def test_explanation_contains_sku(self):
        rec = _rec()
        assert "SKU_001" in rec.explanation


# ---------------------------------------------------------------------------
# Policy A and Policy B via service
# ---------------------------------------------------------------------------

class TestPolicyAB:
    def test_policy_a_uses_historical_mean(self):
        rec = _rec(policy="Policy A")
        # Policy A LTD = d̄_hist × L₀ = 20.0 × 5 = 100.0
        assert rec.lead_time_demand == pytest.approx(100.0, rel=1e-6)

    def test_policy_b_uses_forecast_ltd(self):
        rec = _rec(policy="Policy B")
        # Policy B LTD = sum of first 5 forecasts = 10+11+9+10+10 = 50
        assert rec.lead_time_demand == pytest.approx(50.0, rel=1e-6)


# ---------------------------------------------------------------------------
# Specific Scenarios & Association Validation
# ---------------------------------------------------------------------------

class TestServiceScenarios:
    def test_normal_inventory_conditions(self):
        # On hand high (100.0) -> IP=110 > ROP -> should_reorder is False, Q=0
        rec = _rec(on_hand=100.0, pipeline=10.0)
        assert rec.should_reorder is False
        assert rec.recommended_order_quantity == 0
        assert rec.recommendation_priority == "NONE"

    def test_high_demand_triggers_reorder(self):
        high_forecast = ForecastResult(
            sku_id="SKU_001",
            forecast_date=CALC_DATE,
            horizon_days=7,
            point_forecasts=[50.0] * 7,
            total_forecast_demand=350.0,
            daily_mean_demand=50.0,
            forecast_std_error=5.0,
            model_name="Ridge",
        )
        rec = build_recommendation(
            sku_id="SKU_001",
            forecast_result=high_forecast,
            supplier_risk_signal=SIGNAL_NORMAL,
            historical_daily_demands=[50.0] * 14,
            on_hand_inventory=20.0,
            pipeline_inventory=0.0,
            unit_cost=10.0,
            base_lead_time_days=5,
            policy_name="Policy C",
            calculation_date=CALC_DATE,
        )
        assert rec.should_reorder is True
        assert rec.recommended_order_quantity > 0
        assert rec.reorder_point > 20.0

    def test_low_inventory_generates_alert_and_priority(self):
        # On-hand = 2 units, well below safety stock
        rec = _rec(on_hand=2.0, pipeline=0.0)
        assert rec.should_reorder is True
        assert rec.recommendation_priority in ("CRITICAL", "HIGH")
        alert_types = [a.alert_type for a in rec.alerts]
        assert "LOW_INVENTORY" in alert_types

    def test_zero_demand_scenario(self):
        zero_forecast = ForecastResult(
            sku_id="SKU_001",
            forecast_date=CALC_DATE,
            horizon_days=7,
            point_forecasts=[0.0] * 7,
            total_forecast_demand=0.0,
            daily_mean_demand=0.0,
            forecast_std_error=0.0,
            model_name="Naive",
        )
        rec = build_recommendation(
            sku_id="SKU_001",
            forecast_result=zero_forecast,
            supplier_risk_signal=SIGNAL_NORMAL,
            historical_daily_demands=[0.0] * 7,
            on_hand_inventory=10.0,
            pipeline_inventory=0.0,
            unit_cost=10.0,
            base_lead_time_days=5,
            policy_name="Policy B",
            calculation_date=CALC_DATE,
        )
        assert rec.safety_stock == 0.0
        assert rec.reorder_point == 0.0
        assert rec.eoq == 0.0
        assert rec.recommended_order_quantity == 0

    def test_missing_forecast_rejected_when_not_allowed(self):
        with pytest.raises(ValueError, match="forecast_result is missing"):
            build_recommendation(
                sku_id="SKU_001",
                forecast_result=None,
                supplier_risk_signal=SIGNAL_NORMAL,
                historical_daily_demands=HIST_DEMANDS,
                on_hand_inventory=30.0,
                pipeline_inventory=0.0,
                unit_cost=10.0,
                base_lead_time_days=5,
                policy_name="Policy B",
                calculation_date=CALC_DATE,
                allow_missing_forecast=False,
            )

    def test_missing_forecast_fallback_when_allowed(self):
        rec = build_recommendation(
            sku_id="SKU_001",
            forecast_result=None,
            supplier_risk_signal=SIGNAL_NORMAL,
            historical_daily_demands=HIST_DEMANDS,
            on_hand_inventory=30.0,
            pipeline_inventory=0.0,
            unit_cost=10.0,
            base_lead_time_days=5,
            policy_name="Policy B",
            calculation_date=CALC_DATE,
            allow_missing_forecast=True,
        )
        assert rec.lead_time_demand > 0.0
        alert_types = [a.alert_type for a in rec.alerts]
        assert "INSUFFICIENT_DATA" in alert_types

    def test_supplier_association_verification(self):
        # Mismatched expected supplier ID must raise ValueError
        with pytest.raises(ValueError, match="Supplier association mismatch"):
            build_recommendation(
                sku_id="SKU_001",
                forecast_result=FORECAST_NORMAL,
                supplier_risk_signal=SIGNAL_NORMAL,
                historical_daily_demands=HIST_DEMANDS,
                on_hand_inventory=30.0,
                pipeline_inventory=0.0,
                unit_cost=10.0,
                base_lead_time_days=5,
                policy_name="Policy C",
                calculation_date=CALC_DATE,
                expected_supplier_id="SUP_OTHER",
            )

        # Matching expected supplier ID succeeds
        rec = build_recommendation(
            sku_id="SKU_001",
            forecast_result=FORECAST_NORMAL,
            supplier_risk_signal=SIGNAL_NORMAL,
            historical_daily_demands=HIST_DEMANDS,
            on_hand_inventory=30.0,
            pipeline_inventory=0.0,
            unit_cost=10.0,
            base_lead_time_days=5,
            policy_name="Policy C",
            calculation_date=CALC_DATE,
            expected_supplier_id="SUP_001",
        )
        assert rec.supplier_id == "SUP_001"


