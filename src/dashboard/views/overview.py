"""View: Overview — Inventory Command Centre (Page 1).

Inspired by Reference 1 (Enterprise ERP Dashboard) and Reference 2 (Analytics & BI):
- Top alert notification banner (when active alerts exist)
- 4 compact KPI cards (Products Tracked, Total Stock Available, Products to Restock, Supplier Issues)
- Main Grid: Left (Historical vs. Expected Sales + Inventory Health) | Right (Supply Chain Health progress bars + Supplier Pie)
- Bottom: Enterprise action table
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.dashboard.components import (
    format_risk_status,
    render_alert_banner,
    render_callout,
    render_empty_state,
    render_health_bars,
    render_kpi_grid,
    render_section_header,
)
from src.dashboard.data_loader import get_aggregate_demand_series, get_product_descriptions
from src.dashboard.styles import COLORS, apply_theme


def render_overview(results: List[Dict[str, Any]], report: Optional[Any] = None) -> None:
    """Render the Inventory Command Centre view."""
    if not results:
        render_empty_state(
            "No Inventory Data Available",
            "Open Optimization Settings in the sidebar and click Recalculate Pipeline.",
        )
        return

    desc_map = get_product_descriptions()
    df = pd.DataFrame(results)
    df["product_name"] = df["sku_id"].apply(lambda s: desc_map.get(str(s), f"Product {s}"))

    total_products = len(df)
    total_stock = int(df["on_hand"].sum())
    to_restock = int(df["should_reorder"].sum())
    supplier_issues = int((df["supplier_risk_status"] != "NORMAL_STATUS").sum())
    active_alerts = int((df["should_reorder"] | (df["supplier_risk_status"] != "NORMAL_STATUS")).sum())

    # ── 1. Top Alert Notification Banner (Reference 1) ───────────────────────
    render_alert_banner(active_alerts, target_page="Supplier Intelligence")

    # ── 2. Four Compact KPI Cards ────────────────────────────────────────────
    render_kpi_grid(
        [
            {
                "label": "Products Tracked",
                "value": f"{total_products:,}",
                "subtitle": "Active catalogue items",
                "icon": "package",
                "tone": "purple",
            },
            {
                "label": "Total Stock Available",
                "value": f"{total_stock:,}",
                "subtitle": "Units currently on hand",
                "icon": "layers",
                "tone": "teal",
            },
            {
                "label": "Products to Restock",
                "value": f"{to_restock:,}",
                "subtitle": "Below restock warning level",
                "icon": "alert-triangle",
                "tone": "critical" if to_restock > 0 else "success",
            },
            {
                "label": "Supplier Issues",
                "value": f"{supplier_issues:,}",
                "subtitle": "Delays or problems reported",
                "icon": "truck",
                "tone": "warning" if supplier_issues > 0 else "success",
            },
        ]
    )

    # ── 3. Main Dashboard Grid ───────────────────────────────────────────────
    col_left, col_right = st.columns([1.45, 1], gap="medium")

    with col_left:
        # Chart 1: Historical vs. Expected Demand
        st.markdown('<div class="chart-card">', unsafe_allow_html=True)
        hist_df, fc_df = get_aggregate_demand_series(results, lookback_days=45)
        fig_sales = go.Figure()
        if not hist_df.empty:
            fig_sales.add_trace(
                go.Scatter(
                    x=hist_df["sale_date"],
                    y=hist_df["units_sold"],
                    mode="lines+markers",
                    name="Historical Sales",
                    line=dict(color=COLORS["accent_primary"], width=2.3),
                    marker=dict(size=4, color=COLORS["accent_primary"]),
                    hovertemplate="<b>%{x|%b %d, %Y}</b><br>Actual: <b>%{y:,.0f} units</b><extra></extra>",
                )
            )
        if not fc_df.empty:
            if not hist_df.empty:
                last_dt = hist_df["sale_date"].iloc[-1]
                last_val = hist_df["units_sold"].iloc[-1]
                fc_x = [last_dt] + list(fc_df["forecast_date"])
                fc_y = [last_val] + list(fc_df["predicted_units"])
                boundary = str(last_dt)
            else:
                fc_x = list(fc_df["forecast_date"])
                fc_y = list(fc_df["predicted_units"])
                boundary = None

            fig_sales.add_trace(
                go.Scatter(
                    x=fc_x,
                    y=fc_y,
                    mode="lines+markers",
                    name="Expected Sales (Next 7 Days)",
                    line=dict(color=COLORS["accent_secondary"], width=2.6, dash="dash"),
                    marker=dict(size=6, color=COLORS["accent_secondary"]),
                    hovertemplate="<b>%{x|%b %d, %Y}</b><br>Expected: <b>%{y:,.1f} units</b><extra></extra>",
                )
            )
            if boundary is not None:
                fig_sales.add_vline(x=boundary, line_width=1.4, line_dash="dot", line_color=COLORS["neutral"])

        apply_theme(fig_sales, title="Historical vs. Expected Daily Sales")
        fig_sales.update_layout(height=290, hovermode="x unified", yaxis=dict(title="Units / Day"))
        st.plotly_chart(fig_sales, use_container_width=True, config={"displayModeBar": False})
        st.markdown("</div>", unsafe_allow_html=True)

        # Chart 2: Inventory Health Distribution (Horizontal Stacked Bar)
        st.markdown('<div class="chart-card">', unsafe_allow_html=True)
        n_restock = int(df["should_reorder"].sum())
        n_low = int(((~df["should_reorder"]) & (df["on_hand"] <= df["safety_stock"])).sum())
        n_healthy = total_products - n_restock - n_low

        fig_bar = go.Figure()
        for name, val, color in [
            ("Stock Healthy", n_healthy, COLORS["success"]),
            ("Running Low", n_low, COLORS["warning"]),
            ("Restocking Needed", n_restock, COLORS["critical"]),
        ]:
            fig_bar.add_trace(
                go.Bar(
                    y=["Stock Health"],
                    x=[val],
                    name=f"{name} ({val})",
                    orientation="h",
                    marker=dict(color=color),
                    text=[f"{val}" if val > 0 else ""],
                    textposition="inside",
                    hovertemplate=f"<b>{name}</b>: {val} products<extra></extra>",
                )
            )
        apply_theme(fig_bar, title="Inventory Health Distribution")
        fig_bar.update_layout(
            barmode="stack",
            height=175,
            margin=dict(l=16, r=16, t=42, b=36),
            xaxis=dict(title="Products", showgrid=False, dtick=1),
            yaxis=dict(showticklabels=False, showgrid=False),
            legend=dict(orientation="h", yanchor="top", y=-0.25, xanchor="center", x=0.5),
        )
        st.plotly_chart(fig_bar, use_container_width=True, config={"displayModeBar": False})
        st.markdown("</div>", unsafe_allow_html=True)

    with col_right:
        # Supply Chain Health Progress Bars (Reference 1 & 2)
        stock_avail_pct = ((total_products - n_restock) / total_products * 100.0) if total_products else 0.0
        sup_rel_pct = ((total_products - supplier_issues) / total_products * 100.0) if total_products else 0.0
        buf_cov_pct = (int((df["on_hand"] > df["safety_stock"]).sum()) / total_products * 100.0) if total_products else 0.0
        no_delay_pct = (int((df["supplier_risk_status"] != "CONFIRMED_DELAY").sum()) / total_products * 100.0) if total_products else 0.0

        render_health_bars(
            "Supply Chain Health",
            [
                {"label": "Stock Availability", "pct": stock_avail_pct, "color": COLORS["accent_primary"]},
                {"label": "Buffer Coverage", "pct": buf_cov_pct, "color": COLORS["success"]},
                {"label": "Supplier Reliability", "pct": sup_rel_pct, "color": COLORS["warning"] if sup_rel_pct < 80 else COLORS["success"]},
                {"label": "On-Schedule Deliveries", "pct": no_delay_pct, "color": COLORS["info"]},
            ],
        )

        # Supplier Message Classification Pie Chart
        st.markdown('<div class="chart-card">', unsafe_allow_html=True)
        risk_labels = [format_risk_status(s)[0] for s in df["supplier_risk_status"]]
        risk_counts = pd.Series(risk_labels).value_counts().reset_index()
        risk_counts.columns = ["Status", "Count"]
        risk_colors = {
            "Confirmed Delay": COLORS["critical"],
            "Possible Disruption": COLORS["warning"],
            "Normal Update": COLORS["success"],
            "Needs Review": COLORS["neutral"],
        }
        fig_pie = go.Figure(
            data=[
                go.Pie(
                    labels=risk_counts["Status"],
                    values=risk_counts["Count"],
                    hole=0.0,
                    marker=dict(
                        colors=[risk_colors.get(s, COLORS["neutral"]) for s in risk_counts["Status"]],
                        line=dict(color="#FFFFFF", width=2),
                    ),
                    textinfo="value+percent",
                    textfont=dict(size=11, color="#FFFFFF"),
                    hovertemplate="<b>%{label}</b><br>Products: <b>%{value}</b> (%{percent})<extra></extra>",
                    sort=False,
                )
            ]
        )
        apply_theme(fig_pie, title="Supplier Message Classification")
        fig_pie.update_layout(
            height=245,
            margin=dict(l=12, r=12, t=42, b=44),
            legend=dict(orientation="h", yanchor="top", y=-0.06, xanchor="center", x=0.5, font=dict(size=10.5)),
        )
        st.plotly_chart(fig_pie, use_container_width=True, config={"displayModeBar": False})
        st.markdown("</div>", unsafe_allow_html=True)

    # ── 4. Bottom Operational Table ──────────────────────────────────────────
    render_section_header("Products Needing Attention")
    attention_df = df[df["should_reorder"] | (df["supplier_risk_status"] != "NORMAL_STATUS")].copy()
    if attention_df.empty:
        render_callout(
            "<strong>All monitored products are in healthy condition.</strong> No immediate restocking or supplier follow-up is required.",
            variant="success",
            icon_name="check-circle",
        )
    else:
        attention_df["Action"] = attention_df["should_reorder"].apply(
            lambda r: "Restocking Needed" if r else "Monitor Supplier"
        )
        attention_df["Supplier Status"] = attention_df["supplier_risk_status"].apply(
            lambda s: format_risk_status(s)[0]
        )
        display_df = attention_df[
            [
                "product_name",
                "sku_id",
                "on_hand",
                "reorder_point",
                "recommended_order_quantity",
                "Supplier Status",
                "Action",
            ]
        ].copy()
        display_df.columns = [
            "Product",
            "SKU",
            "Available Stock",
            "Restock Warning Level",
            "Suggested Order",
            "Supplier Status",
            "Action",
        ]
        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Available Stock": st.column_config.NumberColumn(format="%d units"),
                "Restock Warning Level": st.column_config.NumberColumn(format="%.0f"),
                "Suggested Order": st.column_config.NumberColumn(format="%d units"),
            },
        )
