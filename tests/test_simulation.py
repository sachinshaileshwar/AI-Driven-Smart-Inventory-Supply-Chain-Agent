"""Comprehensive tests for the chronological inventory simulation and 3-policy comparison."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Dict, List

import pandas as pd
import pytest

from src.dashboard.data_loader import load_simulation_comparison
from src.forecasting.baselines import MA7Forecaster
from src.simulation.engine import (
    build_supplier_schedule,
    generate_leak_free_forecasts,
    run_sku_simulation,
)
from src.simulation.models import SimulationConfig, SupplierScheduleEvent
from src.simulation.service import SimulationService
from src.supplier_risk.classifier import classify_supplier_message
from src.supplier_risk.models import RiskStatus


def _make_sku_df(
    sku_id: str,
    start: date,
    demands: List[float],
    unit_price: float = 10.0,
) -> pd.DataFrame:
    rows = []
    for i, d in enumerate(demands):
        rows.append(
            {
                "sku_id": sku_id,
                "sale_date": start + timedelta(days=i),
                "units_sold": float(d),
                "unit_price": unit_price,
                "is_imputed_zero": 0,
            }
        )
    return pd.DataFrame(rows)


def _make_constant_schedule(
    sim_dates: List[date],
    sku_id: str,
    message_text: str,
    realized_delay_days: int = 0,
) -> Dict[date, SupplierScheduleEvent]:
    schedule: Dict[date, SupplierScheduleEvent] = {}
    for i, d in enumerate(sim_dates):
        sig = classify_supplier_message(
            message_text=message_text,
            supplier_id=f"SUP_{sku_id}",
            message_id=f"TEST_{sku_id}_{i}",
            message_date=d,
            is_synthetic=True,
        )
        schedule[d] = SupplierScheduleEvent(
            event_date=d,
            visible_signal=sig,
            realized_delay_days=realized_delay_days,
        )
    return schedule


def test_fixed_threshold_replenishment_policy_a() -> None:
    start = date(2025, 1, 1)
    # 30 days history at 10/day + 10 days simulation at 10/day
    df = _make_sku_df("SKU_A", start, [10.0] * 40)
    sim_start = start + timedelta(days=30)
    sim_end = start + timedelta(days=39)
    cfg = SimulationConfig(base_lead_time_days=5, fixed_rop_override=60.0, order_fixed_cost=50.0)

    res = run_sku_simulation(
        sku_id="SKU_A",
        policy_name="Policy A",
        full_sku_df=df,
        sim_start_date=sim_start,
        sim_end_date=sim_end,
        initial_inventory=65.0,  # After day 1 demand of 10 -> 55 <= 60 -> triggers order!
        unit_cost=10.0,
        config=cfg,
    )
    assert res.daily_records[0].reorder_point == 60.0
    assert res.daily_records[0].order_placed is True
    assert res.metrics.number_of_purchase_orders >= 1


def test_forecast_driven_replenishment_policy_b_ignores_delay() -> None:
    start = date(2025, 1, 1)
    df = _make_sku_df("SKU_B", start, [20.0] * 40)
    sim_start = start + timedelta(days=30)
    sim_end = start + timedelta(days=39)
    sim_dates = [sim_start + timedelta(days=i) for i in range(10)]
    schedule = _make_constant_schedule(
        sim_dates,
        "SKU_B",
        "Notice: Shipment delayed by 4 days due to customs.",
        realized_delay_days=4,
    )
    cfg = SimulationConfig(base_lead_time_days=5)

    res_b = run_sku_simulation(
        sku_id="SKU_B",
        policy_name="Policy B",
        full_sku_df=df,
        sim_start_date=sim_start,
        sim_end_date=sim_end,
        initial_inventory=50.0,
        unit_cost=10.0,
        config=cfg,
        supplier_schedule=schedule,
        sigma_e=3.0,
    )
    # Policy B must keep nominal lead time 5 even though message reports +4d delay
    for rec in res_b.daily_records:
        assert rec.effective_lead_time_days == 5
    if res_b.purchase_orders:
        assert res_b.purchase_orders[0].expected_lead_time_days == 5
        assert res_b.purchase_orders[0].actual_lead_time_days == 9


def test_supplier_delay_adaptation_policy_c() -> None:
    start = date(2025, 1, 1)
    df = _make_sku_df("SKU_C", start, [20.0] * 40)
    sim_start = start + timedelta(days=30)
    sim_end = start + timedelta(days=39)
    sim_dates = [sim_start + timedelta(days=i) for i in range(10)]
    schedule = _make_constant_schedule(
        sim_dates,
        "SKU_C",
        "Shipment delayed by 3 days due to port congestion.",
        realized_delay_days=3,
    )
    cfg = SimulationConfig(base_lead_time_days=5)

    res_c = run_sku_simulation(
        sku_id="SKU_C",
        policy_name="Policy C",
        full_sku_df=df,
        sim_start_date=sim_start,
        sim_end_date=sim_end,
        initial_inventory=50.0,
        unit_cost=10.0,
        config=cfg,
        supplier_schedule=schedule,
        sigma_e=3.0,
    )
    assert res_c.daily_records[0].effective_lead_time_days == 8
    assert res_c.daily_records[0].supplier_risk_status == RiskStatus.CONFIRMED_DELAY.value
    assert res_c.purchase_orders[0].expected_lead_time_days == 8


def test_potential_disruption_and_unclassified_handling_policy_c() -> None:
    start = date(2025, 1, 1)
    df = _make_sku_df("SKU_U", start, [20.0] * 40)
    sim_start = start + timedelta(days=30)
    sim_end = start + timedelta(days=34)
    sim_dates = [sim_start + timedelta(days=i) for i in range(5)]
    cfg = SimulationConfig(base_lead_time_days=5)

    normal_sched = _make_constant_schedule(sim_dates, "SKU_U", "Order dispatched on schedule.")
    disrupt_sched = _make_constant_schedule(sim_dates, "SKU_U", "Port congestion may affect shipment schedules.")
    unclass_sched = _make_constant_schedule(sim_dates, "SKU_U", "Invoice #9921 attached for your records.")

    res_norm = run_sku_simulation(
        sku_id="SKU_U",
        policy_name="Policy C",
        full_sku_df=df,
        sim_start_date=sim_start,
        sim_end_date=sim_end,
        initial_inventory=500.0,
        unit_cost=10.0,
        config=cfg,
        supplier_schedule=normal_sched,
        sigma_e=2.0,
    )
    res_disrupt = run_sku_simulation(
        sku_id="SKU_U",
        policy_name="Policy C",
        full_sku_df=df,
        sim_start_date=sim_start,
        sim_end_date=sim_end,
        initial_inventory=500.0,
        unit_cost=10.0,
        config=cfg,
        supplier_schedule=disrupt_sched,
        sigma_e=2.0,
    )
    res_unclass = run_sku_simulation(
        sku_id="SKU_U",
        policy_name="Policy C",
        full_sku_df=df,
        sim_start_date=sim_start,
        sim_end_date=sim_end,
        initial_inventory=500.0,
        unit_cost=10.0,
        config=cfg,
        supplier_schedule=unclass_sched,
        sigma_e=2.0,
    )

    # Potential disruption: keeps nominal lead time 5 (no invented delay) but expands safety stock
    assert res_disrupt.daily_records[0].effective_lead_time_days == 5
    assert res_disrupt.daily_records[0].safety_stock > res_norm.daily_records[0].safety_stock

    # Unclassified: must NOT be treated as normal
    assert res_unclass.daily_records[0].supplier_risk_status == RiskStatus.UNCLASSIFIED.value
    assert res_unclass.daily_records[0].safety_stock > res_norm.daily_records[0].safety_stock


def test_purchase_order_arrival_and_chronological_event_order() -> None:
    start = date(2025, 1, 1)
    df = _make_sku_df("SKU_PO", start, [10.0] * 35)
    sim_start = start + timedelta(days=30)
    sim_end = start + timedelta(days=34)  # 5 days
    cfg = SimulationConfig(base_lead_time_days=2, fixed_rop_override=100.0)

    res = run_sku_simulation(
        sku_id="SKU_PO",
        policy_name="Policy A",
        full_sku_df=df,
        sim_start_date=sim_start,
        sim_end_date=sim_end,
        initial_inventory=15.0,
        unit_cost=10.0,
        config=cfg,
    )
    # Day 1: opening 15, demand 10 -> closing 5 <= 100 -> PO placed, arrives Day 1 + 2 = Day 3
    assert res.daily_records[0].order_placed is True
    assert res.daily_records[0].actual_delivery_date == sim_start + timedelta(days=2)
    # Day 2: opening 5, demand 10 -> fulfilled 5, unfulfilled 5 (stockout!)
    assert res.daily_records[1].demand_fulfilled == 5.0
    assert res.daily_records[1].demand_unfulfilled == 5.0
    # Day 3: Phase 1 arrival happens BEFORE Phase 2 demand, so demand of 10 is fully fulfilled!
    assert res.daily_records[2].arriving_units > 0.0
    assert res.daily_records[2].demand_unfulfilled == 0.0


def test_inventory_conservation_and_stockouts() -> None:
    start = date(2025, 1, 1)
    demands = [10.0] * 30 + [50.0, 60.0, 20.0, 0.0, 30.0]
    df = _make_sku_df("SKU_CONS", start, demands)
    sim_start = start + timedelta(days=30)
    sim_end = start + timedelta(days=34)
    cfg = SimulationConfig(base_lead_time_days=3)

    res = run_sku_simulation(
        sku_id="SKU_CONS",
        policy_name="Policy B",
        full_sku_df=df,
        sim_start_date=sim_start,
        sim_end_date=sim_end,
        initial_inventory=40.0,
        unit_cost=12.0,
        config=cfg,
    )
    for rec in res.daily_records:
        # Conservation: opening + arriving == available; available - fulfilled == closing
        assert rec.available_inventory == pytest.approx(rec.opening_inventory + rec.arriving_units)
        assert rec.closing_inventory == pytest.approx(rec.available_inventory - rec.demand_fulfilled)
        assert rec.demand_fulfilled + rec.demand_unfulfilled == pytest.approx(rec.daily_demand)

    assert res.metrics.stockout_days >= 1
    assert res.metrics.units_unfulfilled > 0.0
    assert 0.0 <= res.metrics.fill_rate < 1.0


def test_zero_demand_and_high_demand_scenarios() -> None:
    start = date(2025, 1, 1)
    df_zero = _make_sku_df("SKU_Z", start, [0.0] * 35)
    df_high = _make_sku_df("SKU_H", start, [500.0] * 35)
    sim_start = start + timedelta(days=30)
    sim_end = start + timedelta(days=34)
    cfg = SimulationConfig(base_lead_time_days=5)

    res_z = run_sku_simulation(
        sku_id="SKU_Z",
        policy_name="Policy C",
        full_sku_df=df_zero,
        sim_start_date=sim_start,
        sim_end_date=sim_end,
        initial_inventory=20.0,
        unit_cost=5.0,
        config=cfg,
    )
    assert res_z.metrics.total_demand == 0.0
    assert res_z.metrics.fill_rate == 1.0
    assert res_z.metrics.stockout_days == 0

    res_h = run_sku_simulation(
        sku_id="SKU_H",
        policy_name="Policy C",
        full_sku_df=df_high,
        sim_start_date=sim_start,
        sim_end_date=sim_end,
        initial_inventory=100.0,
        unit_cost=5.0,
        config=cfg,
    )
    assert res_h.metrics.number_of_purchase_orders >= 1
    assert res_h.daily_records[0].order_quantity > 0


def test_no_future_data_leakage() -> None:
    start = date(2025, 1, 1)
    # Identical history for first 35 days; massive spike on day 36
    base_demands = [10.0] * 35 + [10.0] * 5
    spike_demands = [10.0] * 35 + [10000.0] * 5
    df_base = _make_sku_df("SKU_LEAK", start, base_demands)
    df_spike = _make_sku_df("SKU_LEAK", start, spike_demands)

    sim_dates = [start + timedelta(days=i) for i in range(30, 35)]
    fc_base = generate_leak_free_forecasts(
        sku_id="SKU_LEAK",
        full_sku_df=df_base,
        sim_dates=sim_dates,
        forecaster=MA7Forecaster(),
    )
    fc_spike = generate_leak_free_forecasts(
        sku_id="SKU_LEAK",
        full_sku_df=df_spike,
        sim_dates=sim_dates,
        forecaster=MA7Forecaster(),
    )
    for d in sim_dates:
        assert fc_base[d].point_forecasts == fc_spike[d].point_forecasts


def test_policy_comparison_fairness_and_reproducibility() -> None:
    service = SimulationService()
    report1 = service.run_comparison(
        top_n_skus=3,
        config=SimulationConfig(random_seed=42),
        save_artifacts=False,
    )
    report2 = service.run_comparison(
        top_n_skus=3,
        config=SimulationConfig(random_seed=42),
        save_artifacts=False,
    )

    # Deterministic reproducibility
    assert report1.comparison_rows == report2.comparison_rows

    # Fairness: all 3 policies see exact same total_demand and simulation_days
    demands = {r["total_demand"] for r in report1.comparison_rows}
    days = {r["simulation_days"] for r in report1.comparison_rows}
    assert len(demands) == 1
    assert len(days) == 1

    # Selecting Policy A vs B vs C produces distinct behaviors
    costs = [r["total_inventory_cost"] for r in report1.comparison_rows]
    assert len(set(costs)) >= 2


def test_backend_integration_load_simulation_comparison() -> None:
    sim_data = load_simulation_comparison(
        top_n_skus=3,
        selected_policy="Policy C",
        save_artifacts=False,
    )
    assert sim_data["selected_policy"] == "Policy C"
    assert sim_data["selected_policy_metrics"]["policy_name"] == "Policy C"
    assert len(sim_data["policy_comparison"]) == 3
    assert len(sim_data["sku_level_performance"]) == 9

