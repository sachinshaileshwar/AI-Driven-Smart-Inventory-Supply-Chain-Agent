"""Procurement Recommendations API routes."""

from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, HTTPException, Query

from backend.app.schemas.procurement import (
    ProcurementRecommendationItem,
    ProcurementRecommendationsResponse,
)
from backend.app.services.data_service import (
    PRIORITY_RANK,
    RISK_LABEL_MAP,
    app_service,
    format_priority_label,
    get_product_descriptions,
)

router = APIRouter(prefix="/api/procurement", tags=["Procurement"])


def _build_item(r: dict, desc_map: dict) -> ProcurementRecommendationItem:
    sku = str(r["sku_id"])
    risk = str(r["supplier_risk_status"])
    risk_lbl = RISK_LABEL_MAP.get(risk, RISK_LABEL_MAP["UNCLASSIFIED"])["label"]
    prio = str(r.get("recommendation_priority") or ("HIGH" if r["should_reorder"] else "NONE"))
    qty = int(r["recommended_order_quantity"])
    unit_cost = float(r["unit_cost"])

    if r["should_reorder"]:
        if risk == "CONFIRMED_DELAY":
            reason = "Stock is below warning level and supplier reported a delivery delay."
        elif risk == "POTENTIAL_DISRUPTION":
            reason = "Stock is below warning level and supplier reported a possible disruption."
        else:
            reason = "Available stock has reached the restock warning level."
    elif risk != "NORMAL_STATUS":
        reason = "Stock is sufficient, but monitor supplier delivery status."
    else:
        reason = "Stock is healthy; no order needed."

    return ProcurementRecommendationItem(
        sku_id=sku,
        product_name=desc_map.get(sku, f"Product {sku}"),
        supplier_id=str(r.get("supplier_id") or f"SUP_{sku}"),
        current_stock=float(r["on_hand"]),
        pipeline_stock=float(r["pipeline"]),
        inventory_position=float(r["inventory_position"]),
        restock_warning_level=round(float(r["reorder_point"]), 1),
        suggested_quantity=qty,
        should_reorder=bool(r["should_reorder"]),
        priority=prio,
        priority_label=format_priority_label(prio),
        reason=reason,
        supplier_risk_status=risk,
        supplier_status_label=risk_lbl,
        expected_delivery_days=int(r["effective_lead_time_days"]),
        unit_cost=unit_cost,
        estimated_order_cost=round(qty * unit_cost, 2),
        technical_explanation=str(r.get("explanation") or ""),
    )


@router.get("/recommendations", response_model=ProcurementRecommendationsResponse)
def list_procurement_recommendations(
    action: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
) -> ProcurementRecommendationsResponse:
    report = app_service.get_report()
    desc_map = get_product_descriptions()
    items = [_build_item(r, desc_map) for r in report.recommendations]

    if action == "REORDER_ONLY":
        items = [it for it in items if it.should_reorder]
    elif action == "SUFFICIENT_ONLY":
        items = [it for it in items if not it.should_reorder]

    if priority and priority != "ALL":
        items = [it for it in items if it.priority == priority or it.priority_label == priority]

    if q:
        needle = q.strip().lower()
        items = [
            it for it in items
            if needle in it.sku_id.lower() or needle in it.product_name.lower() or needle in it.supplier_id.lower()
        ]

    items.sort(key=lambda x: (PRIORITY_RANK.get(x.priority, 9), -x.suggested_quantity))

    orders_suggested = sum(1 for it in items if it.should_reorder)
    total_units = sum(it.suggested_quantity for it in items)
    total_cost = round(sum(it.estimated_order_cost for it in items), 2)

    return ProcurementRecommendationsResponse(
        total_evaluated=len(items),
        orders_suggested=orders_suggested,
        total_suggested_units=total_units,
        estimated_total_cost=total_cost,
        advisory_notice="Advisory recommendations only — these suggestions do not represent executed purchase orders.",
        recommendations=items,
    )


@router.get("/recommendations/{sku}", response_model=ProcurementRecommendationItem)
def get_procurement_recommendation_for_sku(sku: str) -> ProcurementRecommendationItem:
    report = app_service.get_report()
    desc_map = get_product_descriptions()
    matched = [r for r in report.recommendations if str(r["sku_id"]) == str(sku)]
    if not matched:
        raise HTTPException(status_code=404, detail=f"Recommendation for SKU '{sku}' not found.")
    return _build_item(matched[0], desc_map)
