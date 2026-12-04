"""View: Policy Performance — Restocking Strategy Comparison (Page 7).

Research-oriented analytics dashboard comparing Policy A, Policy B, and Policy C
using actual chronological simulation outputs.
"""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.dashboard.components import (
    render_empty_state,
    render_html,
    render_kpi_grid,
    render_section_header,
)
from src.dashboard.styles import COLORS, apply_theme

STRATEGY_NAMES = {
    "Policy A": "Policy A — Traditional Restocking",
    "Policy B": "Policy B — Forecast-Based",
    "Policy C": "Policy C — Forecast & Supplier-Aware",
}

STRATEGY_COLORS = {
    "Policy A — Traditional Restocking": COLORS["neutral"],
    "Policy B — Forecast-Based": COLORS["accent_secondary"],
    "Policy C — Forecast & Supplier-Aware": COLORS["accent_primary"],
}


def render_policy_analysis(sim_data: Dict[str, Any]) -> None:
    """Render the Restocking Strategy Comparison view."""
    comp_rows = sim_data.get("policy_comparison", [])
    if not comp_rows:
        render_empty_state(
            "No Strategy Comparison Data Available",
            "Open Optimization Settings in the sidebar and click Recalculate Pipeline.",
        )
        return

    period = sim_data.get("simulation_period", {})
    start_dt = period.get("start_date", "N/A")
    end_dt = period.get("end_date", "N/A")
    sim_days = period.get("simulation_days", 0)
    selected_policy = sim_data.get("selected_policy", "Policy C")

    comp_df = pd.DataFrame(comp_rows).copy()
    comp_df["strategy_name"] = comp_df["policy_name"].map(lambda p: STRATEGY_NAMES.get(p, p))
    sel = sim_data.get("selected_policy_metrics") or comp_rows[-1]

    render_kpi_grid(
        [
            {"label": f"Demand Fulfilled ({selected_policy})", "value": f"{sel['fill_rate'] * 100:.2f}%", "subtitle": f"{sel['units_fulfilled']:,.0f} of {sel['total_demand']:,.0f} units", "icon": "check-circle", "tone": "success"},
            {"label": "Unfulfilled Demand", "value": f"{sel['units_unfulfilled']:,.0f}", "subtitle": f"{int(sel['stockout_days'])} stockout days", "icon": "alert-triangle", "tone": "critical"},
            {"label": "Average Inventory", "value": f"{sel['average_inventory']:,.0f}", "subtitle": f"{start_dt} → {end_dt} ({sim_days}d)", "icon": "layers", "tone": "teal"},
            {"label": "Total Cost", "value": f"${sel['total_inventory_cost']:,.2f}", "subtitle": f"{int(sel['number_of_purchase_orders'])} purchase orders", "icon": "package", "tone": "purple"},
        ]
    )

    strategies = comp_df["strategy_name"].tolist()
    bar_colors = [STRATEGY_COLORS.get(s, COLORS["accent_primary"]) for s in strategies]

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        st.markdown('<div class="chart-card">', unsafe_allow_html=True)
        fig_fill = go.Figure(
            data=[
                go.Bar(
                    x=strategies,
                    y=[v * 100 for v in comp_df["fill_rate"]],
                    marker_color=bar_colors,
                    text=[f"{v * 100:.2f}%" for v in comp_df["fill_rate"]],
                    textposition="outside",
                    hovertemplate="<b>%{x}</b><br>Demand Fulfilled: <b>%{y:.2f}%</b><extra></extra>",
                )
            ]
        )
        apply_theme(fig_fill, title="Demand Fulfilled (%)")
        fig_fill.update_layout(height=320, showlegend=False, yaxis=dict(range=[0, 108], title="Fulfilled (%)"))
        st.plotly_chart(fig_fill, use_container_width=True, config={"displayModeBar": False})
        st.markdown("</div>", unsafe_allow_html=True)

    with c2:
        st.markdown('<div class="chart-card">', unsafe_allow_html=True)
        fig_cost = go.Figure()
        fig_cost.add_trace(go.Bar(x=strategies, y=comp_df["total_holding_cost"], name="Holding Cost", marker_color=COLORS["accent_primary"]))
        fig_cost.add_trace(go.Bar(x=strategies, y=comp_df["ordering_cost"], name="Ordering Cost", marker_color=COLORS["accent_secondary"]))
        fig_cost.add_trace(go.Bar(x=strategies, y=comp_df["stockout_cost"], name="Stockout Cost", marker_color=COLORS["critical"]))
        apply_theme(fig_cost, title="Stacked Cost Comparison ($)")
        fig_cost.update_layout(height=320, barmode="stack", yaxis=dict(title="Cost ($)"))
        st.plotly_chart(fig_cost, use_container_width=True, config={"displayModeBar": False})
        st.markdown("</div>", unsafe_allow_html=True)

    c3, c4 = st.columns(2, gap="medium")
    with c3:
        st.markdown('<div class="chart-card">', unsafe_allow_html=True)
        fig_unmet = go.Figure(
            data=[
                go.Bar(
                    x=strategies,
                    y=comp_df["units_unfulfilled"],
                    marker_color=COLORS["critical"],
                    text=[f"{v:,.0f}" for v in comp_df["units_unfulfilled"]],
                    textposition="outside",
                    hovertemplate="<b>%{x}</b><br>Unfulfilled: <b>%{y:,.0f} units</b><extra></extra>",
                )
            ]
        )
        apply_theme(fig_unmet, title="Unfulfilled Demand (Units)")
        max_u = float(comp_df["units_unfulfilled"].max()) * 1.18 if not comp_df.empty else 100.0
        fig_unmet.update_layout(height=305, showlegend=False, yaxis=dict(range=[0, max(max_u, 10.0)], title="Units"))
        st.plotly_chart(fig_unmet, use_container_width=True, config={"displayModeBar": False})
        st.markdown("</div>", unsafe_allow_html=True)

    with c4:
        st.markdown('<div class="chart-card">', unsafe_allow_html=True)
        fig_avg = go.Figure(
            data=[
                go.Bar(
                    x=strategies,
                    y=comp_df["average_inventory"],
                    marker_color=bar_colors,
                    text=[f"{v:,.0f}" for v in comp_df["average_inventory"]],
                    textposition="outside",
                    hovertemplate="<b>%{x}</b><br>Avg Inventory: <b>%{y:,.0f} units</b><extra></extra>",
                )
            ]
        )
        apply_theme(fig_avg, title="Average Inventory Held (Units)")
        max_i = float(comp_df["average_inventory"].max()) * 1.18 if not comp_df.empty else 100.0
        fig_avg.update_layout(height=305, showlegend=False, yaxis=dict(range=[0, max(max_i, 10.0)], title="Units"))
        st.plotly_chart(fig_avg, use_container_width=True, config={"displayModeBar": False})
        st.markdown("</div>", unsafe_allow_html=True)

    render_section_header("Policy Comparison Table")
    table_df = comp_df[
        [
            "strategy_name",
            "total_demand",
            "units_fulfilled",
            "units_unfulfilled",
            "stockout_days",
            "fill_rate",
            "average_inventory",
            "total_inventory_cost",
            "number_of_purchase_orders",
            "average_replenishment_lead_time",
        ]
    ].copy()
    table_df["fill_rate"] = table_df["fill_rate"] * 100.0
    table_df.columns = [
        "Strategy",
        "Total Demand",
        "Demand Fulfilled",
        "Unfulfilled Demand",
        "Stockout Days",
        "Fill Rate",
        "Average Inventory",
        "Total Cost",
        "Purchase Orders",
        "Avg Lead Time",
    ]
    st.dataframe(
        table_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Total Demand": st.column_config.NumberColumn(format="%,.0f"),
            "Demand Fulfilled": st.column_config.NumberColumn(format="%,.0f"),
            "Unfulfilled Demand": st.column_config.NumberColumn(format="%,.0f"),
            "Stockout Days": st.column_config.NumberColumn(format="%d"),
            "Fill Rate": st.column_config.NumberColumn(format="%.2f%%"),
            "Average Inventory": st.column_config.NumberColumn(format="%,.0f"),
            "Total Cost": st.column_config.NumberColumn(format="$%,.2f"),
            "Purchase Orders": st.column_config.NumberColumn(format="%d"),
            "Avg Lead Time": st.column_config.NumberColumn(format="%.1f days"),
        },
    )

    render_html(
        """
        <div class="content-card">
            <div style="font-size:0.95rem; font-weight:600; color:#18212F; margin-bottom:0.5rem;">Results Summary</div>
            <div style="font-size:0.86rem; color:#18212F; line-height:1.58;">
                <p style="margin-bottom:0.4rem;"><strong>Policy A — Traditional Restocking:</strong> Reorders from static historical averages assuming constant lead times.</p>
                <p style="margin-bottom:0.4rem;"><strong>Policy B — Forecast-Based Restocking:</strong> Adapts reorder levels using 7-day demand forecasts while keeping nominal lead times.</p>
                <p style="margin-bottom:0;"><strong>Policy C — Forecast &amp; Supplier-Aware Restocking:</strong> Combines 7-day forecasts with supplier delay and disruption notices to expand safety buffers when delivery risk is detected.</p>
            </div>
        </div>
        """
    )

    with st.expander("Technical Details (Product-Level Breakdown & Cost Assumptions)", expanded=False):
        cfg = sim_data.get("config", {})
        st.caption(
            f"Test Window: {start_dt} to {end_dt} ({sim_days} days) | "
            f"Holding Rate: {float(cfg.get('annual_holding_rate', 0.20))*100:.0f}%/yr | "
            f"Order Cost: ${float(cfg.get('order_fixed_cost', 50.0)):,.2f} | "
            f"Stockout Penalty: {float(cfg.get('stockout_penalty_multiplier', 2.0)):.1f}x unit cost | "
            f"Seed: {cfg.get('random_seed', 42)}"
        )
        sku_rows = sim_data.get("sku_level_performance", [])
        if sku_rows:
            st.dataframe(pd.DataFrame(sku_rows), use_container_width=True, hide_index=True)
