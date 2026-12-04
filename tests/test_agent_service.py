"""Integration tests for src/agent/service.py and the 6-page dashboard views."""

from __future__ import annotations

import pytest

from src.agent.service import AgentExecutionReport, SupplyChainAgentService
from src.dashboard.views.forecasting import render_forecasting
from src.dashboard.views.inventory import render_inventory
from src.dashboard.views.optimization import render_optimization
from src.dashboard.views.overview import render_overview
from src.dashboard.views.recommendations import render_recommendations
from src.dashboard.views.supplier_risk import render_supplier_risk


def test_agent_service_end_to_end_workflow(tmp_path):
    """Verify SupplyChainAgentService runs end-to-end and returns structured report."""
    service = SupplyChainAgentService(
        db_path=tmp_path / "test_inventory.db",
        results_dir=tmp_path / "results",
    )
    report: AgentExecutionReport = service.run_workflow(
        top_n_skus=2,
        policy_name="Policy C",
        service_level=0.95,
        base_lead_time_days=7,
        force_refresh=True,
    )
    assert report.status == "SUCCESS"
    assert report.skus_processed == 2
    assert len(report.recommendations) == 2
    assert report.errors == []

    first = report.recommendations[0]
    for key in (
        "sku_id",
        "supplier_id",
        "hist_daily_mean_demand",
        "forecast_daily_mean",
        "safety_stock",
        "reorder_point",
        "eoq",
        "recommended_order_quantity",
        "recommendation_priority",
        "alerts",
    ):
        assert key in first

    health = service.get_database_health()
    assert health["exists"] is True
    assert health["products"] >= 2
    assert health["recommendations"] >= 2


def test_agent_service_cached_hit(tmp_path):
    """Verify subsequent calls hit cache without unnecessary recomputation."""
    service = SupplyChainAgentService(
        db_path=tmp_path / "test_inventory.db",
        results_dir=tmp_path / "results",
    )
    service.run_workflow(top_n_skus=2, policy_name="Policy C", force_refresh=True)
    cached_report = service.run_workflow(top_n_skus=2, policy_name="Policy C", force_refresh=False)
    assert cached_report.status == "SUCCESS"
    assert cached_report.stage_statuses.get("forecasting_and_optimization") == "CACHED"


def test_agent_service_analyze_supplier_message(tmp_path):
    service = SupplyChainAgentService(db_path=tmp_path / "test.db")
    sig = service.analyze_supplier_message("Shipment delayed by 4 days due to weather.")
    assert sig.status.value == "CONFIRMED_DELAY"
    assert sig.reported_delay_days == 4
    assert sig.is_synthetic is False


def test_agent_service_handles_missing_data_gracefully(tmp_path):
    service = SupplyChainAgentService(
        raw_data_path=tmp_path / "missing_raw.csv",
        regularized_data_path=tmp_path / "missing_reg.csv",
        db_path=tmp_path / "test.db",
        results_dir=tmp_path / "results",
    )
    report = service.run_workflow(top_n_skus=2, force_refresh=True)
    assert report.status == "FAILED"
    assert len(report.errors) >= 1


def test_all_six_dashboard_views_are_callable():
    assert callable(render_overview)
    assert callable(render_inventory)
    assert callable(render_forecasting)
    assert callable(render_supplier_risk)
    assert callable(render_optimization)
    assert callable(render_recommendations)

