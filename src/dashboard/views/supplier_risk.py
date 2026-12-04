"""View: Supplier Intelligence — Supplier Control Centre (Page 4).

Modern email-management & enterprise operations workspace:
- Zero raw HTML rendering (all markup flattened via render_html)
- Deduplicated, test-placeholder-free supplier inbox
- Colour-coded status system:
    * Confirmed Delay      -> #DC4C4C (Red)
    * Possible Disruption  -> #E5A13B (Amber)
    * Normal Update        -> #199B70 (Green)
    * Needs Review         -> #7C8797 (Grey)
"""

from __future__ import annotations

import html
import re
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.dashboard.components import (
    render_badge,
    render_empty_state,
    render_html,
    render_section_header,
)
from src.dashboard.data_loader import (
    get_product_descriptions,
    load_persisted_supplier_messages,
    parse_user_message,
)
from src.dashboard.styles import COLORS, apply_theme

RISK_META: Dict[str, Dict[str, str]] = {
    "CONFIRMED_DELAY": {
        "label": "Confirmed Delay",
        "variant": "critical",
        "color": COLORS["critical"],
        "bg": "#FDF2F2",
        "border": "#F5C7C7",
        "text": "#992626",
        "meaning": "The delivery may arrive later than originally expected.",
        "attention": "Review available stock and upcoming demand before the shipment arrives.",
    },
    "POTENTIAL_DISRUPTION": {
        "label": "Possible Disruption",
        "variant": "warning",
        "color": COLORS["warning"],
        "bg": "#FEF7EA",
        "border": "#F7DFB3",
        "text": "#8A590F",
        "meaning": "Delivery timing may become uncertain. No confirmed delay duration was reported.",
        "attention": "Monitor this product because the supplier mentioned a possible logistics problem.",
    },
    "NORMAL_STATUS": {
        "label": "Normal Update",
        "variant": "success",
        "color": COLORS["success"],
        "bg": "#EAF7F2",
        "border": "#B7E4D3",
        "text": "#116649",
        "meaning": "No delivery issue was identified in this message.",
        "attention": "No immediate delivery concern was identified.",
    },
    "UNCLASSIFIED": {
        "label": "Needs Review",
        "variant": "neutral",
        "color": COLORS["neutral"],
        "bg": "#F2F4F7",
        "border": "#D9DFE7",
        "text": "#4E5866",
        "meaning": "The system could not confidently identify the message type.",
        "attention": "Review this message manually because its meaning is unclear.",
    },
}

ATTENTION_PRIORITY = {
    "CONFIRMED_DELAY": 0,
    "POTENTIAL_DISRUPTION": 1,
    "UNCLASSIFIED": 2,
    "NORMAL_STATUS": 3,
}


def _get_meta(status: str) -> Dict[str, str]:
    return RISK_META.get(str(status), RISK_META["UNCLASSIFIED"])


def _summarize_message(text: str, max_len: int = 68) -> str:
    clean = " ".join(str(text or "").split())
    return clean if len(clean) <= max_len else clean[: max_len - 1].rstrip() + "…"


def _extract_reason(text: str) -> str:
    match = re.search(r"(?:due to|because of)\s+([^.;]+)", str(text or ""), flags=re.IGNORECASE)
    if match:
        reason = match.group(1).strip().rstrip(".")
        return reason[:1].upper() + reason[1:] if reason else "Reported by supplier"
    return "Reported in supplier message"


def _highlight_evidence_html(original_text: str, evidence_snippet: str, variant: str) -> str:
    orig = str(original_text or "")
    ev = str(evidence_snippet or "").strip()
    if not ev or ev not in orig:
        return html.escape(orig)
    idx = orig.index(ev)
    return (
        f'{html.escape(orig[:idx])}'
        f'<mark class="evidence-mark-{variant}">{html.escape(orig[idx : idx + len(ev)])}</mark>'
        f'{html.escape(orig[idx + len(ev) :])}'
    )


