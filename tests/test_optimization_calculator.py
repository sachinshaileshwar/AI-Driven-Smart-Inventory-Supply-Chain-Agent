"""Unit tests for src/optimization/calculator.py.

Every expected numeric result in this file has been computed by hand and
documented inline so that an independent reviewer can verify them without
running code.

Tests cover (matching Prompt 6 §8 requirements):
1.  Average daily demand – hand-calculated example.
2.  Effective lead time – normal supplier status.
3.  Effective lead time – confirmed delay.
4.  Potential disruption increases safety stock through variance, not delay.
5.  Safety stock – manually verified result.
6.  Reorder point – manually verified result.
7.  EOQ – manually verified result.
8.  Holding-cost calculation.
9.  Recommended order quantity.
10. No order when inventory position is sufficient.
11. Zero demand handling.
12. UNCLASSIFIED supplier risk.
13. Invalid / negative inputs rejected.
14. Non-finite input rejection.
15-18 are covered via service.py tests.
"""

from __future__ import annotations

import math
from datetime import date

import pytest

from src.optimization.calculator import (
    _compute_eoq,
    _compute_hist_daily_mean,
    _compute_historical_demand_std,
    _compute_ltd_from_forecasts,
    _compute_order_quantity,
    _compute_safety_stock_policy_a,
    _compute_safety_stock_policy_b,
    _compute_safety_stock_policy_c,
    calculate,
    compute_effective_lead_time,
    compute_eoq,
    compute_order_quantity,
    compute_reorder_point,
    compute_safety_stock,
    determine_recommendation_priority,
    generate_inventory_alerts,
)
from src.optimization.models import OptimizationParameters


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

DEMANDS_SIMPLE = [20.0, 22.0, 18.0, 21.0, 19.0, 20.0, 20.0]
# Mean = (20+22+18+21+19+20+20) / 7 = 140 / 7 = 20.0

FORECAST_7 = [10.0, 11.0, 9.0, 10.0, 10.0, 11.0, 10.0]
# Sum = 71.0; mean = 71/7 ≈ 10.1429

CALCULATION_DATE = date(2021, 12, 1)


def _make_params(**overrides) -> OptimizationParameters:
    defaults = dict(
        sku_id="SKU_TEST",
        historical_daily_demands=DEMANDS_SIMPLE,
        forecast_point_forecasts=FORECAST_7,
        forecast_std_error=2.0,
        base_lead_time_days=5,
        confirmed_delay_days=0,
        lead_time_variance=0.0,
        variance_source="NONE",
        on_hand_inventory=30.0,
        pipeline_inventory=10.0,
        service_level_target=0.95,
        z_score=1.645,
        unit_cost=10.0,
        annual_holding_rate=0.20,
        order_fixed_cost=50.0,
        min_order_qty=0,
        supplier_risk_status="NORMAL_STATUS",
        supplier_risk_evidence="Shipment on schedule.",
        policy_name="Policy B",
    )
    defaults.update(overrides)
    return OptimizationParameters(**defaults)


# ---------------------------------------------------------------------------
# 1. Average daily demand
# ---------------------------------------------------------------------------

class TestHistDailyMean:
    def test_basic_mean(self):
        # (20+22+18+21+19+20+20) / 7 = 140/7 = 20.0
        assert _compute_hist_daily_mean(DEMANDS_SIMPLE) == pytest.approx(20.0)

    def test_all_zeros(self):
        assert _compute_hist_daily_mean([0.0, 0.0, 0.0]) == pytest.approx(0.0)

    def test_single_value(self):
        assert _compute_hist_daily_mean([5.0]) == pytest.approx(5.0)

    def test_empty_raises(self):
        with pytest.raises(ValueError, match="empty"):
            _compute_hist_daily_mean([])


