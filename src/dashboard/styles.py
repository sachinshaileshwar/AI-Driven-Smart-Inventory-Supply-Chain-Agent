"""Enterprise ERP & Supply Chain Control Centre design system (Streamlit 1.39+).

Color Palette:
- Main background:   #F5F6F8
- Sidebar & cards:   #FFFFFF
- Primary text:      #18212F
- Secondary text:    #697586
- Primary accent:    #5746D8
- Secondary accent:  #16A085
- Borders:           #E5E8EF
"""

from __future__ import annotations

import plotly.graph_objects as go

COLORS = {
    "bg_main": "#F5F6F8",
    "bg_card": "#FFFFFF",
    "text_primary": "#18212F",
    "text_secondary": "#697586",
    "accent_primary": "#5746D8",
    "accent_primary_soft": "#F3F1FD",
    "accent_secondary": "#16A085",
    "border": "#E5E8EF",
    "grid": "#EEF0F5",
    "critical": "#DC4C4C",
    "warning": "#E5A13B",
    "success": "#199B70",
    "info": "#4384D8",
    "neutral": "#7C8797",
}

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

:root {
    --bg-main: #F5F6F8;
    --bg-card: #FFFFFF;
    --text-primary: #18212F;
    --text-secondary: #697586;
    --accent-primary: #5746D8;
    --accent-primary-hover: #4736C4;
    --accent-soft: #F3F1FD;
    --accent-secondary: #16A085;
    --border: #E5E8EF;
    --critical: #DC4C4C;
    --warning: #E5A13B;
    --success: #199B70;
    --info: #4384D8;
    --neutral: #7C8797;
    --radius-md: 10px;
    --radius-lg: 12px;
    --shadow-sm: 0 1px 2px rgba(24, 33, 47, 0.04);
    --shadow-md: 0 8px 22px -6px rgba(24, 33, 47, 0.10);
}

html, body, .stApp, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    color: var(--text-primary);
    -webkit-font-smoothing: antialiased;
}

.stApp {
    background-color: var(--bg-main);
}

/* ── Fix Streamlit 1.39 Top Header & Sidebar Top Gap ───────────────────── */
#MainMenu, footer, div[data-testid="stDecoration"], div[data-testid="stToolbar"] {
    display: none !important;
}

header[data-testid="stHeader"] {
    height: 2.2rem !important;
    min-height: 0 !important;
    background: transparent !important;
    border: none !important;
    pointer-events: none;
}

header[data-testid="stHeader"] button,
div[data-testid="stSidebarCollapsedControl"] {
    pointer-events: auto !important;
}

div[data-testid="stMainBlockContainer"],
.main .block-container {
    padding-top: 0.85rem !important;
    padding-bottom: 2rem !important;
    padding-left: 1.75rem !important;
    padding-right: 1.75rem !important;
    max-width: 100% !important;
}

div[data-testid="stSidebarHeader"] {
    height: 1.75rem !important;
    min-height: 1.75rem !important;
    padding: 0.35rem 0.75rem 0 0.75rem !important;
    margin-bottom: 0 !important;
}

div[data-testid="stSidebarUserContent"] {
    padding-top: 0.25rem !important;
}

@media (max-width: 768px) {
    div[data-testid="stMainBlockContainer"],
    .main .block-container {
        padding-top: 0.6rem !important;
        padding-left: 1rem !important;
        padding-right: 1rem !important;
    }
}