def _build_message_dataframe(results: List[Dict[str, Any]]) -> pd.DataFrame:
    desc_map = get_product_descriptions()
    db_messages = load_persisted_supplier_messages(exclude_test_placeholders=True)

    if not db_messages.empty:
        msg_df = db_messages.copy()
        if "id" in msg_df.columns:
            msg_df = msg_df.sort_values("id", ascending=False)
        msg_df = msg_df.drop_duplicates(
            subset=["supplier_id", "sku_id", "message_text", "risk_status"],
            keep="first",
        ).reset_index(drop=True)
    elif results:
        records = [
            {
                "id": idx,
                "supplier_id": r.get("supplier_id", f"SUP_{r['sku_id']}"),
                "sku_id": str(r["sku_id"]),
                "product_name": desc_map.get(str(r["sku_id"]), f"Product {r['sku_id']}"),
                "sent_date": None,
                "message_text": r["supplier_risk_evidence"],
                "risk_status": r["supplier_risk_status"],
                "extracted_delay_days": r.get("extracted_delay_days"),
                "evidence_snippet": r["supplier_risk_evidence"],
                "is_synthetic": 1 if r.get("is_synthetic_signal") else 0,
            }
            for idx, r in enumerate(results, start=1)
        ]
        msg_df = pd.DataFrame(records)
    else:
        return pd.DataFrame()

    msg_df["sku_id"] = msg_df["sku_id"].astype(str)
    msg_df["product_name"] = msg_df["sku_id"].apply(lambda s: desc_map.get(s, f"Product {s}"))
    msg_df["_priority"] = msg_df["risk_status"].map(lambda s: ATTENTION_PRIORITY.get(str(s), 9))
    msg_df = msg_df.sort_values(["_priority", "supplier_id"]).reset_index(drop=True)
    msg_df["msg_key"] = msg_df.apply(
        lambda r: f"{r.get('id', '')}_{r['supplier_id']}_{r['sku_id']}_{abs(hash(r['message_text'])) % 100000}",
        axis=1,
    )
    return msg_df


def _render_insight_cards(
    *,
    status: str,
    supplier_name: str,
    product_label: str,
    message_text: str,
    evidence_text: str,
    delay_days: Optional[float],
) -> None:
    meta = _get_meta(status)
    has_delay = pd.notna(delay_days) and delay_days is not None and float(delay_days) > 0

    cards: List[Tuple[str, str, Optional[str]]] = [
        ("Status", meta["label"], meta["color"]),
        ("Supplier", supplier_name, None),
        ("Product", product_label, None),
    ]
    if status == "CONFIRMED_DELAY":
        cards.append(("Reported Delay", f"{int(delay_days)} days" if has_delay else "Delay reported", meta["color"]))
        cards.append(("Reason", _extract_reason(evidence_text or message_text), None))
    elif status == "POTENTIAL_DISRUPTION":
        cards.append(("Confirmed Delay", "Not reported", None))
        cards.append(("Reason", _summarize_message(evidence_text or message_text, 64), None))
    elif status == "UNCLASSIFIED":
        cards.append(("Confirmed Delay", "Not available", None))

    cards_html = "".join(
        f'<div class="insight-item" style="border-top: 3px solid {accent or "#E5E8EF"};">'
        f'<div class="insight-item-label">{html.escape(label)}</div>'
        f'<div class="insight-item-value" style="color: {accent or "#18212F"};">{html.escape(val)}</div>'
        f'</div>'
        for label, val, accent in cards
    )
    render_html(f'<div class="insight-grid">{cards_html}</div>')