class TestHistDemandStd:
    def test_std_known_vector(self):
        # Vector: [2, 4, 4, 4, 5, 5, 7, 9]
        # mean = (2+4+4+4+5+5+7+9) / 8 = 40/8 = 5.0
        # Bessel-corrected sample variance:
        #   Σ(d-5)² = 9+1+1+1+0+0+4+16 = 32
        #   s² = 32 / (8-1) = 32/7 ≈ 4.5714
        #   s  = √(32/7)   ≈ 2.1381
        data = [2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0]
        mean = _compute_hist_daily_mean(data)
        assert mean == pytest.approx(5.0)
        std = _compute_historical_demand_std(data, mean)
        expected_std = math.sqrt(32.0 / 7.0)
        assert std == pytest.approx(expected_std, rel=1e-9)

    def test_single_observation_returns_zero(self):
        assert _compute_historical_demand_std([7.0], 7.0) == 0.0

    def test_all_same_values(self):
        data = [5.0] * 10
        assert _compute_historical_demand_std(data, 5.0) == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 2–3. Effective lead time (via LTD computation)
# ---------------------------------------------------------------------------

class TestLeadTimeDemand:
    def test_ltd_within_horizon(self):
        # L_eff = 3; sum of first 3 forecasts = 10+11+9 = 30
        forecasts = [10.0, 11.0, 9.0, 10.0, 10.0, 11.0, 10.0]
        ltd = _compute_ltd_from_forecasts(forecasts, 3)
        assert ltd == pytest.approx(30.0)

    def test_ltd_exactly_7_days(self):
        # L_eff = 7; sum = 71
        forecasts = FORECAST_7[:]
        ltd = _compute_ltd_from_forecasts(forecasts, 7)
        assert ltd == pytest.approx(71.0)

    def test_ltd_beyond_horizon(self):
        # L_eff = 10; forecasts sum = 71, d_bar_7 = 71/7
        # LTD = 71 + (10-7) * (71/7) = 71 + 3 * 10.1429 = 71 + 30.4286 ≈ 101.4286
        forecasts = FORECAST_7[:]
        ltd = _compute_ltd_from_forecasts(forecasts, 10)
        expected = 71.0 + 3.0 * (71.0 / 7.0)
        assert ltd == pytest.approx(expected, rel=1e-6)

    def test_zero_lead_time_raises(self):
        with pytest.raises(ValueError, match="positive"):
            _compute_ltd_from_forecasts(FORECAST_7, 0)


# ---------------------------------------------------------------------------
# 4. Potential disruption — variance, not delay
# ---------------------------------------------------------------------------

class TestPotentialDisruptionSafetyStock:
    def test_potential_disruption_adds_variance_not_delay(self):
        """POTENTIAL_DISRUPTION must NOT increase L_eff.

        Instead, positive σ_L² must widen the safety stock (bivariate formula).
        """
        # Baseline: NORMAL_STATUS with σ_L² = 0
        rec_normal = calculate(
            _make_params(
                supplier_risk_status="NORMAL_STATUS",
                policy_name="Policy C",
                lead_time_variance=0.0,
                variance_source="NONE",
                confirmed_delay_days=0,
            ),
            calculation_date=CALCULATION_DATE,
        )

        # POTENTIAL_DISRUPTION with σ_L² = 4.0
        rec_disrupt = calculate(
            _make_params(
                supplier_risk_status="POTENTIAL_DISRUPTION",
                policy_name="Policy C",
                lead_time_variance=4.0,
                variance_source="CONFIGURED_EXPERIMENTAL_TIER",
                confirmed_delay_days=0,
            ),
            calculation_date=CALCULATION_DATE,
        )

        # Lead time must NOT have changed
        assert rec_disrupt.effective_lead_time_days == rec_normal.effective_lead_time_days
        # But safety stock must be larger due to σ_L² > 0
        assert rec_disrupt.safety_stock > rec_normal.safety_stock


# ---------------------------------------------------------------------------
# 5. Safety stock – manually verified
# ---------------------------------------------------------------------------

