"""View: Demand Forecasting — Demand Intelligence (Page 3).

Analytics workspace with product selector, forecast model selector, large
historical-vs-expected sales line chart, and plain-language summary.
"""

from __future__ import annotations

import html
from typing import Any, Dict, List, Tuple

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.dashboard.components import (
    render_callout,
    render_empty_state,
    render_kpi_grid,
    render_section_header,
)
from src.dashboard.data_loader import (
    get_product_descriptions,
    get_sku_display_name,
    run_live_sku_forecast,
)
from src.dashboard.styles import COLORS, apply_theme

MODEL_LABELS = {
    "Ridge": "Smart Pattern Forecast",
    "MA7": "7-Day Rolling Average",
    "Naive": "Last-Day Carryover",
}

MODEL_PLAIN_EXPLANATIONS = {
    "Ridge": (
        "<strong>Forecast Summary:</strong> Uses recent sales trends and day-of-week buying patterns "
        "to project expected customer demand over the next 7 days."
    ),
    "MA7": (
        "<strong>Forecast Summary:</strong> Uses the trailing 7-day sales average to project steady "
        "expected demand for the upcoming week."
    ),
    "Naive": (
        "<strong>Forecast Summary:</strong> Uses the most recent day's sales volume as the baseline "
        "expectation for the next 7 days."
    ),
}


def _reliability_label(mae: float, daily_mean: float) -> Tuple[str, str]:
    if daily_mean <= 0:
        return ("Low Volume", "default")
    ratio = mae / max(daily_mean, 1.0)
    if ratio <= 0.35:
        return ("High Reliability", "success")
    if ratio <= 0.70:
        return ("Moderate Reliability", "warning")
    return ("Variable Demand", "critical")