def render_supplier_risk(results: List[Dict[str, Any]]) -> None:
    """Render the Supplier Control Centre view."""
    msg_df = _build_message_dataframe(results)
    if msg_df.empty:
        render_empty_state(
            "No Supplier Messages Available",
            "Open Optimization Settings in the sidebar and click Recalculate Pipeline.",
        )
        return

    n_total = len(msg_df)
    n_confirmed = int((msg_df["risk_status"] == "CONFIRMED_DELAY").sum())
    n_disrupt = int((msg_df["risk_status"] == "POTENTIAL_DISRUPTION").sum())
    n_normal = int((msg_df["risk_status"] == "NORMAL_STATUS").sum())
    n_review = int((msg_df["risk_status"] == "UNCLASSIFIED").sum())

    if "supplier_selected_key" not in st.session_state or st.session_state["supplier_selected_key"] not in set(msg_df["msg_key"]):
        st.session_state["supplier_selected_key"] = str(msg_df.iloc[0]["msg_key"])

    # ── Top Status Strip & Priority Alerts + Pie Chart ───────────────────────
    top_left, top_right = st.columns([1.85, 1.15], gap="medium")

    with top_left:
        render_html(
            f"""
            <div class="status-strip">
                <div class="status-chip" style="border-top-color:#5746D8;">
                    <div style="font-size:0.73rem; font-weight:600; color:#697586;">Total Messages</div>
                    <div style="font-size:1.55rem; font-weight:700; color:#18212F;">{n_total}</div>
                </div>
                <div class="status-chip" style="border-top-color:#DC4C4C;">
                    <div style="font-size:0.73rem; font-weight:600; color:#B43232;">Confirmed Delays</div>
                    <div style="font-size:1.55rem; font-weight:700; color:#DC4C4C;">{n_confirmed}</div>
                </div>
                <div class="status-chip" style="border-top-color:#E5A13B;">
                    <div style="font-size:0.73rem; font-weight:600; color:#A66E17;">Possible Disruptions</div>
                    <div style="font-size:1.55rem; font-weight:700; color:#E5A13B;">{n_disrupt}</div>
                </div>
                <div class="status-chip" style="border-top-color:#199B70;">
                    <div style="font-size:0.73rem; font-weight:600; color:#147B59;">Normal Updates</div>
                    <div style="font-size:1.55rem; font-weight:700; color:#199B70;">{n_normal}</div>
                </div>
                <div class="status-chip" style="border-top-color:#7C8797;">
                    <div style="font-size:0.73rem; font-weight:600; color:#4E5866;">Needs Review</div>
                    <div style="font-size:1.55rem; font-weight:700; color:#7C8797;">{n_review}</div>
                </div>
            </div>
            """
        )

        attention_df = msg_df[msg_df["risk_status"] != "NORMAL_STATUS"].copy()
        render_section_header("Priority Alerts")
        if attention_df.empty:
            render_html(
                '<div class="callout-banner callout-success">'
                '<div><strong>All suppliers are on schedule.</strong> No delivery issues require attention.</div>'
                '</div>'
            )
        else:
            alert_cols = st.columns(min(2, len(attention_df)), gap="small")
            for idx, (_, a_row) in enumerate(attention_df.head(4).iterrows()):
                meta = _get_meta(a_row["risk_status"])
                delay_val = a_row.get("extracted_delay_days")
                delay_badge = render_badge(f"+{int(delay_val)}d", "critical") if pd.notna(delay_val) and delay_val else ""
                short_reason = _summarize_message(a_row.get("evidence_snippet") or a_row["message_text"], 60)

                with alert_cols[idx % len(alert_cols)]:
                    render_html(
                        f"""
                        <div class="priority-alert-card priority-alert-{meta['variant']}">
                            <div style="display:flex; justify-content:space-between; align-items:center; gap:0.35rem; margin-bottom:0.2rem; flex-wrap:wrap;">
                                <strong style="font-size:0.84rem; color:#18212F;">{html.escape(str(a_row['supplier_id']))}</strong>
                                <span>{delay_badge} {render_badge(meta['label'], meta['variant'])}</span>
                            </div>
                            <div style="font-size:0.77rem; font-weight:600; color:#18212F; margin-bottom:0.15rem;">
                                {html.escape(str(a_row['product_name']))} ({html.escape(str(a_row['sku_id']))})
                            </div>
                            <div style="font-size:0.77rem; color:#697586; line-height:1.35;">
                                {html.escape(short_reason)}
                            </div>
                        </div>
                        """
                    )
                    if st.button("Open Message", key=f"alert_open_{a_row['msg_key']}", use_container_width=True):
                        st.session_state["supplier_selected_key"] = str(a_row["msg_key"])
                        st.rerun()

    with top_right:
        st.markdown('<div class="chart-card">', unsafe_allow_html=True)
        pie_items = [
            ("Confirmed Delay", n_confirmed, COLORS["critical"]),
            ("Possible Disruption", n_disrupt, COLORS["warning"]),
            ("Normal Update", n_normal, COLORS["success"]),
            ("Needs Review", n_review, COLORS["neutral"]),
        ]
        pie_items = [p for p in pie_items if p[1] > 0]
        fig_pie = go.Figure(
            data=[
                go.Pie(
                    labels=[p[0] for p in pie_items],
                    values=[p[1] for p in pie_items],
                    hole=0.0,
                    marker=dict(colors=[p[2] for p in pie_items], line=dict(color="#FFFFFF", width=2)),
                    textinfo="value+percent",
                    textfont=dict(size=11, color="#FFFFFF"),
                    hovertemplate="<b>%{label}</b><br>Messages: <b>%{value}</b> (%{percent})<extra></extra>",
                    sort=False,
                )
            ]
        )
        apply_theme(fig_pie, title="Supplier Message Breakdown")
        fig_pie.update_layout(
            height=295,
            margin=dict(l=12, r=12, t=42, b=46),
            legend=dict(orientation="h", yanchor="top", y=-0.05, xanchor="center", x=0.5, font=dict(size=10.5)),
        )
        st.plotly_chart(fig_pie, use_container_width=True, config={"displayModeBar": False})
        st.markdown("</div>", unsafe_allow_html=True)

    # ── Two-Panel Inbox & Message Inspector ──────────────────────────────────
    render_section_header("Supplier Inbox")

    inbox_col, inspector_col = st.columns([1.05, 1.55], gap="large")

    with inbox_col:
        search_q = st.text_input(
            "Search supplier, product, SKU, or message",
            placeholder="Search supplier, product, SKU, or message...",
            label_visibility="collapsed",
        ).strip().lower()

        filter_options = [
            f"All ({n_total})",
            f"Confirmed Delays ({n_confirmed})",
            f"Possible Disruptions ({n_disrupt})",
            f"Normal Updates ({n_normal})",
            f"Needs Review ({n_review})",
        ]
        selected_filter = st.selectbox(
            "Filter by status",
            options=filter_options,
            index=0,
            label_visibility="collapsed",
        )

        filtered_df = msg_df.copy()
        if selected_filter.startswith("Confirmed Delays"):
            filtered_df = filtered_df[filtered_df["risk_status"] == "CONFIRMED_DELAY"]
        elif selected_filter.startswith("Possible Disruptions"):
            filtered_df = filtered_df[filtered_df["risk_status"] == "POTENTIAL_DISRUPTION"]
        elif selected_filter.startswith("Normal Updates"):
            filtered_df = filtered_df[filtered_df["risk_status"] == "NORMAL_STATUS"]
        elif selected_filter.startswith("Needs Review"):
            filtered_df = filtered_df[filtered_df["risk_status"] == "UNCLASSIFIED"]

        if search_q:
            filtered_df = filtered_df[
                filtered_df["supplier_id"].str.lower().str.contains(search_q, na=False)
                | filtered_df["sku_id"].str.lower().str.contains(search_q, na=False)
                | filtered_df["product_name"].str.lower().str.contains(search_q, na=False)
                | filtered_df["message_text"].str.lower().str.contains(search_q, na=False)
            ]

        if filtered_df.empty:
            render_empty_state("No Matching Messages", "Clear your search or select 'All' to view all messages.")
        else:
            for _, row in filtered_df.iterrows():
                meta = _get_meta(row["risk_status"])
                is_sel = str(row["msg_key"]) == st.session_state["supplier_selected_key"]
                delay_val = row.get("extracted_delay_days")
                delay_chip = (
                    f'<span style="font-size:0.72rem; font-weight:600; color:#B43232;">+{int(delay_val)} days</span>'
                    if pd.notna(delay_val) and delay_val
                    else ""
                )
                sent_dt = str(row["sent_date"]) if pd.notna(row.get("sent_date")) and row.get("sent_date") else "Not available"
                sim_chip = render_badge("Simulated Scenario", "purple") if row.get("is_synthetic") else ""
                summary = _summarize_message(row["message_text"], 62)
                sel_cls = " inbox-card-selected" if is_sel else ""

                render_html(
                    f"""
                    <div class="inbox-card inbox-border-{meta['variant']}{sel_cls}">
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:0.35rem; margin-bottom:0.2rem; flex-wrap:wrap;">
                            <span style="font-size:0.83rem; font-weight:600; color:#18212F;">{html.escape(str(row['supplier_id']))}</span>
                            <span>{sim_chip} {render_badge(meta['label'], meta['variant'])}</span>
                        </div>
                        <div style="font-size:0.77rem; font-weight:500; color:#18212F; margin-bottom:0.15rem;">
                            {html.escape(str(row['product_name']))} <span style="color:#697586;">({html.escape(str(row['sku_id']))})</span>
                        </div>
                        <div style="font-size:0.77rem; color:#697586; line-height:1.35; margin-bottom:0.22rem;">
                            {html.escape(summary)}
                        </div>
                        <div style="display:flex; justify-content:space-between; align-items:center; font-size:0.71rem; color:#697586;">
                            <span>{delay_chip}</span>
                            <span>{html.escape(sent_dt)}</span>
                        </div>
                    </div>
                    """
                )
                if st.button(
                    "Selected" if is_sel else "Read Message",
                    key=f"inbox_btn_{row['msg_key']}",
                    type="primary" if is_sel else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["supplier_selected_key"] = str(row["msg_key"])
                    st.rerun()

    with inspector_col:
        sel_rows = msg_df[msg_df["msg_key"] == st.session_state["supplier_selected_key"]]
        sel_row = msg_df.iloc[0] if sel_rows.empty else sel_rows.iloc[0]

        meta = _get_meta(sel_row["risk_status"])
        provenance_label = "Simulated Scenario" if sel_row.get("is_synthetic") else "Actual Communication"
        provenance_variant = "purple" if sel_row.get("is_synthetic") else "info"
        sent_display = (
            str(sel_row["sent_date"])
            if pd.notna(sel_row.get("sent_date")) and sel_row.get("sent_date")
            else "Not available"
        )
        prod_display = f"{sel_row['product_name']} ({sel_row['sku_id']})"
        highlighted_msg = _highlight_evidence_html(
            sel_row["message_text"],
            sel_row.get("evidence_snippet", ""),
            meta["variant"],
        )

        render_html(
            f"""
            <div class="content-card" style="border-top: 4px solid {meta['color']};">
                <div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:flex-start; gap:0.65rem; padding-bottom:0.75rem; border-bottom:1px solid #E5E8EF;">
                    <div>
                        <div style="font-size:1.05rem; font-weight:600; color:#18212F;">{html.escape(str(sel_row['supplier_id']))}</div>
                        <div style="font-size:0.81rem; color:#697586; margin-top:0.15rem;">
                            Product: <strong style="color:#18212F;">{html.escape(prod_display)}</strong> &middot; Date: {html.escape(sent_display)}
                        </div>
                    </div>
                    <div>{render_badge(provenance_label, provenance_variant)} {render_badge(meta['label'], meta['variant'])}</div>
                </div>
                <div style="margin-top:0.85rem;">
                    <div style="font-size:0.73rem; font-weight:600; color:#697586; text-transform:uppercase; letter-spacing:0.04em; margin-bottom:0.35rem;">
                        Original Supplier Message
                    </div>
                    <div class="email-container">{highlighted_msg}</div>
                </div>
            </div>
            """
        )

        render_html('<div style="font-size:0.84rem; font-weight:600; color:#18212F; margin:0.2rem 0 0.1rem 0;">Key Information</div>')
        _render_insight_cards(
            status=sel_row["risk_status"],
            supplier_name=str(sel_row["supplier_id"]),
            product_label=prod_display,
            message_text=sel_row["message_text"],
            evidence_text=sel_row.get("evidence_snippet", ""),
            delay_days=sel_row.get("extracted_delay_days"),
        )

        render_html(
            f"""
            <div class="content-card" style="margin-top:0.75rem; background:{meta['bg']}; border-color:{meta['border']}; color:{meta['text']};">
                <div style="font-weight:600; font-size:0.84rem; margin-bottom:0.2rem;">Simple Explanation</div>
                <div style="font-size:0.87rem; margin-bottom:0.6rem;">{html.escape(meta['meaning'])}</div>
                <div style="font-weight:600; font-size:0.84rem; margin-bottom:0.2rem;">Suggested Attention</div>
                <div style="font-size:0.87rem;">{html.escape(meta['attention'])}</div>
            </div>
            """
        )

    with st.expander("Check a Custom Supplier Message", expanded=False):
        preset_examples = [
            "Select a sample message...",
            "Shipment delayed by 4 days due to bad weather at port.",
            "Port congestion may affect shipment schedules next week.",
            "Order dispatched on schedule. Delivery remains on track.",
            "Invoice payment received. Thank you for your business.",
        ]
        selected_example = st.selectbox("Sample Message", preset_examples, index=0)
        default_text = (
            selected_example
            if selected_example != "Select a sample message..."
            else "Shipment delayed by 3 days due to customs clearance."
        )
        user_input = st.text_area("Supplier Message", value=default_text, height=80)

        if st.button("Check Message", key="analyze_supplier_msg_btn"):
            signal = parse_user_message(user_input)
            t_meta = _get_meta(signal.status.value)
            _render_insight_cards(
                status=signal.status.value,
                supplier_name="Sample Supplier",
                product_label="Custom Message Check",
                message_text=user_input,
                evidence_text=signal.evidence_text,
                delay_days=signal.reported_delay_days,
            )
            render_html(
                f"""
                <div class="content-card" style="margin-top:0.65rem; background:{t_meta['bg']}; border-color:{t_meta['border']}; color:{t_meta['text']};">
                    <strong>Simple Explanation:</strong> {html.escape(t_meta['meaning'])}<br>
                    <strong>Suggested Attention:</strong> {html.escape(t_meta['attention'])}
                </div>
                """
            )