/* ── Animations ────────────────────────────────────────────────────────── */
@keyframes fadeSlideUp {
    from {
        opacity: 0;
        transform: translateY(8px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

@keyframes barGrow {
    from {
        transform: scaleX(0);
        transform-origin: left center;
    }
    to {
        transform: scaleX(1);
        transform-origin: left center;
    }
}

/* ── Typography ────────────────────────────────────────────────────────── */
h1, .page-title {
    font-size: 1.45rem !important;
    font-weight: 600 !important;
    line-height: 1.25 !important;
    letter-spacing: -0.02em !important;
    color: var(--text-primary) !important;
    margin: 0 !important;
}

h2, .section-title {
    font-size: 1.02rem !important;
    font-weight: 600 !important;
    line-height: 1.3 !important;
    letter-spacing: -0.01em !important;
    color: var(--text-primary) !important;
    margin: 0.9rem 0 0.45rem 0 !important;
}

h3 {
    font-size: 0.92rem !important;
    font-weight: 600 !important;
    color: var(--text-primary) !important;
    margin: 0.4rem 0 0.25rem 0 !important;
}

p, li {
    font-size: 0.875rem;
    line-height: 1.48;
}

.section-subtitle {
    font-size: 0.78rem;
    color: var(--text-secondary);
    margin: -0.25rem 0 0.6rem 0;
}

/* ── Unified ERP Top Bar ───────────────────────────────────────────────── */
.erp-topbar-wrap {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    padding: 0.65rem 1.05rem;
    margin-bottom: 0.75rem;
    box-shadow: var(--shadow-sm);
    animation: fadeSlideUp 0.22s cubic-bezier(0.16, 1, 0.3, 1) both;
}

.erp-topbar-title {
    font-size: 1.18rem;
    font-weight: 600;
    color: var(--text-primary);
    letter-spacing: -0.018em;
    line-height: 1.25;
}

.erp-topbar-pills {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 0.45rem;
    flex-wrap: wrap;
}

.top-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.36rem 0.7rem;
    background: var(--bg-main);
    border: 1px solid var(--border);
    border-radius: 8px;
    font-size: 0.76rem;
    font-weight: 500;
    color: var(--text-primary);
    white-space: nowrap;
}

.top-pill-alert {
    background: #FDF2F2;
    border-color: #F5C7C7;
    color: #B43232;
    font-weight: 600;
}

/* Purple primary Export button wrapper */
.export-btn-wrap div[data-testid="stDownloadButton"] > button {
    background-color: var(--accent-primary) !important;
    color: #FFFFFF !important;
    border: 1px solid var(--accent-primary) !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    font-size: 0.8rem !important;
    padding: 0.4rem 0.75rem !important;
    min-height: 34px !important;
    transition: background-color 0.15s ease, transform 0.12s ease !important;
}

.export-btn-wrap div[data-testid="stDownloadButton"] > button:hover {
    background-color: var(--accent-primary-hover) !important;
    transform: translateY(-1px);
}

/* ── Alert Notification Banner ─────────────────────────────────────────── */
.erp-alert-banner {
    display: flex;
    align-items: center;
    gap: 0.55rem;
    background: var(--accent-soft);
    border: 1px solid #DFDAFA;
    border-radius: var(--radius-md);
    padding: 0.52rem 0.9rem;
    font-size: 0.83rem;
    color: var(--text-primary);
    animation: fadeSlideUp 0.25s ease both;
}

/* ── Sidebar ───────────────────────────────────────────────────────────── */
section[data-testid="stSidebar"] {
    background-color: var(--bg-card) !important;
    border-right: 1px solid var(--border) !important;
    min-width: 248px !important;
    max-width: 266px !important;
}

section[data-testid="stSidebar"] > div:first-child {
    padding-top: 0 !important;
    padding-left: 0.85rem !important;
    padding-right: 0.85rem !important;
}

.sidebar-brand {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    padding-bottom: 0.75rem;
    margin-bottom: 0.5rem;
    border-bottom: 1px solid var(--border);
}

.sidebar-logo {
    width: 34px;
    height: 34px;
    border-radius: 9px;
    background: var(--accent-primary);
    display: flex;
    align-items: center;
    justify-content: center;
    color: #FFFFFF;
    flex-shrink: 0;
    box-shadow: 0 2px 6px rgba(87, 70, 216, 0.24);
}

.sidebar-brand-title {
    font-size: 0.92rem;
    font-weight: 700;
    color: var(--text-primary);
    line-height: 1.2;
}

.sidebar-brand-sub {
    font-size: 0.7rem;
    color: var(--text-secondary);
    line-height: 1.25;
    margin-top: 0.1rem;
}

.sidebar-section-label {
    font-size: 0.66rem;
    font-weight: 600;
    color: var(--text-secondary);
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin: 0.5rem 0 0.25rem 0.25rem;
}

section[data-testid="stSidebar"] div[data-testid="stButton"] > button {
    width: 100% !important;
    justify-content: flex-start !important;
    text-align: left !important;
    border-radius: 8px !important;
    padding: 0.44rem 0.72rem !important;
    font-size: 0.83rem !important;
    font-weight: 500 !important;
    min-height: 34px !important;
    box-shadow: none !important;
    transition: background-color 0.15s ease, color 0.15s ease, transform 0.15s ease !important;
    margin-bottom: 0.1rem !important;
}

section[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="secondary"] {
    background-color: transparent !important;
    color: var(--text-secondary) !important;
    border: 1px solid transparent !important;
}

section[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="secondary"]:hover {
    background-color: var(--bg-main) !important;
    color: var(--text-primary) !important;
    transform: translateX(2px);
}

section[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="primary"] {
    background-color: var(--accent-soft) !important;
    color: var(--accent-primary) !important;
    border: 1px solid #DFDAFA !important;
    font-weight: 600 !important;
}

section[data-testid="stSidebar"] .refresh-btn-wrap div[data-testid="stButton"] > button {
    justify-content: center !important;
    text-align: center !important;
    background-color: var(--accent-primary) !important;
    color: #FFFFFF !important;
    border: 1px solid var(--accent-primary) !important;
    font-weight: 600 !important;
    margin-top: 0.35rem !important;
}

section[data-testid="stSidebar"] .refresh-btn-wrap div[data-testid="stButton"] > button:hover {
    background-color: var(--accent-primary-hover) !important;
}

/* ── KPI Cards & Surfaces ──────────────────────────────────────────────── */
.kpi-grid-4 {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 0.8rem;
    margin-bottom: 0.85rem;
}

.kpi-card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    padding: 0.9rem 1.05rem;
    box-shadow: var(--shadow-sm);
    animation: fadeSlideUp 0.32s cubic-bezier(0.16, 1, 0.3, 1) both;
    transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.kpi-card:hover {
    transform: translateY(-2px);
    box-shadow: var(--shadow-md);
    border-color: #D0D5E2;
}

.kpi-card-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 0.35rem;
}

.kpi-label {
    font-size: 0.76rem;
    font-weight: 600;
    color: var(--text-secondary);
}

.kpi-icon {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
}

.kpi-value {
    font-size: 1.65rem;
    font-weight: 700;
    color: var(--text-primary);
    line-height: 1.15;
    font-variant-numeric: tabular-nums;
}

.kpi-sub {
    font-size: 0.72rem;
    color: var(--text-secondary);
    margin-top: 0.22rem;
}

.content-card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    padding: 1rem 1.15rem;
    box-shadow: var(--shadow-sm);
    margin-bottom: 0.85rem;
    animation: fadeSlideUp 0.3s cubic-bezier(0.16, 1, 0.3, 1) both;
}