class TestSafetyStock:
    def test_policy_a(self):
        # SS_A = Z × √(L₀) × σ_D
        # Z=1.645, L₀=5, σ_D computed from DEMANDS_SIMPLE
        # mean=20, var = Σ(d-20)² / 6 = (0+4+4+1+1+0+0)/6 = 10/6 ≈ 1.6667
        # σ_D = √1.6667 ≈ 1.2910
        mean = _compute_hist_daily_mean(DEMANDS_SIMPLE)
        sigma_d = _compute_historical_demand_std(DEMANDS_SIMPLE, mean)
        expected_ss = 1.645 * math.sqrt(5) * sigma_d
        computed_ss = _compute_safety_stock_policy_a(1.645, 5, sigma_d)
        assert computed_ss == pytest.approx(expected_ss, rel=1e-9)

    def test_policy_b(self):
        # SS_B = Z × √(L₀) × σ_e = 1.645 × √5 × 2.0
        expected = 1.645 * math.sqrt(5) * 2.0
        assert _compute_safety_stock_policy_b(1.645, 5, 2.0) == pytest.approx(expected)

    def test_policy_c_confirmed(self):
        # SS_C1 = Z × √(L_eff) × σ_e = 1.645 × √(5+1) × 2.0
        expected = 1.645 * math.sqrt(6) * 2.0
        ss = _compute_safety_stock_policy_c(
            z=1.645, l0=5, l_eff=6, sigma_e=2.0,
            d_bar_forecast=10.0, sigma_l_squared=0.0, is_delay_confirmed=True,
        )
        assert ss == pytest.approx(expected)

    def test_policy_c_disruption_bivariate(self):
        # SS_C2 = Z × √(L₀·σ_e² + d̄²·σ_L²)
        #        = 1.645 × √(5·4 + 100·4) = 1.645 × √(20+400) = 1.645 × √420
        # √420 ≈ 20.4939
        # SS ≈ 1.645 × 20.4939 ≈ 33.71
        expected = 1.645 * math.sqrt(5 * 4.0 + 100.0 * 4.0)
        ss = _compute_safety_stock_policy_c(
            z=1.645, l0=5, l_eff=5, sigma_e=2.0,
            d_bar_forecast=10.0, sigma_l_squared=4.0, is_delay_confirmed=False,
        )
        assert ss == pytest.approx(expected, rel=1e-9)

    def test_non_negative_with_zero_sigma(self):
        ss = _compute_safety_stock_policy_b(1.645, 5, 0.0)
        assert ss == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 6. Reorder point
# ---------------------------------------------------------------------------

class TestReorderPoint:
    def test_policy_b_rop(self):
        """ROP = LTD + SS.

        Forecast sum (7 days at [10,11,9,10,10,11,10]) = 71.
        L₀ = 5 → LTD = sum of first 5 = 50.
        SS_B = 1.645 × √5 × 2.0 ≈ 7.356
        ROP ≈ 50 + 7.356 ≈ 57.356
        """
        rec = calculate(_make_params(), calculation_date=CALCULATION_DATE)
        # LTD(5) = 10+11+9+10+10 = 50
        expected_ltd = 50.0
        expected_ss = 1.645 * math.sqrt(5) * 2.0
        expected_rop = expected_ltd + expected_ss
        assert rec.reorder_point == pytest.approx(expected_rop, rel=1e-6)

    def test_rop_non_negative_always(self):
        # Even with zero demand and zero sigma the ROP must be non-negative
        rec = calculate(
            _make_params(
                historical_daily_demands=[0.0] * 7,
                forecast_point_forecasts=[0.0] * 7,
                forecast_std_error=0.0,
            ),
            calculation_date=CALCULATION_DATE,
        )
        assert rec.reorder_point >= 0.0


# ---------------------------------------------------------------------------
# 7. EOQ – manually verified
# ---------------------------------------------------------------------------

