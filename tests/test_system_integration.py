"""End-to-end system integration tests (Prompt 9 Phase 7).

Validates:
- Complete application pipeline via SupplyChainAgentService
- Policy switching (Policy A, Policy B, Policy C) updating real calculations
- Forecast-to-optimization and supplier-risk-to-optimization integration
- Simulation result generation and policy comparison metrics
- Dashboard data service integration across all views
"""

from __future__ import annotations

from datetime import date

from src.agent.service import SupplyChainAgentService
from src.dashboard.data_loader import (
    get_aggregate_demand_series,
    load_agent_report,
    load_simulation_comparison,
)
from src.forecasting.base import ForecastResult
from src.optimization.service import build_recommendation
from src.supplier_risk.classifier import classify_supplier_message


def test_policy_switching_updates_backend_calculations() -> None:
    """Selecting Policy A, B, or C must change real safety stock & ROP outputs."""
    service = SupplyChainAgentService()
    rep_a = service.run_workflow(top_n_skus=3, policy_name="Policy A", force_refresh=True)
    rep_b = service.run_workflow(top_n_skus=3, policy_name="Policy B", force_refresh=True)
    rep_c = service.run_workflow(top_n_skus=3, policy_name="Policy C", force_refresh=True)

    assert rep_a.status == "SUCCESS"
    assert rep_b.status == "SUCCESS"
    assert rep_c.status == "SUCCESS"

    assert rep_a.policy_name == "Policy A"
    assert rep_b.policy_name == "Policy B"
    assert rep_c.policy_name == "Policy C"

    ss_a = [r["safety_stock"] for r in rep_a.recommendations]
    ss_b = [r["safety_stock"] for r in rep_b.recommendations]
    ss_c = [r["safety_stock"] for r in rep_c.recommendations]

    # Policies must produce distinct numerical outputs
    assert ss_a != ss_b
    assert ss_b != ss_c


def test_forecast_and_supplier_risk_to_optimization_integration() -> None:
    """Verify ForecastResult and SupplierRiskSignal flow cleanly into build_recommendation."""
    fc = ForecastResult(
        sku_id="SKU_INT",
        forecast_date=date(2026, 1, 10),
        horizon_days=7,
        point_forecasts=[20.0] * 7,
        total_forecast_demand=140.0,
        daily_mean_demand=20.0,
        forecast_std_error=4.0,
        model_name="Ridge",
    )
    sig_normal = classify_supplier_message(
        message_text="Order dispatched on schedule.",
        supplier_id="SUP_INT",
        message_date=date(2026, 1, 10),
    )
    sig_delay = classify_supplier_message(
        message_text="Shipment delayed by 3 days due to port bottleneck.",
        supplier_id="SUP_INT",
        message_date=date(2026, 1, 10),
    )

    rec_norm = build_recommendation(
        sku_id="SKU_INT",
        forecast_result=fc,
        supplier_risk_signal=sig_normal,
        historical_daily_demands=[20.0] * 30,
        on_hand_inventory=50.0,
        pipeline_inventory=0.0,
        unit_cost=10.0,
        base_lead_time_days=7,
        policy_name="Policy C",
    )
    rec_delay = build_recommendation(
        sku_id="SKU_INT",
        forecast_result=fc,
        supplier_risk_signal=sig_delay,
        historical_daily_demands=[20.0] * 30,
        on_hand_inventory=50.0,
        pipeline_inventory=0.0,
        unit_cost=10.0,
        base_lead_time_days=7,
        policy_name="Policy C",
    )

    assert rec_norm.effective_lead_time_days == 7
    assert rec_delay.effective_lead_time_days == 10
    assert rec_delay.reorder_point > rec_norm.reorder_point
    assert rec_delay.safety_stock > rec_norm.safety_stock


def test_dashboard_data_services_end_to_end() -> None:
    """Verify load_agent_report, get_aggregate_demand_series, and load_simulation_comparison."""
    report = load_agent_report(top_n_skus=3, policy_name="Policy C")
    assert report.status == "SUCCESS"
    assert len(report.recommendations) == 3

    hist_df, fc_df = get_aggregate_demand_series(report.recommendations, lookback_days=30)
    assert not hist_df.empty
    assert len(fc_df) == 7

    sim_data = load_simulation_comparison(top_n_skus=3, selected_policy="Policy B")
    assert sim_data["selected_policy"] == "Policy B"
    assert sim_data["selected_policy_metrics"]["policy_name"] == "Policy B"
    assert len(sim_data["policy_comparison"]) == 3
    for row in sim_data["policy_comparison"]:
        assert abs((row["units_fulfilled"] + row["units_unfulfilled"]) - row["total_demand"]) < 1e-4