.chart-card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    padding: 0.85rem 0.95rem 0.4rem 0.95rem;
    box-shadow: var(--shadow-sm);
    margin-bottom: 0.85rem;
    animation: fadeSlideUp 0.34s cubic-bezier(0.16, 1, 0.3, 1) both;
}

/* ── Supply Chain Health Bars ──────────────────────────────────────────── */
.health-row { margin-bottom: 0.72rem; }
.health-row:last-child { margin-bottom: 0.1rem; }

.health-row-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.8rem;
    font-weight: 500;
    color: var(--text-primary);
    margin-bottom: 0.28rem;
}

.health-track {
    width: 100%;
    height: 8px;
    background: #EEF0F5;
    border-radius: 9999px;
    overflow: hidden;
}

.health-fill {
    height: 100%;
    border-radius: 9999px;
    animation: barGrow 0.55s cubic-bezier(0.16, 1, 0.3, 1) both;
}

/* ── Badges ────────────────────────────────────────────────────────────── */
.badge {
    display: inline-flex;
    align-items: center;
    gap: 0.28rem;
    padding: 0.18rem 0.55rem;
    font-size: 0.71rem;
    font-weight: 600;
    border-radius: 9999px;
    white-space: nowrap;
}

.badge-critical { background-color: #FDF2F2; color: #B43232; border: 1px solid #F5C7C7; }
.badge-warning  { background-color: #FEF7EA; color: #A66E17; border: 1px solid #F7DFB3; }
.badge-success  { background-color: #EAF7F2; color: #147B59; border: 1px solid #B7E4D3; }
.badge-info     { background-color: #EEF4FC; color: #2D64AD; border: 1px solid #C5DAF6; }
.badge-purple   { background-color: #F3F1FD; color: #5746D8; border: 1px solid #DFDAFA; }
.badge-neutral  { background-color: #F2F4F7; color: #4E5866; border: 1px solid #D9DFE7; }

/* ── Callouts ──────────────────────────────────────────────────────────── */
.callout-banner {
    display: flex;
    align-items: flex-start;
    gap: 0.6rem;
    padding: 0.75rem 0.95rem;
    border-radius: var(--radius-md);
    border: 1px solid var(--border);
    background: var(--bg-card);
    margin-bottom: 0.8rem;
    font-size: 0.85rem;
    line-height: 1.45;
}

.callout-info     { background: #F3F1FD; border-color: #DFDAFA; color: #372BA3; }
.callout-warning  { background: #FEF7EA; border-color: #F7DFB3; color: #8A590F; }
.callout-critical { background: #FDF2F2; border-color: #F5C7C7; color: #992626; }
.callout-success  { background: #EAF7F2; border-color: #B7E4D3; color: #116649; }

/* ── Main Content Buttons ──────────────────────────────────────────────── */
.main .stButton > button,
div[data-testid="stMainBlockContainer"] .stButton > button {
    background-color: var(--accent-primary) !important;
    color: #FFFFFF !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
    font-size: 0.8rem !important;
    border: 1px solid var(--accent-primary) !important;
    padding: 0.38rem 0.8rem !important;
    min-height: 34px !important;
    transition: background-color 0.15s ease, transform 0.12s ease, box-shadow 0.15s ease !important;
}

.main .stButton > button:hover,
div[data-testid="stMainBlockContainer"] .stButton > button:hover {
    background-color: var(--accent-primary-hover) !important;
    transform: translateY(-1px);
    box-shadow: 0 3px 8px rgba(87, 70, 216, 0.22) !important;
}

.main .stButton > button:active,
div[data-testid="stMainBlockContainer"] .stButton > button:active {
    transform: scale(0.98);
}

.main .stButton > button[kind="secondary"],
div[data-testid="stMainBlockContainer"] .stButton > button[kind="secondary"] {
    background-color: var(--bg-card) !important;
    color: var(--text-primary) !important;
    border: 1px solid var(--border) !important;
    box-shadow: var(--shadow-sm) !important;
}

.main .stButton > button[kind="secondary"]:hover,
div[data-testid="stMainBlockContainer"] .stButton > button[kind="secondary"]:hover {
    border-color: var(--accent-primary) !important;
    color: var(--accent-primary) !important;
    background-color: var(--accent-soft) !important;
}

/* ── Supplier Control Centre ───────────────────────────────────────────── */
.status-strip {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(135px, 1fr));
    gap: 0.6rem;
    margin-bottom: 0.85rem;
}

.status-chip {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-top-width: 3px;
    border-radius: 10px;
    padding: 0.65rem 0.8rem;
    box-shadow: var(--shadow-sm);
    transition: transform 0.16s ease;
}

.status-chip:hover {
    transform: translateY(-1px);
}

.priority-alert-card {
    border-radius: 10px;
    padding: 0.75rem 0.9rem;
    margin-bottom: 0.35rem;
    border: 1px solid var(--border);
    border-left-width: 4px;
    background: var(--bg-card);
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}

.priority-alert-card:hover {
    transform: translateY(-1px);
    box-shadow: var(--shadow-sm);
}

.priority-alert-critical { background: #FDF2F2; border-color: #F5C7C7; border-left-color: #DC4C4C; }
.priority-alert-warning  { background: #FEF7EA; border-color: #F7DFB3; border-left-color: #E5A13B; }
.priority-alert-neutral  { background: #F5F6F8; border-color: #D9DFE7; border-left-color: #7C8797; }

.inbox-card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-left-width: 4px;
    border-radius: 10px;
    padding: 0.65rem 0.82rem;
    margin-bottom: 0.25rem;
    transition: border-color 0.15s ease, background-color 0.15s ease;
}

.inbox-card-selected {
    background: var(--accent-soft);
    border-color: var(--accent-primary);
}

.inbox-border-critical { border-left-color: #DC4C4C; }
.inbox-border-warning  { border-left-color: #E5A13B; }
.inbox-border-success  { border-left-color: #199B70; }
.inbox-border-neutral  { border-left-color: #7C8797; }

.email-container {
    background: var(--bg-main);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 0.9rem 1rem;
    font-size: 0.9rem;
    line-height: 1.55;
    color: var(--text-primary);
}

.evidence-mark-critical { background: #FADAD9; color: #8A221F; padding: 0.08rem 0.22rem; border-radius: 4px; font-weight: 500; }
.evidence-mark-warning  { background: #FCE8C3; color: #7C520C; padding: 0.08rem 0.22rem; border-radius: 4px; font-weight: 500; }
.evidence-mark-success  { background: #CEEBE2; color: #144D3D; padding: 0.08rem 0.22rem; border-radius: 4px; font-weight: 500; }
.evidence-mark-neutral  { background: #E3E5E7; color: #3D4247; padding: 0.08rem 0.22rem; border-radius: 4px; font-weight: 500; }

.insight-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(165px, 1fr));
    gap: 0.6rem;
    margin-top: 0.35rem;
}

.insight-item {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 0.62rem 0.78rem;
}

.insight-item-label {
    font-size: 0.7rem;
    font-weight: 600;
    color: var(--text-secondary);
    margin-bottom: 0.16rem;
}

.insight-item-value {
    font-size: 0.88rem;
    font-weight: 600;
    color: var(--text-primary);
    line-height: 1.3;
}

.kv-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.83rem;
}

.kv-table tr { border-bottom: 1px solid #EFF1F6; }
.kv-table tr:last-child { border-bottom: none; }
.kv-table td { padding: 0.42rem 0.2rem; vertical-align: middle; }
.kv-table td:first-child { color: var(--text-secondary); font-weight: 500; width: 52%; }
.kv-table td:last-child { color: var(--text-primary); font-weight: 600; text-align: right; font-variant-numeric: tabular-nums; }
</style>
"""

PLOTLY_LAYOUT_DEFAULTS = dict(
    font=dict(family="Inter, -apple-system, BlinkMacSystemFont, sans-serif", color="#18212F", size=12),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    margin=dict(l=16, r=16, t=42, b=36),
    hoverlabel=dict(
        bgcolor="#18212F",
        bordercolor="#18212F",
        font=dict(family="Inter, sans-serif", size=12, color="#FFFFFF"),
    ),
    xaxis=dict(
        showgrid=True,
        gridcolor="#EEF0F5",
        gridwidth=1,
        linecolor="#E5E8EF",
        zeroline=False,
        automargin=True,
        tickfont=dict(color="#697586", size=11),
        title_font=dict(color="#697586", size=11),
    ),
    yaxis=dict(
        showgrid=True,
        gridcolor="#EEF0F5",
        gridwidth=1,
        linecolor="#E5E8EF",
        zeroline=False,
        automargin=True,
        tickfont=dict(color="#697586", size=11),
        title_font=dict(color="#697586", size=11),
    ),
    legend=dict(
        orientation="h",
        yanchor="bottom",
        y=1.02,
        xanchor="right",
        x=1.0,
        font=dict(size=11, color="#697586"),
        bgcolor="rgba(255,255,255,0)",
    ),
)


def apply_theme(fig: go.Figure, title: str = "") -> go.Figure:
    """Apply the Enterprise ERP Plotly theme."""
    fig.update_layout(**PLOTLY_LAYOUT_DEFAULTS)
    if title:
        fig.update_layout(
            title=dict(
                text=title,
                font=dict(size=13.5, color="#18212F", family="Inter, sans-serif"),
                x=0.0,
                xanchor="left",
                y=0.97,
            )
        )
    return fig
