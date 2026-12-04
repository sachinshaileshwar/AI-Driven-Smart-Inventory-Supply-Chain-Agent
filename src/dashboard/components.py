"""Reusable Enterprise ERP UI components for Smart Inventory Agent.

Provides:
- Safe zero-indent HTML rendering (flatten_html / render_html)
- Top navigation bar (render_top_nav)
- Alert notification banner (render_alert_banner)
- 4-card KPI grid (render_kpi_grid)
- Supply-chain health horizontal progress bars (render_health_bars)
- Status badges, callouts, section headers, and empty states
"""

from __future__ import annotations

from datetime import datetime
import html
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

ICONS = {
    "cube": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>'
        '<polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/></svg>'
    ),
    "package": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M16.5 9.4 7.55 4.24"/><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>'
        '<polyline points="3.29 7 12 12 20.71 7"/><line x1="12" y1="22" x2="12" y2="12"/></svg>'
    ),
    "layers": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/>'
        '<polyline points="2 12 12 17 22 12"/></svg>'
    ),
    "alert-triangle": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/>'
        '<path d="M12 9v4"/><path d="M12 17h.01"/></svg>'
    ),
    "check-circle": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>'
    ),
    "calendar": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect width="18" height="18" x="3" y="4" rx="2" ry="2"/><line x1="16" x2="16" y1="2" y2="6"/>'
        '<line x1="8" x2="8" y1="2" y2="6"/><line x1="3" x2="21" y1="10" y2="10"/></svg>'
    ),
    "info": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg>'
    ),
    "shield": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/></svg>'
    ),
    "truck": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/>'
        '<path d="M15 18H9"/><path d="M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14"/>'
        '<circle cx="17" cy="18" r="2"/><circle cx="7" cy="18" r="2"/></svg>'
    ),
}

TONE_PALETTE = {
    "purple": ("#5746D8", "#F3F1FD", "#5746D8"),
    "teal": ("#16A085", "#EAF7F4", "#16A085"),
    "success": ("#199B70", "#EAF7F2", "#199B70"),
    "warning": ("#E5A13B", "#FEF7EA", "#A66E17"),
    "critical": ("#DC4C4C", "#FDF2F2", "#DC4C4C"),
    "default": ("#18212F", "#F5F6F8", "#697586"),
}


def flatten_html(markup: str) -> str:
    """Strip leading indentation on every line so CommonMark never renders HTML as code."""
    return "\n".join(line.lstrip() for line in markup.splitlines() if line.strip())


def render_html(markup: str) -> None:
    """Safely render trusted HTML markup via st.markdown without indentation bugs."""
    st.markdown(flatten_html(markup), unsafe_allow_html=True)


def format_risk_status(status: str) -> Tuple[str, str]:
    """Return (Business Label, badge variant) for a supplier risk status."""
    mapping = {
        "CONFIRMED_DELAY": ("Confirmed Delay", "critical"),
        "POTENTIAL_DISRUPTION": ("Possible Disruption", "warning"),
        "NORMAL_STATUS": ("Normal Update", "success"),
        "UNCLASSIFIED": ("Needs Review", "neutral"),
    }
    return mapping.get(str(status), (str(status).replace("_", " ").title(), "neutral"))


def format_stock_status(status: str) -> Tuple[str, str]:
    """Return (Business Label, badge variant) for an inventory stock condition."""
    mapping = {
        "OUT_OF_STOCK": ("Out of Stock", "critical"),
        "REORDER_TRIGGERED": ("Restocking Needed", "critical"),
        "LOW_BUFFER": ("Stock Running Low", "warning"),
        "SUFFICIENT": ("Stock Healthy", "success"),
    }
    return mapping.get(str(status), (str(status).replace("_", " ").title(), "neutral"))


def format_priority(priority: str) -> Tuple[str, str]:
    """Return (Business Label, badge variant) for restocking suggestion priority."""
    mapping = {
        "CRITICAL": ("Urgent", "critical"),
        "HIGH": ("High", "warning"),
        "MEDIUM": ("Moderate", "purple"),
        "NONE": ("No Action", "neutral"),
    }
    return mapping.get(str(priority), (str(priority).title(), "neutral"))


def render_badge(label: str, variant: str = "neutral") -> str:
    """Return single-line HTML string for a pill status badge."""
    return f'<span class="badge badge-{variant}">{html.escape(label)}</span>'