class TestEOQ:
    def test_eoq_formula(self):
        """EOQ = √(2KD/h)

        K=50, d̄=10 (from FORECAST_7 mean ≈ 10.1429), D_annual=d̄×365,
        h = 10 × 0.20 = 2.0

        Using forecast mean ≈ 10.1429 for Policy B:
        D = 10.1429 × 365 ≈ 3702.14
        EOQ = √(2 × 50 × 3702.14 / 2.0) = √(185107) ≈ 430.24
        """
        d_bar = sum(FORECAST_7) / 7  # ≈ 10.1429
        annual_demand = d_bar * 365
        h = 10.0 * 0.20
        expected_eoq = math.sqrt(2 * 50.0 * annual_demand / h)
        actual_eoq = _compute_eoq(50.0, annual_demand, h)
        assert actual_eoq == pytest.approx(expected_eoq, rel=1e-9)

    def test_eoq_zero_demand_returns_zero(self):
        assert _compute_eoq(50.0, 0.0, 2.0) == 0.0

    def test_eoq_zero_holding_cost_raises(self):
        with pytest.raises(ValueError, match="annual_holding_cost_per_unit"):
            _compute_eoq(50.0, 3650.0, 0.0)


# ---------------------------------------------------------------------------
# 8. Holding-cost calculation (via full calculate)
# ---------------------------------------------------------------------------

class TestHoldingCost:
    def test_h_equals_c_times_i(self):
        """h = c × i.  With c=10, i=0.20 → h=2.0 $/unit/year."""
        rec = calculate(_make_params(), calculation_date=CALCULATION_DATE)
        assert rec.holding_cost_annual_per_unit == pytest.approx(2.0, rel=1e-9)

    def test_different_cost_parameters(self):
        rec = calculate(
            _make_params(unit_cost=20.0, annual_holding_rate=0.25),
            calculation_date=CALCULATION_DATE,
        )
        assert rec.holding_cost_annual_per_unit == pytest.approx(5.0, rel=1e-9)


# ---------------------------------------------------------------------------
# 9. Recommended order quantity
# ---------------------------------------------------------------------------

class TestOrderQuantity:
    def test_order_quantity_formula(self):
        """Q = max(0, ceil(ROP + EOQ - IP))."""
        rop = 100.0
        eoq = 50.0
        ip = 60.0  # below ROP + EOQ
        q = _compute_order_quantity(rop, eoq, ip, 0)
        # ceil(100 + 50 - 60) = ceil(90) = 90
        assert q == 90

    def test_order_quantity_rounded_up(self):
        q = _compute_order_quantity(10.1, 5.5, 0.0, 0)
        # ceil(10.1 + 5.5) = ceil(15.6) = 16
        assert q == 16

    def test_min_order_qty_applied(self):
        # Q would be 5 but min is 20
        q = _compute_order_quantity(15.0, 5.0, 15.0, 20)
        assert q == 20

    def test_no_order_when_sufficient(self):
        q = _compute_order_quantity(10.0, 20.0, 50.0, 0)
        # 10+20-50 = -20 → max(0, ceil(-20)) = 0
        assert q == 0


# ---------------------------------------------------------------------------
# 10. No order when inventory position is sufficient
# ---------------------------------------------------------------------------

class TestNoOrder:
    def test_no_reorder_when_ip_exceeds_rop(self):
        # IP = 500 far exceeds any ROP from FORECAST_7 demands
        rec = calculate(
            _make_params(on_hand_inventory=450.0, pipeline_inventory=50.0),
            calculation_date=CALCULATION_DATE,
        )
        assert rec.should_reorder is False
        assert rec.recommended_order_quantity == 0


# ---------------------------------------------------------------------------
# 11. Zero demand
# ---------------------------------------------------------------------------

class TestZeroDemand:
    def test_zero_demand_gives_zero_eoq_and_ss(self):
        rec = calculate(
            _make_params(
                historical_daily_demands=[0.0] * 7,
                forecast_point_forecasts=[0.0] * 7,
                forecast_std_error=0.0,
            ),
            calculation_date=CALCULATION_DATE,
        )
        assert rec.safety_stock == pytest.approx(0.0)
        assert rec.eoq == pytest.approx(0.0)
        assert rec.reorder_point >= 0.0
        # Should still return finite results
        assert math.isfinite(rec.safety_stock)
        assert math.isfinite(rec.eoq)
        assert math.isfinite(rec.reorder_point)
        # A warning about zero demand should be emitted
        assert any("zero" in w.lower() for w in rec.warnings)


# ---------------------------------------------------------------------------
# 12. UNCLASSIFIED supplier-risk handling
# ---------------------------------------------------------------------------

