"""View: Inventory — Inventory Management (Page 2).

ERP-style inventory catalogue inspired by Reference 4 (dense operational table,
status indicators, search/filters) with a Product Detail View.
"""

from __future__ import annotations

import html
from typing import Any, Dict, List

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.dashboard.components import (
    format_risk_status,
    format_stock_status,
    render_badge,
    render_empty_state,
    render_html,
    render_section_header,
)
from src.dashboard.data_loader import get_product_descriptions, get_sku_sales_history
from src.dashboard.styles import COLORS, apply_theme


def render_inventory(results: List[Dict[str, Any]]) -> None:
    """Render the Inventory Management view."""
    if not results:
        render_empty_state(
            "No Products Found",
            "Open Optimization Settings in the sidebar and click Recalculate Pipeline.",
        )
        return

    desc_map = get_product_descriptions()
    df = pd.DataFrame(results).copy()
    df["product_name"] = df["sku_id"].apply(lambda s: desc_map.get(str(s), f"Product {s}"))
    if "supplier_id" not in df.columns:
        df["supplier_id"] = df["sku_id"].apply(lambda s: f"SUP_{s}")
    if "hist_daily_mean_demand" not in df.columns:
        df["hist_daily_mean_demand"] = df.get("val_mae", 0.0)

    def _compute_status(row: pd.Series) -> str:
        if row["on_hand"] <= 0:
            return "OUT_OF_STOCK"
        if row["should_reorder"]:
            return "REORDER_TRIGGERED"
        if row["on_hand"] <= row["safety_stock"]:
            return "LOW_BUFFER"
        return "SUFFICIENT"

    df["stock_status"] = df.apply(_compute_status, axis=1)
    df["stock_condition"] = df["stock_status"].apply(lambda s: format_stock_status(s)[0])
    df["supplier_label"] = df["supplier_risk_status"].apply(lambda s: format_risk_status(s)[0])

    # ── 1. Search, Filters & Compact Summary ─────────────────────────────────
    f1, f2, f3 = st.columns([2.2, 1.1, 1.1])
    with f1:
        search_q = st.text_input(
            "Search Product or SKU",
            placeholder="Search by product name or SKU...",
        ).strip().lower()
    with f2:
        status_filter = st.selectbox(
            "Stock Condition",
            options=["All Conditions", "Restocking Needed", "Stock Running Low", "Stock Healthy", "Out of Stock"],
            index=0,
        )
    with f3:
        risk_filter = st.selectbox(
            "Supplier Status",
            options=["All Updates", "Confirmed Delay", "Possible Disruption", "Normal Update", "Needs Review"],
            index=0,
        )

    filtered_df = df.copy()
    if search_q:
        filtered_df = filtered_df[
            filtered_df["sku_id"].str.lower().str.contains(search_q)
            | filtered_df["product_name"].str.lower().str.contains(search_q)
        ]
    if status_filter != "All Conditions":
        filtered_df = filtered_df[filtered_df["stock_condition"] == status_filter]
    if risk_filter != "All Updates":
        filtered_df = filtered_df[filtered_df["supplier_label"] == risk_filter]

    if filtered_df.empty:
        render_empty_state(
            "No Matching Products",
            "Try clearing your search or adjusting the stock condition and supplier filters.",
        )
        return

    # ── 2. ERP Catalogue Table ───────────────────────────────────────────────
    display_df = filtered_df[
        [
            "product_name",
            "sku_id",
            "on_hand",
            "hist_daily_mean_demand",
            "supplier_id",
            "effective_lead_time_days",
            "stock_condition",
        ]
    ].copy()
    display_df.columns = [
        "Product",
        "SKU",
        "Available Stock",
        "Average Daily Sales",
        "Supplier",
        "Expected Delivery",
        "Stock Condition",
    ]

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Available Stock": st.column_config.NumberColumn(format="%d units"),
            "Average Daily Sales": st.column_config.NumberColumn(format="%.1f / day"),
            "Expected Delivery": st.column_config.NumberColumn(format="%d days"),
        },
    )

    # ── 3. Product Detail View ───────────────────────────────────────────────
    render_section_header("Product Detail View")

    selected_sku = st.selectbox(
        "Select Product",
        options=filtered_df["sku_id"].tolist(),
        format_func=lambda s: f"{desc_map.get(str(s), f'Product {s}')} ({s})",
        key="inventory_detail_sku_select",
    )
    row = filtered_df[filtered_df["sku_id"] == selected_sku].iloc[0]
    stock_lbl, stock_var = format_stock_status(row["stock_status"])
    risk_lbl, risk_var = format_risk_status(row["supplier_risk_status"])

    det_left, det_right = st.columns([1.05, 1.25], gap="medium")

    with det_left:
        render_html(
            f"""
            <div class="content-card">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:0.5rem; margin-bottom:0.8rem; padding-bottom:0.6rem; border-bottom:1px solid #E5E8EF; flex-wrap:wrap;">
                    <div>
                        <div style="font-size:1.02rem; font-weight:600; color:#18212F;">{html.escape(str(row['product_name']))}</div>
                        <div style="font-size:0.79rem; color:#697586;">SKU {html.escape(str(row['sku_id']))} &middot; Supplier {html.escape(str(row['supplier_id']))}</div>
                    </div>
                    <div>{render_badge(stock_lbl, stock_var)} {render_badge(risk_lbl, risk_var)}</div>
                </div>
                <table class="kv-table">
                    <tr><td>Available Stock</td><td>{row['on_hand']:,.0f} units</td></tr>
                    <tr><td>Incoming Orders</td><td>{row['pipeline']:,.0f} units</td></tr>
                    <tr><td>Average Daily Sales</td><td>{row.get('hist_daily_mean_demand', 0.0):,.1f} / day</td></tr>
                    <tr><td>Expected Daily Demand</td><td>{row.get('forecast_daily_mean', 0.0):,.1f} / day</td></tr>
                    <tr><td>Restock Warning Level</td><td>{row['reorder_point']:,.0f} units</td></tr>
                    <tr><td>Restocking Suggestion</td><td style="color:#5746D8;">{int(row['recommended_order_quantity']):,} units</td></tr>
                    <tr><td>Expected Delivery</td><td>{int(row['effective_lead_time_days'])} days</td></tr>
                </table>
            </div>
            """
        )

    with det_right:
        st.markdown('<div class="chart-card">', unsafe_allow_html=True)
        try:
            sku_hist = get_sku_sales_history(selected_sku).tail(30)
            fig_trend = go.Figure(
                data=[
                    go.Bar(
                        x=sku_hist["sale_date"],
                        y=sku_hist["units_sold"],
                        marker_color=COLORS["accent_primary"],
                        hovertemplate="<b>%{x|%b %d, %Y}</b><br>Sold: <b>%{y:,.0f} units</b><extra></extra>",
                    )
                ]
            )
            apply_theme(fig_trend, title=f"Last 30 Days Sales — {row['sku_id']}")
            fig_trend.update_layout(height=300, showlegend=False, yaxis=dict(title="Units Sold"))
            st.plotly_chart(fig_trend, use_container_width=True, config={"displayModeBar": False})
        except Exception:
            st.info("Recent sales trend unavailable for this product.")
        st.markdown("</div>", unsafe_allow_html=True)