def render_top_nav(
    *,
    page_title: str,
    page_subtitle: str,
    alert_count: int,
    export_df: Optional[pd.DataFrame] = None,
    export_filename: str = "smart_inventory_export.csv",
) -> bool:
    """Render a compact, vertically aligned ERP top navigation bar.

    Returns True if the user clicked Sync.
    """
    today_str = datetime.now().strftime("%b %d, %Y")
    alert_cls = "top-pill top-pill-alert" if alert_count > 0 else "top-pill"
    alert_text = f"{alert_count} Alerts" if alert_count != 1 else "1 Alert"

    with st.container(border=True):
        c_title, c_pills, c_sync, c_export = st.columns(
            [2.4, 1.75, 0.72, 0.88], vertical_alignment="center", gap="small"
        )
        with c_title:
            render_html(
                f'<div class="erp-topbar-title">{html.escape(page_title)}</div>'
            )
        with c_pills:
            render_html(
                f'<div class="erp-topbar-pills">'
                f'<span class="top-pill">{ICONS["calendar"]} <span>{today_str}</span></span>'
                f'<span class="{alert_cls}">{ICONS["alert-triangle"]} <span>{alert_text}</span></span>'
                f'</div>'
            )
        with c_sync:
            sync_clicked = st.button(
                "Sync",
                key=f"top_sync_{page_title}",
                type="secondary",
                use_container_width=True,
            )
        with c_export:
            st.markdown('<div class="export-btn-wrap">', unsafe_allow_html=True)
            if export_df is not None and not export_df.empty:
                st.download_button(
                    label="Export",
                    data=export_df.to_csv(index=False).encode("utf-8"),
                    file_name=export_filename,
                    mime="text/csv",
                    key=f"top_export_{page_title}",
                    use_container_width=True,
                )
            else:
                st.button(
                    "Export",
                    key=f"top_export_disabled_{page_title}",
                    type="secondary",
                    disabled=True,
                    use_container_width=True,
                )
            st.markdown("</div>", unsafe_allow_html=True)

    return sync_clicked


def render_alert_banner(alert_count: int, target_page: str = "Supplier Intelligence") -> None:
    """Render Reference-1-inspired alert banner with vertically centered action."""
    if alert_count <= 0:
        return
    c1, c2 = st.columns([4.6, 1.0], vertical_alignment="center", gap="small")
    with c1:
        render_html(
            f'<div class="erp-alert-banner">'
            f'<span style="color:#5746D8;">{ICONS["alert-triangle"]}</span>'
            f'<span><strong>{alert_count} active alerts</strong> &middot; Low-stock items or supplier delivery updates need review.</span>'
            f'</div>'
        )
    with c2:
        if st.button("View Alerts →", key="banner_view_alerts", type="secondary", use_container_width=True):
            st.session_state["active_page"] = target_page
            st.rerun()


def render_kpi_grid(cards: List[Dict[str, str]]) -> None:
    """Render a 4-column enterprise KPI strip."""
    items_html = []
    for idx, c in enumerate(cards):
        val_color, icon_bg, icon_fg = TONE_PALETTE.get(c.get("tone", "default"), TONE_PALETTE["default"])
        svg = ICONS.get(c.get("icon", "package"), ICONS["package"])
        items_html.append(
            f'<div class="kpi-card" style="animation-delay:{idx * 35}ms;">'
            f'<div class="kpi-card-top">'
            f'<span class="kpi-label">{html.escape(c["label"])}</span>'
            f'<span class="kpi-icon" style="background:{icon_bg}; color:{icon_fg};">{svg}</span>'
            f'</div>'
            f'<div class="kpi-value" style="color:{val_color};">{html.escape(str(c["value"]))}</div>'
            f'<div class="kpi-sub">{html.escape(c.get("subtitle", ""))}</div>'
            f'</div>'
        )
    render_html(f'<div class="kpi-grid-4">{"".join(items_html)}</div>')


def render_health_bars(title: str, rows: List[Dict[str, Any]]) -> None:
    """Render Reference 1 & 2 Supply Chain Health horizontal progress bars."""
    rows_html = []
    for r in rows:
        pct = max(0, min(100, int(round(float(r["pct"])))))
        color = r.get("color", "#5746D8")
        rows_html.append(
            f'<div class="health-row">'
            f'<div class="health-row-head">'
            f'<span>{html.escape(r["label"])}</span>'
            f'<span style="font-weight:600; color:#18212F;">{pct}%</span>'
            f'</div>'
            f'<div class="health-track"><div class="health-fill" style="width:{pct}%; background:{color};"></div></div>'
            f'</div>'
        )
    render_html(
        f"""
        <div class="content-card">
            <div style="font-size:0.95rem; font-weight:600; color:#18212F; margin-bottom:0.85rem;">{html.escape(title)}</div>
            {"".join(rows_html)}
        </div>
        """
    )


def render_page_header(title: str, subtitle: str, meta_pills: Optional[list[str]] = None) -> None:
    """Compatibility wrapper for sub-headers."""
    render_section_header(title, subtitle)


def render_section_header(title: str, subtitle: Optional[str] = None) -> None:
    """Render a section heading and optional subtitle."""
    sub_html = f'<p class="section-subtitle">{html.escape(subtitle)}</p>' if subtitle else ""
    render_html(f'<h2 class="section-title">{html.escape(title)}</h2>{sub_html}')


def render_callout(message_html: str, variant: str = "info", icon_name: str = "info") -> None:
    """Render a clean inline callout banner."""
    svg_icon = ICONS.get(icon_name, ICONS["info"])
    render_html(
        f"""
        <div class="callout-banner callout-{variant}">
            <span style="flex-shrink:0; margin-top:2px;">{svg_icon}</span>
            <div>{message_html}</div>
        </div>
        """
    )


def render_empty_state(title: str, message: str) -> None:
    """Render a graceful empty-state card."""
    render_html(
        f"""
        <div class="content-card" style="text-align:center; padding:2rem 1.25rem;">
            <div style="color:#697586; margin-bottom:0.45rem;">{ICONS['package']}</div>
            <div style="font-size:0.98rem; font-weight:600; color:#18212F; margin-bottom:0.25rem;">
                {html.escape(title)}
            </div>
            <div style="font-size:0.86rem; color:#697586;">
                {html.escape(message)}
            </div>
        </div>
        """
    )