class TestUnclassifiedRisk:
    def test_unclassified_uses_variance_not_delay(self):
        """UNCLASSIFIED must not be treated as NORMAL (zero variance).

        It must carry a positive σ_L² which widens safety stock.
        """
        rec_normal = calculate(
            _make_params(
                policy_name="Policy C",
                supplier_risk_status="NORMAL_STATUS",
                lead_time_variance=0.0,
                variance_source="NONE",
            ),
            calculation_date=CALCULATION_DATE,
        )
        rec_unclassified = calculate(
            _make_params(
                policy_name="Policy C",
                supplier_risk_status="UNCLASSIFIED",
                lead_time_variance=4.0,
                variance_source="CONFIGURED_EXPERIMENTAL_TIER",
            ),
            calculation_date=CALCULATION_DATE,
        )
        # Effective lead time must not change (no delay added)
        assert (
            rec_unclassified.effective_lead_time_days
            == rec_normal.effective_lead_time_days
        )
        # Safety stock must be larger for UNCLASSIFIED
        assert rec_unclassified.safety_stock > rec_normal.safety_stock
        # Variance provenance must be preserved
        assert rec_unclassified.variance_source == "CONFIGURED_EXPERIMENTAL_TIER"


# ---------------------------------------------------------------------------
# 13 & 14. Invalid / non-finite input rejection
# ---------------------------------------------------------------------------

class TestInvalidInputs:
    def test_negative_on_hand_rejected(self):
        with pytest.raises(ValueError):
            _make_params(on_hand_inventory=-1.0)

    def test_non_finite_pipeline_rejected(self):
        with pytest.raises(ValueError):
            _make_params(pipeline_inventory=float("nan"))

    def test_zero_lead_time_rejected(self):
        with pytest.raises(ValueError):
            _make_params(base_lead_time_days=0)

    def test_non_finite_forecast_std_rejected(self):
        with pytest.raises(ValueError):
            _make_params(forecast_std_error=float("inf"))

    def test_negative_unit_cost_rejected(self):
        with pytest.raises(ValueError):
            _make_params(unit_cost=-1.0)


# ---------------------------------------------------------------------------
# Determinism: identical inputs → identical outputs
# ---------------------------------------------------------------------------

class TestDeterminism:
    def test_identical_inputs_give_identical_outputs(self):
        p = _make_params()
        rec1 = calculate(p, calculation_date=CALCULATION_DATE)
        rec2 = calculate(p, calculation_date=CALCULATION_DATE)
        assert rec1.safety_stock == rec2.safety_stock
        assert rec1.reorder_point == rec2.reorder_point
        assert rec1.eoq == rec2.eoq
        assert rec1.recommended_order_quantity == rec2.recommended_order_quantity


# ---------------------------------------------------------------------------
# Confirmed delay changes effective lead time
# ---------------------------------------------------------------------------

class TestConfirmedDelay:
    def test_confirmed_delay_increases_l_eff(self):
        rec_no_delay = calculate(
            _make_params(
                policy_name="Policy C",
                confirmed_delay_days=0,
                supplier_risk_status="NORMAL_STATUS",
                variance_source="NONE",
            ),
            calculation_date=CALCULATION_DATE,
        )
        rec_delay = calculate(
            _make_params(
                policy_name="Policy C",
                confirmed_delay_days=3,
                supplier_risk_status="CONFIRMED_DELAY",
                variance_source="NONE",
            ),
            calculation_date=CALCULATION_DATE,
        )
        assert rec_delay.effective_lead_time_days == rec_no_delay.effective_lead_time_days + 3
        # LTD and safety stock must both be larger
        assert rec_delay.lead_time_demand >= rec_no_delay.lead_time_demand
        assert rec_delay.safety_stock >= rec_no_delay.safety_stock

    def test_confirmed_delay_c1_formula(self):
        """SS_C1 = Z × √(L_eff) × σ_e."""
        rec = calculate(
            _make_params(
                policy_name="Policy C",
                confirmed_delay_days=2,
                supplier_risk_status="CONFIRMED_DELAY",
                variance_source="NONE",
                lead_time_variance=0.0,
            ),
            calculation_date=CALCULATION_DATE,
        )
        l_eff = 5 + 2  # = 7
        expected_ss = 1.645 * math.sqrt(l_eff) * 2.0
        assert rec.safety_stock == pytest.approx(expected_ss, rel=1e-6)


