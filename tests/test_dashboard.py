"""Unit tests for the Streamlit dashboard data loader and utilities.

Validates:
- Product description lookup and display name formatting.
- Interactive message parsing sandbox.
- Live SKU forecasting function returning valid 7-day point vectors and evaluation metrics.
- Pipeline results loading.
"""

from __future__ import annotations
import pytest

from src.dashboard.data_loader import (
    get_product_descriptions,
    get_sku_display_name,
    load_pipeline_results,
    parse_user_message,
    run_live_sku_forecast,
)
from src.supplier_risk.models import RiskStatus


def test_get_product_descriptions() -> None:
    desc_map = get_product_descriptions()
    assert isinstance(desc_map, dict)
    assert len(desc_map) > 0
    # Common test SKU
    assert "85123A" in desc_map


def test_get_sku_display_name() -> None:
    desc_map = {"SKU_1": "TEST ITEM"}
    name = get_sku_display_name("SKU_1", desc_map)
    assert "TEST ITEM" in name
    assert "SKU_1" in name

    unknown_name = get_sku_display_name("SKU_UNKNOWN", desc_map)
    assert unknown_name == "Product SKU_UNKNOWN"


def test_interactive_message_parsing() -> None:
    # Test confirmed delay
    signal_delay = parse_user_message("Shipment is delayed by 3 days.")
    assert signal_delay.status == RiskStatus.CONFIRMED_DELAY
    assert signal_delay.reported_delay_days == 3
    assert signal_delay.is_delay_confirmed is True

    # Test disruption
    signal_disrupt = parse_user_message("Port congestion may affect shipment schedules.")
    assert signal_disrupt.status == RiskStatus.POTENTIAL_DISRUPTION
    assert signal_disrupt.reported_delay_days is None
    assert signal_disrupt.lead_time_variance > 0.0


def test_load_pipeline_results() -> None:
    results = load_pipeline_results(top_n_skus=3, policy_name="Policy C")
    assert len(results) >= 3
    for r in results:
        assert "sku_id" in r
        assert "safety_stock" in r
        assert "reorder_point" in r
        assert "should_reorder" in r


def test_run_live_sku_forecast() -> None:
    # Test on a representative SKU
    history_df, forecast_points, metrics = run_live_sku_forecast("22197", model_name="MA7")
    assert not history_df.empty
    assert len(forecast_points) == 7
    assert "overall_rmse" in metrics
    assert "overall_mae" in metrics
    assert "total_7day_forecast" in metrics
    assert metrics["total_7day_forecast"] >= 0.0


def test_supplier_html_flattening_and_placeholder_filtering() -> None:
    from src.dashboard.components import flatten_html, render_badge
    from src.dashboard.data_loader import load_persisted_supplier_messages
    from src.dashboard.views.supplier_risk import _build_message_dataframe

    # Regression: indented HTML must be flattened so CommonMark never renders raw HTML
    badge = render_badge("Possible Delivery Problem", "warning")
    indented = f"""
        <div class="inbox-card">
            {badge}
        </div>
    """
    flattened = flatten_html(indented)
    for line in flattened.splitlines():
        assert not line.startswith("    "), f"4-space indent found in HTML output: {line!r}"

    # Regression: test-fixture placeholders (SKU_HIGH, SKU_MOD) excluded from inbox
    df = load_persisted_supplier_messages(exclude_test_placeholders=True)
    if not df.empty:
        assert not df["sku_id"].isin(["SKU_HIGH", "SKU_MOD", "SKU_TEST"]).any()

    # Regression: deduplication removes repeated identical messages
    dedup_df = _build_message_dataframe([])
    if not dedup_df.empty:
        dups = dedup_df.duplicated(subset=["supplier_id", "sku_id", "message_text", "risk_status"])
        assert not dups.any()


