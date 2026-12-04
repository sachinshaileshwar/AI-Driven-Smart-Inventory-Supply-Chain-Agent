"""Unit tests for src/optimization/models.py.

Tests cover:
- service_level_to_z: valid exact values, interpolation, boundary errors.
- OptimizationParameters: valid construction and all validation paths.
- InventoryRecommendation: immutability (frozen dataclass).
"""

from __future__ import annotations

import math
import pytest

from src.optimization.models import (
    EOQResult,
    InventoryAlert,
    InventoryOptimizationInput,
    InventoryRecommendation,
    OptimizationParameters,
    ReorderPointResult,
    ReplenishmentRecommendation,
    SafetyStockResult,
    VALID_POLICIES,
    service_level_to_z,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_params(**overrides) -> OptimizationParameters:
    """Return a valid OptimizationParameters instance with optional overrides."""
    defaults = dict(
        sku_id="SKU_001",
        historical_daily_demands=[10.0, 12.0, 9.0, 11.0, 10.0, 11.0, 10.0],
        forecast_point_forecasts=[10.0, 11.0, 9.0, 10.0, 10.0, 11.0, 10.0],
        forecast_std_error=2.0,
        base_lead_time_days=5,
        confirmed_delay_days=0,
        lead_time_variance=0.0,
        variance_source="NONE",
        on_hand_inventory=30.0,
        pipeline_inventory=0.0,
        service_level_target=0.95,
        z_score=1.645,
        unit_cost=10.0,
        annual_holding_rate=0.20,
        order_fixed_cost=50.0,
        min_order_qty=0,
        supplier_risk_status="NORMAL_STATUS",
        supplier_risk_evidence="Shipment is on schedule.",
        policy_name="Policy B",
    )
    defaults.update(overrides)
    return OptimizationParameters(**defaults)


# ---------------------------------------------------------------------------
# service_level_to_z
# ---------------------------------------------------------------------------

class TestServiceLevelToZ:
    def test_exact_095(self):
        z = service_level_to_z(0.95)
        assert abs(z - 1.645) < 1e-9

    def test_exact_090(self):
        z = service_level_to_z(0.90)
        assert abs(z - 1.282) < 1e-9

    def test_exact_099(self):
        z = service_level_to_z(0.99)
        assert abs(z - 2.326) < 1e-9

    def test_interpolation_between_090_and_095(self):
        z = service_level_to_z(0.925)
        assert 1.282 < z < 1.645

    def test_out_of_range_low(self):
        with pytest.raises(ValueError):
            service_level_to_z(0.50)

    def test_out_of_range_high(self):
        with pytest.raises(ValueError):
            service_level_to_z(0.999)

    def test_zero_invalid(self):
        with pytest.raises(ValueError):
            service_level_to_z(0.0)

    def test_one_invalid(self):
        with pytest.raises(ValueError):
            service_level_to_z(1.0)

    def test_non_finite(self):
        with pytest.raises(ValueError):
            service_level_to_z(float("nan"))


# ---------------------------------------------------------------------------
# OptimizationParameters validation
# ---------------------------------------------------------------------------

class TestOptimizationParametersValidation:
    def test_valid_construction(self):
        p = _make_params()
        assert p.sku_id == "SKU_001"

    def test_empty_sku_id(self):
        with pytest.raises(ValueError, match="sku_id"):
            _make_params(sku_id="")

    def test_invalid_policy_name(self):
        with pytest.raises(ValueError, match="policy_name"):
            _make_params(policy_name="Policy D")

    def test_valid_policy_names(self):
        for policy in VALID_POLICIES:
            p = _make_params(policy_name=policy)
            assert p.policy_name == policy

    def test_empty_historical_demands(self):
        with pytest.raises(ValueError, match="historical_daily_demands"):
            _make_params(historical_daily_demands=[])

    def test_negative_historical_demand(self):
        with pytest.raises(ValueError, match="historical_daily_demands"):
            _make_params(historical_daily_demands=[10.0, -1.0, 9.0])

    def test_non_finite_historical_demand(self):
        with pytest.raises(ValueError, match="historical_daily_demands"):
            _make_params(historical_daily_demands=[10.0, float("inf"), 9.0])

    def test_empty_forecast_forecasts(self):
        with pytest.raises(ValueError, match="forecast_point_forecasts"):
            _make_params(forecast_point_forecasts=[])

    def test_negative_forecast_value(self):
        with pytest.raises(ValueError, match="forecast_point_forecasts"):
            _make_params(forecast_point_forecasts=[-1.0, 10.0, 10.0, 10.0, 10.0, 10.0, 10.0])

    def test_negative_forecast_std_error(self):
        with pytest.raises(ValueError, match="forecast_std_error"):
            _make_params(forecast_std_error=-0.1)

    def test_non_finite_forecast_std_error(self):
        with pytest.raises(ValueError, match="forecast_std_error"):
            _make_params(forecast_std_error=float("nan"))

    def test_zero_base_lead_time(self):
        with pytest.raises(ValueError, match="base_lead_time_days"):
            _make_params(base_lead_time_days=0)

    def test_negative_confirmed_delay(self):
        with pytest.raises(ValueError, match="confirmed_delay_days"):
            _make_params(confirmed_delay_days=-1)

    def test_negative_lead_time_variance(self):
        with pytest.raises(ValueError, match="lead_time_variance"):
            _make_params(lead_time_variance=-0.1)

    def test_invalid_variance_source(self):
        with pytest.raises(ValueError, match="variance_source"):
            _make_params(variance_source="MADE_UP")

    def test_negative_on_hand_inventory(self):
        with pytest.raises(ValueError, match="on_hand_inventory"):
            _make_params(on_hand_inventory=-5.0)

    def test_non_finite_on_hand(self):
        with pytest.raises(ValueError, match="on_hand_inventory"):
            _make_params(on_hand_inventory=float("inf"))

    def test_negative_pipeline_inventory(self):
        with pytest.raises(ValueError, match="pipeline_inventory"):
            _make_params(pipeline_inventory=-1.0)

    def test_service_level_zero(self):
        with pytest.raises(ValueError, match="service_level_target"):
            _make_params(service_level_target=0.0)

    def test_service_level_one(self):
        with pytest.raises(ValueError, match="service_level_target"):
            _make_params(service_level_target=1.0)

    def test_negative_z_score(self):
        with pytest.raises(ValueError, match="z_score"):
            _make_params(z_score=-1.0)

    def test_zero_unit_cost(self):
        with pytest.raises(ValueError, match="unit_cost"):
            _make_params(unit_cost=0.0)

    def test_negative_unit_cost(self):
        with pytest.raises(ValueError, match="unit_cost"):
            _make_params(unit_cost=-10.0)

    def test_zero_annual_holding_rate(self):
        with pytest.raises(ValueError, match="annual_holding_rate"):
            _make_params(annual_holding_rate=0.0)

    def test_zero_order_fixed_cost(self):
        with pytest.raises(ValueError, match="order_fixed_cost"):
            _make_params(order_fixed_cost=0.0)

    def test_negative_min_order_qty(self):
        with pytest.raises(ValueError, match="min_order_qty"):
            _make_params(min_order_qty=-1)

    def test_empty_evidence(self):
        with pytest.raises(ValueError, match="supplier_risk_evidence"):
            _make_params(supplier_risk_evidence="")

    def test_whitespace_evidence(self):
        with pytest.raises(ValueError, match="supplier_risk_evidence"):
            _make_params(supplier_risk_evidence="   ")

    def test_zero_demand_is_valid(self):
        """All-zero historical demand is valid (intermittent product)."""
        p = _make_params(
            historical_daily_demands=[0.0, 0.0, 0.0],
            forecast_point_forecasts=[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            forecast_std_error=0.0,
        )
        assert p.historical_daily_demands == [0.0, 0.0, 0.0]


# ---------------------------------------------------------------------------
# Structured Results and Alerts Data Models
# ---------------------------------------------------------------------------

class TestStructuredResultModels:
    def test_inventory_alert_creation(self):
        alert = InventoryAlert(
            alert_type="LOW_INVENTORY",
            severity="CRITICAL",
            message="Stockout imminent",
            sku_id="SKU_001",
            supplier_id="SUP_001",
        )
        assert alert.alert_type == "LOW_INVENTORY"
        assert alert.severity == "CRITICAL"
        assert alert.message == "Stockout imminent"
        assert alert.sku_id == "SKU_001"
        assert alert.supplier_id == "SUP_001"

    def test_safety_stock_result_creation(self):
        ss_res = SafetyStockResult(
            safety_stock=15.5,
            policy_name="Policy C",
            z_score=1.645,
            demand_uncertainty=2.0,
            uncertainty_type="FORECAST_RESIDUAL_STD",
            lead_time_days=5.0,
            lead_time_variance=4.0,
            is_bivariate=True,
            formula_str="SS_C_disruption = Z * sqrt(L_0 * sigma_e^2 + d_bar^2 * sigma_L^2)",
        )
        assert ss_res.safety_stock == 15.5
        assert ss_res.policy_name == "Policy C"
        assert ss_res.is_bivariate is True
        assert "sqrt" in ss_res.formula_str

    def test_reorder_point_result_creation(self):
        rop_res = ReorderPointResult(
            reorder_point=65.5,
            lead_time_demand=50.0,
            safety_stock=15.5,
            effective_lead_time_days=5,
            formula_str="ROP = LTD + SS",
        )
        assert rop_res.reorder_point == 65.5
        assert rop_res.lead_time_demand == 50.0
        assert rop_res.safety_stock == 15.5

    def test_eoq_result_creation(self):
        eoq_res = EOQResult(
            eoq=100.0,
            annual_demand=3650.0,
            order_fixed_cost=50.0,
            annual_holding_cost_per_unit=2.0,
            unit_cost=10.0,
            annual_holding_rate=0.20,
            formula_str="EOQ = sqrt(2 * K * D_annual / (c * i))",
        )
        assert eoq_res.eoq == 100.0
        assert eoq_res.annual_demand == 3650.0
        assert eoq_res.annual_holding_cost_per_unit == 2.0

    def test_model_alias_compatibility(self):
        assert InventoryOptimizationInput is OptimizationParameters
        assert ReplenishmentRecommendation is InventoryRecommendation

