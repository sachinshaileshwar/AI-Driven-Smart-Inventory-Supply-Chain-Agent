"""Inventory API routes."""

from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, HTTPException, Query

from backend.app.schemas.inventory import (
    InventoryDetailResponse,
    InventoryItem,
    InventoryListResponse,
    InventorySummaryResponse,
)
from backend.app.services.data_service import (
    RISK_LABEL_MAP,
    app_service,
    format_stock_status,
    get_product_descriptions,
)

router = APIRouter(prefix="/api/inventory", tags=["Inventory"])


def _to_inventory_item(r: dict, desc_map: dict) -> InventoryItem:
    sku = str(r["sku_id"])
    stock_code, stock_lbl = format_stock_status(r["on_hand"], r["safety_stock"], r["should_reorder"])
    risk_code = str(r["supplier_risk_status"])
    risk_lbl = RISK_LABEL_MAP.get(risk_code, RISK_LABEL_MAP["UNCLASSIFIED"])["label"]

    return InventoryItem(
        sku_id=sku,
        product_name=desc_map.get(sku, f"Product {sku}"),
        supplier_id=str(r.get("supplier_id") or f"SUP_{sku}"),
        available_stock=float(r["on_hand"]),
        pipeline_stock=float(r["pipeline"]),
        inventory_position=float(r["inventory_position"]),
        average_daily_sales=round(float(r.get("hist_daily_mean_demand", 0.0)), 2),
        expected_daily_demand=round(float(r.get("forecast_daily_mean", 0.0)), 2),
        expected_delivery_days=int(r["effective_lead_time_days"]),
        base_lead_time_days=int(r.get("base_lead_time_days", r["effective_lead_time_days"])),
        reorder_point=float(r["reorder_point"]),
        safety_stock=float(r["safety_stock"]),
        suggested_order_qty=int(r["recommended_order_quantity"]),
        should_reorder=bool(r["should_reorder"]),
        unit_cost=float(r["unit_cost"]),
        stock_status=stock_code,
        stock_condition_label=stock_lbl,
        supplier_risk_status=risk_code,
        supplier_status_label=risk_lbl,
    )


@router.get("", response_model=InventoryListResponse)
def list_inventory(
    q: Optional[str] = Query(default=None),
    stock_status: Optional[str] = Query(default=None),
    supplier_status: Optional[str] = Query(default=None),
) -> InventoryListResponse:
    report = app_service.get_report()
    desc_map = get_product_descriptions()
    items = [_to_inventory_item(r, desc_map) for r in report.recommendations]

    if q:
        needle = q.strip().lower()
        items = [
            it for it in items
            if needle in it.sku_id.lower() or needle in it.product_name.lower() or needle in it.supplier_id.lower()
        ]
    if stock_status and stock_status != "ALL":
        items = [it for it in items if it.stock_status == stock_status or it.stock_condition_label == stock_status]
    if supplier_status and supplier_status != "ALL":
        items = [it for it in items if it.supplier_risk_status == supplier_status or it.supplier_status_label == supplier_status]

    return InventoryListResponse(total=len(items), items=items)


@router.get("/summary", response_model=InventorySummaryResponse)
def get_inventory_summary() -> InventorySummaryResponse:
    report = app_service.get_report()
    desc_map = get_product_descriptions()
    items = [_to_inventory_item(r, desc_map) for r in report.recommendations]

    total_stock = sum(int(it.available_stock) for it in items)
    restock = sum(1 for it in items if it.stock_status in ("REORDER_TRIGGERED", "OUT_OF_STOCK"))
    low = sum(1 for it in items if it.stock_status == "LOW_BUFFER")
    healthy = sum(1 for it in items if it.stock_status == "SUFFICIENT")
    oos = sum(1 for it in items if it.stock_status == "OUT_OF_STOCK")
    avg_rop = round(sum(it.reorder_point for it in items) / len(items), 1) if items else 0.0

    return InventorySummaryResponse(
        total_products=len(items),
        total_available_stock=total_stock,
        restock_needed_count=restock,
        running_low_count=low,
        healthy_count=healthy,
        out_of_stock_count=oos,
        average_reorder_point=avg_rop,
    )


@router.get("/search", response_model=InventoryListResponse)
def search_inventory(q: str = Query(default="")) -> InventoryListResponse:
    return list_inventory(q=q, stock_status=None, supplier_status=None)


@router.get("/{sku}", response_model=InventoryDetailResponse)
def get_inventory_detail(sku: str) -> InventoryDetailResponse:
    report = app_service.get_report()
    desc_map = get_product_descriptions()
    matched = [r for r in report.recommendations if str(r["sku_id"]) == str(sku)]
    if not matched:
        raise HTTPException(status_code=404, detail=f"Product '{sku}' not found in monitored inventory.")

    item = _to_inventory_item(matched[0], desc_map)
    trend = app_service.get_sku_sales_trend(sku, days=30)
    return InventoryDetailResponse(item=item, sales_trend=trend)  # type: ignore[arg-type]
