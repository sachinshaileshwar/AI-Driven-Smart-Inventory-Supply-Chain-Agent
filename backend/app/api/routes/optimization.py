"""Inventory Optimization API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.app.schemas.common import OptimizationSettings
from backend.app.schemas.optimization import (
    OptimizationDetailResponse,
    OptimizationRecalculateResponse,
)
from backend.app.services.data_service import (
    RISK_LABEL_MAP,
    app_service,
    get_product_descriptions,
)

router = APIRouter(prefix="/api/optimization", tags=["Inventory Optimization"])


@router.get("/settings", response_model=OptimizationSettings)
def get_optimization_settings() -> OptimizationSettings:
    return app_service.get_settings()


@router.post("/recalculate", response_model=OptimizationRecalculateResponse)
def recalculate_optimization(settings: OptimizationSettings) -> OptimizationRecalculateResponse:
    updated = app_service.update_settings(settings)
    report = app_service.get_report(settings=updated, force_refresh=True)
    return OptimizationRecalculateResponse(
        status=report.status,
        completed_at=report.completed_at,
        duration_seconds=report.duration_seconds,
        skus_processed=report.skus_processed,
        settings=updated,
        warnings=report.warnings,
    )


@router.get("/{sku}", response_model=OptimizationDetailResponse)
def get_optimization_for_sku(sku: str) -> OptimizationDetailResponse:
    report = app_service.get_report()
    desc_map = get_product_descriptions()
    matched = [r for r in report.recommendations if str(r["sku_id"]) == str(sku)]
    if not matched:
        raise HTTPException(status_code=404, detail=f"Optimization record for SKU '{sku}' not found.")

    row = matched[0]
    risk = str(row["supplier_risk_status"])
    risk_lbl = RISK_LABEL_MAP.get(risk, RISK_LABEL_MAP["UNCLASSIFIED"])["label"]
    eff_lt = int(row["effective_lead_time_days"])
    base_lt = int(row.get("base_lead_time_days", eff_lt))
    order_qty = int(row["recommended_order_quantity"])

    if row["should_reorder"]:
        headline = "Restocking is recommended."
        detail = (
            f"Available stock ({int(row['inventory_position']):,} units) has reached or dropped below "
            f"the restock warning level ({int(row['reorder_point']):,} units). Suggested order: {order_qty:,} units."
        )
    else:
        headline = "Stock looks healthy."
        detail = (
            f"Available stock ({int(row['inventory_position']):,} units) is above "
            f"the restock warning level ({int(row['reorder_point']):,} units)."
        )

    if risk == "CONFIRMED_DELAY":
        supplier_notice = (
            f"Supplier delivery issue detected: expected delivery time adjusted to {eff_lt} days "
            f"(normally {base_lt} days). Additional stock protection is recommended."
        )
    elif risk == "POTENTIAL_DISRUPTION":
        supplier_notice = (
            "Supplier delivery issue detected: possible disruption reported. "
            "Additional stock protection is recommended."
        )
    elif risk == "UNCLASSIFIED":
        supplier_notice = "Supplier message needs review; protective safety buffer applied."
    else:
        supplier_notice = "Supplier deliveries are operating on schedule."

    return OptimizationDetailResponse(
        sku_id=str(row["sku_id"]),
        product_name=desc_map.get(str(row["sku_id"]), f"Product {row['sku_id']}"),
        supplier_id=str(row.get("supplier_id") or f"SUP_{row['sku_id']}"),
        policy_name=str(row["policy_name"]),
        forecast_model=str(row["forecast_model"]),
        current_stock=float(row["on_hand"]),
        pipeline_stock=float(row["pipeline"]),
        inventory_position=float(row["inventory_position"]),
        extra_safety_buffer=round(float(row["safety_stock"]), 1),
        restock_warning_level=round(float(row["reorder_point"]), 1),
        suggested_order_size=round(float(row["eoq"]), 1),
        recommended_order_quantity=order_qty,
        should_reorder=bool(row["should_reorder"]),
        expected_delivery_days=eff_lt,
        base_lead_time_days=base_lt,
        average_daily_sales=round(float(row.get("hist_daily_mean_demand", 0.0)), 1),
        expected_daily_sales=round(float(row.get("forecast_daily_mean", 0.0)), 1),
        supplier_risk_status=risk,
        supplier_status_label=risk_lbl,
        recommendation_headline=headline,
        recommendation_detail=detail,
        supplier_notice=supplier_notice,
        unit_cost=float(row["unit_cost"]),
        holding_cost_annual=float(row["holding_cost_annual"]),
        order_fixed_cost=float(row.get("order_fixed_cost", 50.0)),
        service_level_target=float(row.get("service_level_target", 0.95)),
        forecast_sigma_e=float(row.get("validation_sigma_e", 0.0)),
        lead_time_variance=float(row.get("lead_time_variance", 0.0)),
        technical_explanation=str(row.get("explanation") or ""),
    )