# ---------------------------------------------------------------------------
# Variance provenance preserved
# ---------------------------------------------------------------------------

class TestVarianceProvenance:
    def test_provenance_tag_empirical(self):
        rec = calculate(
            _make_params(
                policy_name="Policy C",
                supplier_risk_status="POTENTIAL_DISRUPTION",
                lead_time_variance=2.5,
                variance_source="EMPIRICAL_HISTORICAL",
            ),
            calculation_date=CALCULATION_DATE,
        )
        assert rec.variance_source == "EMPIRICAL_HISTORICAL"

    def test_provenance_tag_tier(self):
        rec = calculate(
            _make_params(
                policy_name="Policy C",
                supplier_risk_status="UNCLASSIFIED",
                lead_time_variance=4.0,
                variance_source="CONFIGURED_EXPERIMENTAL_TIER",
            ),
            calculation_date=CALCULATION_DATE,
        )
        assert rec.variance_source == "CONFIGURED_EXPERIMENTAL_TIER"

    def test_provenance_none_for_normal(self):
        rec = calculate(
            _make_params(
                policy_name="Policy C",
                supplier_risk_status="NORMAL_STATUS",
                lead_time_variance=0.0,
                variance_source="NONE",
            ),
            calculation_date=CALCULATION_DATE,
        )
        assert rec.variance_source == "NONE"


# ---------------------------------------------------------------------------
# Structured component calculator tests
# ---------------------------------------------------------------------------

class TestComputeEffectiveLeadTime:
    def test_normal_lead_time(self):
        assert compute_effective_lead_time(5, 0, False) == 5

    def test_confirmed_delay(self):
        assert compute_effective_lead_time(5, 3, True) == 8

    def test_potential_disruption_does_not_add_delay(self):
        # Even if delay days was reported, if not confirmed, effective is base
        assert compute_effective_lead_time(5, 3, False) == 5

    def test_invalid_lead_time_raises(self):
        with pytest.raises(ValueError):
            compute_effective_lead_time(0, 0, False)
        with pytest.raises(ValueError):
            compute_effective_lead_time(5, -1, True)


class TestComputeSafetyStockStructured:
    def test_policy_a_structured(self):
        res = compute_safety_stock(
            z_score=1.645,
            base_lead_time_days=4,
            effective_lead_time_days=4,
            sigma_demand=3.0,
            forecast_daily_mean=10.0,
            lead_time_variance=0.0,
            is_delay_confirmed=False,
            policy_name="Policy A",
        )
        # 1.645 * sqrt(4) * 3 = 1.645 * 2 * 3 = 9.87
        assert res.safety_stock == pytest.approx(9.87)
        assert res.policy_name == "Policy A"
        assert res.uncertainty_type == "HISTORICAL_DEMAND_STD"
        assert res.is_bivariate is False

    def test_policy_b_structured(self):
        res = compute_safety_stock(
            z_score=1.645,
            base_lead_time_days=4,
            effective_lead_time_days=4,
            sigma_demand=2.0,
            forecast_daily_mean=10.0,
            lead_time_variance=0.0,
            is_delay_confirmed=False,
            policy_name="Policy B",
        )
        # 1.645 * sqrt(4) * 2 = 6.58
        assert res.safety_stock == pytest.approx(6.58)
        assert res.policy_name == "Policy B"
        assert res.uncertainty_type == "FORECAST_RESIDUAL_STD"

    def test_policy_c_confirmed_structured(self):
        res = compute_safety_stock(
            z_score=1.645,
            base_lead_time_days=4,
            effective_lead_time_days=9,
            sigma_demand=2.0,
            forecast_daily_mean=10.0,
            lead_time_variance=0.0,
            is_delay_confirmed=True,
            policy_name="Policy C",
        )
        # 1.645 * sqrt(9) * 2 = 1.645 * 3 * 2 = 9.87
        assert res.safety_stock == pytest.approx(9.87)
        assert res.is_bivariate is False

    def test_policy_c_disruption_bivariate_structured(self):
        res = compute_safety_stock(
            z_score=1.645,
            base_lead_time_days=4,
            effective_lead_time_days=4,
            sigma_demand=2.0,
            forecast_daily_mean=5.0,
            lead_time_variance=4.0,
            is_delay_confirmed=False,
            policy_name="Policy C",
        )
        # under_sqrt = 4 * 2^2 + 5^2 * 4 = 16 + 100 = 116
        expected = 1.645 * math.sqrt(116.0)
        assert res.safety_stock == pytest.approx(expected)
        assert res.is_bivariate is True


