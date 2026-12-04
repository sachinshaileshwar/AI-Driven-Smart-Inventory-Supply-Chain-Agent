"""View: Inventory Optimization — Smart Restocking (Page 5).

Operational decision-making layout with visual stock-level indicators,
plain-language recommendation panel, and collapsed Technical Details.
"""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.dashboard.components import (
    format_risk_status,
    render_badge,
    render_callout,
    render_empty_state,
    render_html,
)
from src.dashboard.data_loader import get_product_descriptions, get_sku_display_name
from src.dashboard.styles import COLORS, apply_theme


def render_optimization(results: List[Dict[str, Any]]) -> None:
    """Render the Smart Restocking view."""
    if not results:
        render_empty_state(
            "No Restocking Data Available",
            "Open Optimization Settings in the sidebar and click Recalculate Pipeline.",
        )
        return

    desc_map = get_product_descriptions()
    df = pd.DataFrame(results)
    df["product_name"] = df["sku_id"].apply(lambda s: desc_map.get(str(s), f"Product {s}"))

    selected_sku = st.selectbox(
        "Select Product",
        options=df["sku_id"].tolist(),
        format_func=lambda s: get_sku_display_name(s, desc_map),
        index=0,
        key="optimization_sku_select",
    )

    row = df[df["sku_id"] == selected_sku].iloc[0]
    order_qty = int(row["recommended_order_quantity"])
    eff_lt = int(row["effective_lead_time_days"])
    base_lt = int(row.get("base_lead_time_days", eff_lt))
    risk_status = row["supplier_risk_status"]
    risk_lbl, risk_var = format_risk_status(risk_status)

    messages = []
    if row["should_reorder"]:
        messages.append(
            f"<strong>Restocking is recommended.</strong> Available stock ({row['inventory_position']:,.0f} units) "
            f"is at or below the restock warning level ({row['reorder_point']:,.0f} units). "
            f"Suggested order size: <strong>{order_qty:,} units</strong>."
        )
        banner_variant = "warning"
    else:
        messages.append(
            f"<strong>Stock looks healthy.</strong> Available stock ({row['inventory_position']:,.0f} units) "
            f"is above the restock warning level ({row['reorder_point']:,.0f} units)."
        )
        banner_variant = "success"

    if risk_status == "CONFIRMED_DELAY":
        messages.append(
            f"<strong>Supplier delivery issue detected:</strong> Expected delivery time has increased to "
            f"<strong>{eff_lt} days</strong> (normally {base_lt} days). Additional stock protection is recommended."
        )
        banner_variant = "critical"
    elif risk_status == "POTENTIAL_DISRUPTION":
        messages.append(
            "<strong>Supplier delivery issue detected:</strong> Supplier reported a possible delivery problem. "
            "Additional stock protection is recommended."
        )
        if banner_variant == "success":
            banner_variant = "warning"

    render_callout("<br>".join(messages), variant=banner_variant, icon_name="info")

    left_col, right_col = st.columns([1.35, 1], gap="medium")

    with left_col:
        st.markdown('<div class="chart-card">', unsafe_allow_html=True)
        labels = ["Current Stock", "Extra Safety Buffer", "Restock Warning Level", "Suggested Order Size"]
        values = [row["on_hand"], row["safety_stock"], row["reorder_point"], row["eoq"]]
        bar_colors = [
            COLORS["accent_primary"],
            COLORS["warning"],
            COLORS["critical"],
            COLORS["accent_secondary"],
        ]

        fig = go.Figure(
            data=[
                go.Bar(
                    y=labels,
                    x=values,
                    orientation="h",
                    marker=dict(color=bar_colors),
                    text=[f"{v:,.0f} units" for v in values],
                    textposition="outside",
                    hovertemplate="<b>%{y}</b>: %{x:,.0f} units<extra></extra>",
                )
            ]
        )
        apply_theme(fig, title=f"Stock Level Indicators — {selected_sku}")
        max_x = max(values) * 1.25 if values and max(values) > 0 else 100
        fig.update_layout(
            height=330,
            showlegend=False,
            xaxis=dict(title="Units", range=[0, max_x]),
            yaxis=dict(autorange="reversed"),
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.markdown("</div>", unsafe_allow_html=True)

    with right_col:
        render_html(
            f"""
            <div class="content-card">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.75rem; padding-bottom:0.6rem; border-bottom:1px solid #E5E8EF;">
                    <span style="font-size:0.96rem; font-weight:600; color:#18212F;">Restocking Summary</span>
                    {render_badge(risk_lbl, risk_var)}
                </div>
                <table class="kv-table">
                    <tr><td>Current Stock</td><td>{row['on_hand']:,.0f} units</td></tr>
                    <tr><td>Incoming Orders</td><td>{row['pipeline']:,.0f} units</td></tr>
                    <tr><td>Extra Safety Buffer</td><td>{row['safety_stock']:,.0f} units</td></tr>
                    <tr><td>Restock Warning Level</td><td>{row['reorder_point']:,.0f} units</td></tr>
                    <tr><td>Suggested Order Size</td><td style="color:#5746D8;">{order_qty:,} units</td></tr>
                    <tr><td>Expected Delivery Time</td><td>{eff_lt} days</td></tr>
                    <tr><td>Average Daily Sales</td><td>{row.get('hist_daily_mean_demand', 0.0):,.1f} / day</td></tr>
                    <tr><td>Expected Daily Sales</td><td>{row.get('forecast_daily_mean', 0.0):,.1f} / day</td></tr>
                </table>
            </div>
            """
        )

    with st.expander("Technical Details (Formulas & Parameters)", expanded=False):
        st.code(row.get("explanation", "No technical breakdown available."), language="text")
