"""Main Streamlit application entry point for Smart Inventory Agent.

Reference-Based Enterprise ERP & Supply Chain Control Centre:
  MAIN:
    - Overview (Inventory Command Centre)
    - Inventory (Inventory Management)
    - Demand Forecasting (Demand Intelligence)
    - Supplier Intelligence (Supplier Control Centre)
    - Inventory Optimization (Smart Restocking)
    - Procurement Recommendations (Restocking Recommendations)
  ANALYTICS:
    - Policy Performance (Restocking Strategy Comparison)
"""

from __future__ import annotations

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import streamlit as st

from src.dashboard.components import ICONS, render_html, render_top_nav
from src.dashboard.data_loader import (
    get_product_descriptions,
    load_agent_report,
    load_simulation_comparison,
)
from src.dashboard.styles import CUSTOM_CSS
from src.dashboard.views.forecasting import render_forecasting
from src.dashboard.views.inventory import render_inventory
from src.dashboard.views.optimization import render_optimization
from src.dashboard.views.overview import render_overview
from src.dashboard.views.policy_analysis import render_policy_analysis
from src.dashboard.views.recommendations import render_recommendations
from src.dashboard.views.supplier_risk import render_supplier_risk

MAIN_NAV = [
    ("Overview", "Overview"),
    ("Inventory", "Inventory"),
    ("Demand Forecasting", "Demand Forecasting"),
    ("Supplier Intelligence", "Supplier Intelligence"),
    ("Inventory Optimization", "Inventory Optimization"),
    ("Procurement Recommendations", "Procurement Recommendations"),
]

ANALYTICS_NAV = [
    ("Policy Performance", "Policy Performance"),
]

PAGE_META = {
    "Overview": ("Inventory Command Centre", "Monitor stock health, expected sales, and supplier delivery issues."),
    "Inventory": ("Inventory Management", "Searchable product catalogue with stock availability and supplier delivery times."),
    "Demand Forecasting": ("Demand Intelligence", "Compare historical sales with 7-day expected customer demand."),
    "Supplier Intelligence": ("Supplier Control Centre", "Review supplier updates, delivery delays, and priority alerts."),
    "Inventory Optimization": ("Smart Restocking", "Visual stock-level indicators and plain-language restocking guidance."),
    "Procurement Recommendations": ("Restocking Recommendations", "Prioritized advisory order list based on stock, sales, and supplier updates."),
    "Policy Performance": ("Restocking Strategy Comparison", "Compare Traditional, Forecast-Based, and Forecast & Supplier-Aware strategies."),
}

POLICY_LABELS = {
    "Policy C": "Forecast + Supplier-Aware",
    "Policy B": "Forecast-Based",
    "Policy A": "Traditional Fixed-Level",
}


