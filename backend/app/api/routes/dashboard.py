"""Dashboard API routes."""

from __future__ import annotations

from typing import List
from fastapi import APIRouter

from backend.app.schemas.dashboard import (
    AttentionProductItem,
    DashboardAlertItem,
    DashboardAlertsResponse,
    DashboardOverviewResponse,
    HealthMetricBar,
    InventoryHealthResponse,
    RecentActivityItem,
    RecentActivityResponse,
    SupplierClassificationSlice,
)
from backend.app.services.data_service import (
    RISK_LABEL_MAP,
    app_service,
    format_stock_status,
    get_product_descriptions,
)

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
def get_dashboard_overview() -> DashboardOverviewResponse:
    report = app_service.get_report()
    recs = report.recommendations
    desc_map = get_product_descriptions()

    total_products = len(recs)
    total_stock = sum(int(r["on_hand"]) for r in recs)
    to_restock = sum(1 for r in recs if r["should_reorder"])
    supplier_issues = sum(1 for r in recs if r["supplier_risk_status"] != "NORMAL_STATUS")
    active_alerts = sum(
        1 for r in recs if r["should_reorder"] or r["supplier_risk_status"] != "NORMAL_STATUS"
    )

    demand_series = app_service.get_aggregate_demand_series(recs, lookback_days=45)

    counts: dict[str, int] = {}
    for r in recs:
        st = str(r["supplier_risk_status"])
        counts[st] = counts.get(st, 0) + 1

    supplier_breakdown = [
        SupplierClassificationSlice(
            status=st,
            label=RISK_LABEL_MAP.get(st, RISK_LABEL_MAP["UNCLASSIFIED"])["label"],
            count=cnt,
        )
        for st, cnt in counts.items()
    ]

    attention_items: List[AttentionProductItem] = []
    for r in recs:
        if r["should_reorder"] or r["supplier_risk_status"] != "NORMAL_STATUS":
            sku = str(r["sku_id"])
            st = str(r["supplier_risk_status"])
            attention_items.append(
                AttentionProductItem(
                    sku_id=sku,
                    product_name=desc_map.get(sku, f"Product {sku}"),
                    available_stock=float(r["on_hand"]),
                    reorder_point=float(r["reorder_point"]),
                    suggested_order_qty=int(r["recommended_order_quantity"]),
                    supplier_status=st,
                    supplier_label=RISK_LABEL_MAP.get(st, RISK_LABEL_MAP["UNCLASSIFIED"])["label"],
                    action_needed="Restocking Needed" if r["should_reorder"] else "Monitor Supplier",
                )
            )

    return DashboardOverviewResponse(
        products_tracked=total_products,
        total_stock_available=total_stock,
        products_to_restock=to_restock,
        supplier_issues=supplier_issues,
        active_alerts_count=active_alerts,
        last_updated=report.completed_at,
        settings=app_service.get_settings(),
        demand_series=demand_series,  # type: ignore[arg-type]
        supplier_breakdown=supplier_breakdown,
        attention_items=attention_items,
    )


@router.get("/alerts", response_model=DashboardAlertsResponse)
def get_dashboard_alerts() -> DashboardAlertsResponse:
    report = app_service.get_report()
    desc_map = get_product_descriptions()
    alerts: List[DashboardAlertItem] = []

    for r in report.recommendations:
        sku = str(r["sku_id"])
        prod_name = desc_map.get(sku, f"Product {sku}")
        sup_id = str(r.get("supplier_id") or f"SUP_{sku}")

        if r["should_reorder"]:
            alerts.append(
                DashboardAlertItem(
                    sku_id=sku,
                    product_name=prod_name,
                    supplier_id=sup_id,
                    alert_type="LOW_STOCK",
                    severity="CRITICAL" if r["on_hand"] <= r["safety_stock"] else "WARNING",
                    title=f"Restocking needed for {prod_name}",
                    message=f"Available stock ({int(r['on_hand'])}) has reached the warning level ({int(r['reorder_point'])}). Suggested order: {int(r['recommended_order_quantity'])} units.",
                )
            )

        risk = str(r["supplier_risk_status"])
        if risk != "NORMAL_STATUS":
            meta = RISK_LABEL_MAP.get(risk, RISK_LABEL_MAP["UNCLASSIFIED"])
            alerts.append(
                DashboardAlertItem(
                    sku_id=sku,
                    product_name=prod_name,
                    supplier_id=sup_id,
                    alert_type="SUPPLIER_ISSUE",
                    severity="CRITICAL" if risk == "CONFIRMED_DELAY" else "WARNING",
                    title=f"{meta['label']} — {sup_id}",
                    message=str(r.get("supplier_risk_evidence") or meta["meaning"]),
                )
            )

    return DashboardAlertsResponse(total_alerts=len(alerts), alerts=alerts)


@router.get("/inventory-health", response_model=InventoryHealthResponse)
def get_inventory_health() -> InventoryHealthResponse:
    report = app_service.get_report()
    recs = report.recommendations
    total = len(recs)

    healthy = 0
    low = 0
    restock = 0
    out_of_stock = 0
    above_buffer = 0
    normal_sup = 0
    no_delay = 0

    for r in recs:
        status_code, _ = format_stock_status(r["on_hand"], r["safety_stock"], r["should_reorder"])
        if status_code == "OUT_OF_STOCK":
            out_of_stock += 1
            restock += 1
        elif status_code == "REORDER_TRIGGERED":
            restock += 1
        elif status_code == "LOW_BUFFER":
            low += 1
        else:
            healthy += 1

        if r["on_hand"] > r["safety_stock"]:
            above_buffer += 1
        if r["supplier_risk_status"] == "NORMAL_STATUS":
            normal_sup += 1
        if r["supplier_risk_status"] != "CONFIRMED_DELAY":
            no_delay += 1

    pct = lambda n: round((n / total) * 100.0, 1) if total > 0 else 0.0

    health_bars = [
        HealthMetricBar(label="Stock Availability", percentage=pct(total - restock), status="purple"),
        HealthMetricBar(label="Safety Buffer Coverage", percentage=pct(above_buffer), status="success"),
        HealthMetricBar(label="Supplier Reliability", percentage=pct(normal_sup), status="warning" if pct(normal_sup) < 80 else "success"),
        HealthMetricBar(label="On-Schedule Deliveries", percentage=pct(no_delay), status="info"),
    ]

    return InventoryHealthResponse(
        total_products=total,
        healthy_count=healthy,
        running_low_count=low,
        restock_needed_count=restock,
        out_of_stock_count=out_of_stock,
        health_bars=health_bars,
    )


@router.get("/recent-activity", response_model=RecentActivityResponse)
def get_recent_activity() -> RecentActivityResponse:
    messages = app_service.get_supplier_messages()[:10]
    items = [
        RecentActivityItem(
            sku_id=m["sku_id"],
            product_name=m["product_name"],
            supplier_id=m["supplier_id"],
            event_date=m["sent_date"] or "Not available",
            classification=m["risk_status"],
            label=m["classification_label"],
            summary=m["summary"],
            is_synthetic=m["is_synthetic"],
        )
        for m in messages
    ]
    return RecentActivityResponse(items=items)
