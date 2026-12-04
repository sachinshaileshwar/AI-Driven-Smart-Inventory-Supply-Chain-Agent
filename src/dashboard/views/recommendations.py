"""View: Procurement Recommendations — Restocking Recommendations (Page 6).

Prioritized procurement-workspace layout with advisory notice, prioritized table
(Product, SKU, Supplier, Current Stock, Suggested Quantity, Priority, Reason),
and selected recommendation detail panel.
"""

from __future__ import annotations

import html
from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from src.dashboard.components import (
    format_priority,
    format_risk_status,
    render_badge,
    render_callout,
    render_empty_state,
    render_html,
    render_kpi_grid,
    render_section_header,
)
from src.dashboard.data_loader import get_product_descriptions, get_sku_display_name

PRIORITY_RANK = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "NONE": 3}


def render_recommendations(results: List[Dict[str, Any]]) -> None:
    """Render the Restocking Recommendations view."""
    if not results:
        render_empty_state(
            "No Recommendations Available",
            "Open Optimization Settings in the sidebar and click Recalculate Pipeline.",
        )
        return

    desc_map = get_product_descriptions()
    df = pd.DataFrame(results).copy()
    df["product_name"] = df["sku_id"].apply(lambda s: desc_map.get(str(s), f"Product {s}"))
    if "supplier_id" not in df.columns:
        df["supplier_id"] = df["sku_id"].apply(lambda s: f"SUP_{s}")
    if "recommendation_priority" not in df.columns:
        df["recommendation_priority"] = df["should_reorder"].apply(lambda r: "HIGH" if r else "NONE")

    def _plain_reason(r: pd.Series) -> str:
        risk = r["supplier_risk_status"]
        if r["should_reorder"]:
            if risk == "CONFIRMED_DELAY":
                return "Stock is below warning level and supplier reported a delivery delay"
            if risk == "POTENTIAL_DISRUPTION":
                return "Stock is below warning level and supplier reported a possible disruption"
            return "Available stock has reached the restock warning level"
        if risk != "NORMAL_STATUS":
            return "Stock is sufficient, but monitor supplier delivery status"
        return "Stock is healthy; no order needed"

    df["reason_summary"] = df.apply(_plain_reason, axis=1)
    df["priority_label"] = df["recommendation_priority"].apply(lambda p: format_priority(p)[0])
    df["_priority_rank"] = df["recommendation_priority"].map(lambda p: PRIORITY_RANK.get(str(p), 9))

    f1, f2, f3 = st.columns([2.2, 1.1, 1.1])
    with f1:
        sku_filter = st.multiselect(
            "Filter by Product",
            options=df["sku_id"].tolist(),
            format_func=lambda s: get_sku_display_name(s, desc_map),
            default=[],
            placeholder="All products...",
        )
    with f2:
        action_filter = st.selectbox(
            "Action Needed",
            options=["All Items", "Restocking Needed", "No Order Needed"],
            index=0,
        )
    with f3:
        priority_filter = st.selectbox(
            "Priority",
            options=["All Priorities", "Urgent", "High", "Moderate", "No Action"],
            index=0,
        )

    filtered_df = df.copy()
    if sku_filter:
        filtered_df = filtered_df[filtered_df["sku_id"].isin(sku_filter)]
    if action_filter == "Restocking Needed":
        filtered_df = filtered_df[filtered_df["should_reorder"]]
    elif action_filter == "No Order Needed":
        filtered_df = filtered_df[~filtered_df["should_reorder"]]
    if priority_filter != "All Priorities":
        filtered_df = filtered_df[filtered_df["priority_label"] == priority_filter]

    filtered_df = filtered_df.sort_values(
        by=["_priority_rank", "recommended_order_quantity"],
        ascending=[True, False],
    ).reset_index(drop=True)

    if filtered_df.empty:
        render_empty_state(
            "No Matching Recommendations",
            "Adjust the product, action, or priority filters to view recommendations.",
        )
        return

    total_units = int(filtered_df["recommended_order_quantity"].sum())
    total_cost = float((filtered_df["recommended_order_quantity"] * filtered_df["unit_cost"]).sum())
    n_orders = int(filtered_df["should_reorder"].sum())

    render_kpi_grid(
        [
            {"label": "Products Reviewed", "value": f"{len(filtered_df)}", "subtitle": "In current view", "icon": "package", "tone": "purple"},
            {"label": "Orders Suggested", "value": f"{n_orders}", "subtitle": "Below restock warning level", "icon": "alert-triangle", "tone": "critical" if n_orders > 0 else "success"},
            {"label": "Total Suggested Units", "value": f"{total_units:,}", "subtitle": "Combined order volume", "icon": "layers", "tone": "teal"},
            {"label": "Estimated Order Cost", "value": f"${total_cost:,.2f}", "subtitle": "Based on unit cost", "icon": "check-circle", "tone": "default"},
        ]
    )

    display_df = filtered_df[
        [
            "product_name",
            "sku_id",
            "supplier_id",
            "on_hand",
            "recommended_order_quantity",
            "priority_label",
            "reason_summary",
        ]
    ].copy()
    display_df.columns = [
        "Product",
        "SKU",
        "Supplier",
        "Current Stock",
        "Suggested Quantity",
        "Priority",
        "Reason",
    ]

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Current Stock": st.column_config.NumberColumn(format="%d units"),
            "Suggested Quantity": st.column_config.NumberColumn(format="%d units"),
        },
    )

    render_section_header("Selected Recommendation")
    inspector_sku = st.selectbox(
        "Select Product to Inspect",
        options=filtered_df["sku_id"].tolist(),
        format_func=lambda s: get_sku_display_name(s, desc_map),
        index=0,
    )

    if inspector_sku:
        sel = filtered_df[filtered_df["sku_id"] == inspector_sku].iloc[0]
        prio_lbl, prio_var = format_priority(sel["recommendation_priority"])
        risk_lbl, risk_var = format_risk_status(sel["supplier_risk_status"])

        render_html(
            f"""
            <div class="content-card">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:0.5rem; margin-bottom:0.8rem; padding-bottom:0.6rem; border-bottom:1px solid #E5E8EF; flex-wrap:wrap;">
                    <div>
                        <div style="font-size:1.02rem; font-weight:600; color:#18212F;">{html.escape(str(sel['product_name']))}</div>
                        <div style="font-size:0.79rem; color:#697586;">SKU {html.escape(str(sel['sku_id']))} &middot; Supplier {html.escape(str(sel['supplier_id']))}</div>
                    </div>
                    <div>{render_badge(f"Priority: {prio_lbl}", prio_var)} {render_badge(risk_lbl, risk_var)}</div>
                </div>
                <table class="kv-table">
                    <tr><td>Current Stock</td><td>{sel['on_hand']:,.0f} units</td></tr>
                    <tr><td>Incoming Orders</td><td>{sel['pipeline']:,.0f} units</td></tr>
                    <tr><td>Restock Warning Level</td><td>{sel['reorder_point']:,.0f} units</td></tr>
                    <tr><td>Suggested Quantity</td><td style="color:#5746D8;">{int(sel['recommended_order_quantity']):,} units</td></tr>
                    <tr><td>Expected Delivery Time</td><td>{int(sel['effective_lead_time_days'])} days</td></tr>
                    <tr><td>Reason</td><td>{html.escape(str(sel['reason_summary']))}</td></tr>
                </table>
            </div>
            """
        )
        st.caption("Advisory suggestions only — review before issuing purchase orders.")
        with st.expander("Technical Details (Calculation Breakdown)", expanded=False):
            st.code(sel.get("explanation", "No explanation available."), language="text")