def main() -> None:
    st.set_page_config(
        page_title="Smart Inventory Agent | Enterprise ERP",
        page_icon="📦",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

    if "active_page" not in st.session_state:
        st.session_state["active_page"] = "Overview"
    if "force_sync_once" not in st.session_state:
        st.session_state["force_sync_once"] = False

    # ── 1. Left Sidebar (Reference 1 ERP Structure) ──────────────────────────
    with st.sidebar:
        render_html(
            f"""
            <div class="sidebar-brand">
                <div class="sidebar-logo">{ICONS['cube']}</div>
                <div>
                    <div class="sidebar-brand-title">Smart Inventory Agent</div>
                    <div class="sidebar-brand-sub">AI-Powered Inventory &amp; Supply Chain Intelligence</div>
                </div>
            </div>
            <div class="sidebar-section-label">Main</div>
            """
        )

        for page_key, page_label in MAIN_NAV:
            is_active = st.session_state["active_page"] == page_key
            if st.button(
                page_label,
                key=f"nav_{page_key}",
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                if st.session_state["active_page"] != page_key:
                    st.session_state["active_page"] = page_key
                    st.rerun()

        render_html('<div class="sidebar-section-label" style="margin-top:0.8rem;">Analytics</div>')
        for page_key, page_label in ANALYTICS_NAV:
            is_active = st.session_state["active_page"] == page_key
            if st.button(
                page_label,
                key=f"nav_{page_key}",
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                if st.session_state["active_page"] != page_key:
                    st.session_state["active_page"] = page_key
                    st.rerun()

        st.markdown(
            "<hr style='margin: 0.9rem 0 0.75rem 0; border: none; border-top: 1px solid #E5E8EF;'>",
            unsafe_allow_html=True,
        )

        with st.expander("Optimization Settings", expanded=False):
            policy_choice = st.selectbox(
                "Restocking Strategy",
                options=["Policy C", "Policy B", "Policy A"],
                format_func=lambda p: POLICY_LABELS.get(p, p),
                index=0,
            )
            top_n_choice = st.slider(
                "Products Tracked",
                min_value=3,
                max_value=15,
                value=5,
                step=1,
            )
            service_level_choice = st.selectbox(
                "Target Stock Availability",
                options=[0.95, 0.90, 0.99],
                format_func=lambda z: f"{int(z * 100)}% Availability",
                index=0,
            )
            base_lead_time_choice = st.number_input(
                "Typical Delivery Time (Days)",
                min_value=1,
                max_value=30,
                value=7,
                step=1,
            )

            st.markdown('<div class="refresh-btn-wrap">', unsafe_allow_html=True)
            recalculate_btn = st.button(
                "Recalculate Pipeline",
                key="recalculate_pipeline_btn",
                use_container_width=True,
            )
            st.markdown("</div>", unsafe_allow_html=True)

        render_html(
            f"""
            <div style="margin-top:0.55rem; padding:0.55rem 0.7rem; background:#F5F6F8;
                        border:1px solid #E5E8EF; border-radius:8px; font-size:0.73rem; color:#697586; line-height:1.45;">
                <div style="font-weight:600; color:#18212F; margin-bottom:0.1rem;">Active Configuration</div>
                {POLICY_LABELS.get(policy_choice, policy_choice)} &middot; {top_n_choice} SKUs &middot; {int(service_level_choice * 100)}% &middot; {base_lead_time_choice}d
            </div>
            """
        )

    # ── 2. Load Backend Data ─────────────────────────────────────────────────
    do_refresh = bool(recalculate_btn or st.session_state.pop("force_sync_once", False))
    with st.spinner("Synchronizing inventory, forecasts, and supplier intelligence..."):
        try:
            report = load_agent_report(
                top_n_skus=top_n_choice,
                policy_name=policy_choice,
                service_level=service_level_choice,
                base_lead_time=base_lead_time_choice,
                force_refresh=do_refresh,
            )
            if report.status == "FAILED":
                st.error(f"Backend execution failed: {'; '.join(report.errors)}")
                return
            for w in report.warnings:
                st.warning(w)
            if do_refresh:
                st.toast(f"Synchronized {report.skus_processed} products ({report.duration_seconds:.2f}s).", icon="✅")
            results = report.recommendations
        except Exception as exc:
            st.error(f"Failed to load backend data: {exc}")
            return

    # ── 3. Top Navigation Bar (Consistent Across All 7 Pages) ────────────────
    active_page = st.session_state["active_page"]
    page_title, page_sub = PAGE_META.get(active_page, (active_page, ""))

    alert_count = sum(
        1 for r in results
        if r.get("should_reorder") or r.get("supplier_risk_status") != "NORMAL_STATUS"
    )
    desc_map = get_product_descriptions()
    export_df = pd.DataFrame(results) if results else pd.DataFrame()
    if not export_df.empty and "sku_id" in export_df.columns:
        export_df.insert(1, "product_name", export_df["sku_id"].apply(lambda s: desc_map.get(str(s), f"Product {s}")))

    sync_clicked = render_top_nav(
        page_title=page_title,
        page_subtitle=page_sub,
        alert_count=alert_count,
        export_df=export_df,
        export_filename=f"{active_page.lower().replace(' ', '_')}.csv",
    )
    if sync_clicked:
        st.session_state["force_sync_once"] = True
        st.rerun()

    # ── 4. Route to Active Workspace ─────────────────────────────────────────
    if active_page == "Overview":
        render_overview(results, report=report)
    elif active_page == "Inventory":
        render_inventory(results)
    elif active_page == "Demand Forecasting":
        render_forecasting(results)
    elif active_page == "Supplier Intelligence":
        render_supplier_risk(results)
    elif active_page == "Inventory Optimization":
        render_optimization(results)
    elif active_page == "Procurement Recommendations":
        render_recommendations(results)
    elif active_page == "Policy Performance":
        with st.spinner("Loading strategy comparison..."):
            sim_data = load_simulation_comparison(
                top_n_skus=top_n_choice,
                selected_policy=policy_choice,
                service_level=service_level_choice,
                base_lead_time=base_lead_time_choice,
                save_artifacts=do_refresh,
                force_refresh=do_refresh,
            )
        render_policy_analysis(sim_data)


if __name__ == "__main__":
    main()
