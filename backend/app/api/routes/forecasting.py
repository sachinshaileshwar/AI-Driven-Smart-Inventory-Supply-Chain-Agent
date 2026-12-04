"""Demand Forecasting API routes."""

from __future__ import annotations

from typing import List
from fastapi import APIRouter, HTTPException, Query

from backend.app.schemas.forecasting import (
    ForecastEvaluationResponse,
    ForecastGenerateRequest,
    ForecastProductItem,
    ForecastResponse,
)
from backend.app.services.data_service import app_service, get_product_descriptions

router = APIRouter(prefix="/api/forecast", tags=["Forecasting"])


@router.get("/products", response_model=List[ForecastProductItem])
def list_forecast_products() -> List[ForecastProductItem]:
    report = app_service.get_report()
    desc_map = get_product_descriptions()
    return [
        ForecastProductItem(
            sku_id=str(r["sku_id"]),
            product_name=desc_map.get(str(r["sku_id"]), f"Product {r['sku_id']}"),
            default_model=str(r.get("forecast_model") or "Ridge"),
        )
        for r in report.recommendations
    ]


@router.post("/generate", response_model=ForecastResponse)
def generate_forecast(payload: ForecastGenerateRequest) -> ForecastResponse:
    try:
        data = app_service.generate_sku_forecast(
            sku_id=payload.sku_id,
            model_name=payload.model_name,
            history_window_days=payload.history_window_days,
        )
        return ForecastResponse(**data)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/{sku}/evaluation", response_model=ForecastEvaluationResponse)
def get_forecast_evaluation(sku: str) -> ForecastEvaluationResponse:
    try:
        data = app_service.get_sku_model_comparisons(sku)
        if not data["comparisons"]:
            raise HTTPException(status_code=404, detail=f"No forecast evaluation available for SKU '{sku}'.")
        return ForecastEvaluationResponse(**data)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/{sku}", response_model=ForecastResponse)
def get_forecast_for_sku(
    sku: str,
    model_name: str = Query(default="Ridge"),
    history_window_days: int = Query(default=60, ge=14, le=365),
) -> ForecastResponse:
    try:
        data = app_service.generate_sku_forecast(
            sku_id=sku,
            model_name=model_name,
            history_window_days=history_window_days,
        )
        return ForecastResponse(**data)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