class TestComputeReorderPointStructured:
    def test_reorder_point_calculation(self):
        res = compute_reorder_point(lead_time_demand=50.0, safety_stock=15.0, effective_lead_time_days=5)
        assert res.reorder_point == pytest.approx(65.0)
        assert res.effective_lead_time_days == 5


class TestComputeEOQStructured:
    def test_eoq_calculation(self):
        # K=50, D=3650, c=10, i=0.20 -> h=2.0 -> EOQ = sqrt(2*50*3650/2) = sqrt(182500) ≈ 427.20
        res = compute_eoq(order_fixed_cost=50.0, annual_demand=3650.0, unit_cost=10.0, annual_holding_rate=0.20)
        assert res.eoq == pytest.approx(math.sqrt(182500.0))
        assert res.annual_holding_cost_per_unit == pytest.approx(2.0)


class TestComputeOrderQuantityModular:
    def test_order_when_below_rop(self):
        # ROP=50, EOQ=100, IP=40 -> raw = 50+100-40 = 110
        qty = compute_order_quantity(rop=50.0, eoq=100.0, inventory_position=40.0)
        assert qty == 110

    def test_no_order_when_above_rop(self):
        # ROP=50, EOQ=100, IP=160 -> raw = 50+100-160 = -10 <= 0 -> 0
        qty = compute_order_quantity(rop=50.0, eoq=100.0, inventory_position=160.0)
        assert qty == 0

    def test_min_order_qty_applied(self):
        qty = compute_order_quantity(rop=50.0, eoq=10.0, inventory_position=55.0, min_order_qty=25)
        # raw = 50 + 10 - 55 = 5 -> with min_order_qty=25 -> 25
        assert qty == 25


class TestInventoryAlertsAndPriority:
    def test_critical_out_of_stock_alert(self):
        alerts = generate_inventory_alerts(
            sku_id="SKU_1",
            supplier_id="SUP_1",
            on_hand=0.0,
            safety_stock=10.0,
            should_reorder=True,
            supplier_risk_status="NORMAL_STATUS",
            confirmed_delay_days=0,
            lead_time_variance=0.0,
            history_len=30,
            forecast_std_error=1.5,
        )
        types = [a.alert_type for a in alerts]
        severities = [a.severity for a in alerts]
        assert "LOW_INVENTORY" in types
        assert "CRITICAL" in severities
        priority = determine_recommendation_priority(
            should_reorder=True,
            on_hand=0.0,
            safety_stock=10.0,
            inventory_position=0.0,
            confirmed_delay_days=0,
        )
        assert priority == "CRITICAL"

    def test_confirmed_delay_alert(self):
        alerts = generate_inventory_alerts(
            sku_id="SKU_1",
            supplier_id="SUP_1",
            on_hand=50.0,
            safety_stock=10.0,
            should_reorder=False,
            supplier_risk_status="CONFIRMED_DELAY",
            confirmed_delay_days=4,
            lead_time_variance=0.0,
            history_len=30,
            forecast_std_error=1.5,
        )
        delay_alerts = [a for a in alerts if a.alert_type == "CONFIRMED_SUPPLIER_DELAY"]
        assert len(delay_alerts) == 1
        assert "4 days" in delay_alerts[0].message