def render_forecasting(results: List[Dict[str, Any]]) -> None:
    """Render the Demand Intelligence view."""
    if not results:
        render_empty_state(
            "No Products Available",
            "Open Optimization Settings in the sidebar and click Recalculate Pipeline.",
        )
        return

    desc_map = get_product_descriptions()
    sku_list = [r["sku_id"] for r in results]

    c1, c2, c3 = st.columns([3, 1.8, 1.8])
    with c1:
        selected_sku = st.selectbox(
            "Select Product",
            options=sku_list,
            format_func=lambda s: get_sku_display_name(s, desc_map),
            index=0,
        )
    with c2:
        selected_model = st.selectbox(
            "Forecasting Model",
            options=["Ridge", "MA7", "Naive"],
            format_func=lambda m: MODEL_LABELS.get(m, m),
            index=0,
        )
    with c3:
        history_window_days = st.slider(
            "Historical Period (Days)",
            min_value=30,
            max_value=180,
            value=60,
            step=15,
        )

    with st.spinner(f"Computing 7-day forecast for {selected_sku}..."):
        try:
            history_df, forecast_points, metrics = run_live_sku_forecast(
                sku_id=selected_sku,
                model_name=selected_model,
            )
        except Exception as exc:
            st.error(f"Could not generate demand forecast for {selected_sku}: {exc}")
            return

    rel_label, rel_tone = _reliability_label(metrics["overall_mae"], metrics["daily_mean_forecast"])
    recent_avg = float(history_df.tail(30)["units_sold"].mean()) if not history_df.empty else 0.0

    render_kpi_grid(
        [
            {
                "label": "Forecast Period",
                "value": "Next 7 Days",
                "subtitle": MODEL_LABELS.get(selected_model, selected_model),
                "icon": "calendar",
                "tone": "purple",
            },
            {
                "label": "Recent Daily Sales",
                "value": f"{recent_avg:,.1f}",
                "subtitle": "30-day average units/day",
                "icon": "layers",
                "tone": "default",
            },
            {
                "label": "Expected Next 7 Days",
                "value": f"{metrics['total_7day_forecast']:,.0f}",
                "subtitle": f"{metrics['daily_mean_forecast']:,.1f} expected units/day",
                "icon": "package",
                "tone": "teal",
            },
            {
                "label": "Forecast Reliability",
                "value": rel_label,
                "subtitle": f"Typical daily swing: ±{metrics['overall_mae']:,.1f} units",
                "icon": "check-circle",
                "tone": rel_tone,
            },
        ]
    )

    recent_history = history_df.tail(history_window_days).copy()
    fc_df = pd.DataFrame(forecast_points)
    last_dt = recent_history["sale_date"].iloc[-1]
    last_val = recent_history["units_sold"].iloc[-1]
    fc_dates = [last_dt] + list(fc_df["forecast_date"])
    fc_preds = [last_val] + list(fc_df["predicted_units"])
    fc_lowers = [last_val] + list(fc_df["lower_bound"])
    fc_uppers = [last_val] + list(fc_df["upper_bound"])

    st.markdown('<div class="chart-card">', unsafe_allow_html=True)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=recent_history["sale_date"],
            y=recent_history["units_sold"],
            mode="lines+markers",
            name="Actual Historical Sales",
            line=dict(color=COLORS["accent_primary"], width=2.3),
            marker=dict(size=4, color=COLORS["accent_primary"]),
            hovertemplate="<b>%{x|%b %d, %Y}</b><br>Actual: <b>%{y:,.0f} units</b><extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(x=fc_dates, y=fc_uppers, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip")
    )
    fig.add_trace(
        go.Scatter(
            x=fc_dates,
            y=fc_lowers,
            mode="lines",
            line=dict(width=0),
            fill="tonexty",
            fillcolor="rgba(22, 160, 133, 0.14)",
            name="Expected Range",
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fc_dates,
            y=fc_preds,
            mode="lines+markers",
            name="Expected Future Sales",
            line=dict(color=COLORS["accent_secondary"], width=2.8, dash="dash"),
            marker=dict(size=7, color=COLORS["accent_secondary"]),
            hovertemplate="<b>%{x|%b %d, %Y}</b><br>Expected: <b>%{y:,.1f} units</b><extra></extra>",
        )
    )
    boundary_str = str(last_dt)
    fig.add_vline(x=boundary_str, line_width=1.5, line_dash="dot", line_color=COLORS["neutral"])
    fig.add_annotation(
        x=boundary_str,
        y=1.0,
        yref="paper",
        text="Forecast Start",
        showarrow=False,
        xanchor="left",
        xshift=6,
        font=dict(size=11, color=COLORS["text_secondary"]),
    )

    apply_theme(fig, title=f"Historical vs. Expected Sales — {get_sku_display_name(selected_sku, desc_map)}")
    fig.update_layout(height=410, hovermode="x unified", xaxis=dict(title="Date"), yaxis=dict(title="Units"))
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.markdown("</div>", unsafe_allow_html=True)

    render_callout(MODEL_PLAIN_EXPLANATIONS.get(selected_model, ""), variant="info", icon_name="info")

    render_section_header("Daily Expected Sales Breakdown")
    display_fc = fc_df.copy()
    display_fc.columns = ["Day", "Date", "Expected Sales", "Low Estimate", "High Estimate"]
    st.dataframe(
        display_fc,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Expected Sales": st.column_config.NumberColumn(format="%.1f units"),
            "Low Estimate": st.column_config.NumberColumn(format="%.1f"),
            "High Estimate": st.column_config.NumberColumn(format="%.1f"),
        },
    )

    with st.expander("Technical Details (Model Error & Benchmark Comparison)", expanded=False):
        st.caption(
            f"Model: `{selected_model}` | MAE: `{metrics['overall_mae']:.2f}` | "
            f"RMSE: `{metrics['overall_rmse']:.2f}` | Residual Std: `{metrics['validation_sigma_e']:.2f}`"
        )
        comp_rows = []
        for m_name in ["Ridge", "MA7", "Naive"]:
            try:
                _, _, m_metrics = run_live_sku_forecast(sku_id=selected_sku, model_name=m_name)
                comp_rows.append(
                    {
                        "Model": m_name,
                        "MAE": m_metrics["overall_mae"],
                        "RMSE": m_metrics["overall_rmse"],
                        "Residual Std": m_metrics["validation_sigma_e"],
                        "7-Day Total": m_metrics["total_7day_forecast"],
                    }
                )
            except Exception:
                pass
        if comp_rows:
            st.dataframe(pd.DataFrame(comp_rows), use_container_width=True, hide_index=True)
