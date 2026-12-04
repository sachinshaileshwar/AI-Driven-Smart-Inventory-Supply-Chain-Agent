"""Supplier Intelligence API routes."""

from __future__ import annotations

from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query

from backend.app.schemas.suppliers import (
    AnalyzeSupplierMessageRequest,
    AnalyzeSupplierMessageResponse,
    SupplierAlertsResponse,
    SupplierMessageItem,
    SupplierMessagesResponse,
    SupplierProfileItem,
    SupplierSummaryResponse,
)
from backend.app.services.data_service import app_service

router = APIRouter(prefix="/api/suppliers", tags=["Supplier Intelligence"])


def _build_summary(messages: List[dict]) -> SupplierSummaryResponse:
    return SupplierSummaryResponse(
        total_messages=len(messages),
        confirmed_delays=sum(1 for m in messages if m["risk_status"] == "CONFIRMED_DELAY"),
        possible_disruptions=sum(1 for m in messages if m["risk_status"] == "POTENTIAL_DISRUPTION"),
        normal_updates=sum(1 for m in messages if m["risk_status"] == "NORMAL_STATUS"),
        needs_review=sum(1 for m in messages if m["risk_status"] == "UNCLASSIFIED"),
    )


@router.get("", response_model=List[SupplierProfileItem])
def list_suppliers() -> List[SupplierProfileItem]:
    messages = app_service.get_supplier_messages()
    seen = set()
    profiles: List[SupplierProfileItem] = []
    for m in messages:
        key = (m["supplier_id"], m["sku_id"])
        if key in seen:
            continue
        seen.add(key)
        profiles.append(
            SupplierProfileItem(
                supplier_id=m["supplier_id"],
                sku_id=m["sku_id"],
                product_name=m["product_name"],
                latest_status=m["risk_status"],
                latest_label=m["classification_label"],
                reported_delay_days=m["reported_delay_days"],
                is_synthetic=m["is_synthetic"],
            )
        )
    return profiles


@router.get("/summary", response_model=SupplierSummaryResponse)
def get_supplier_summary() -> SupplierSummaryResponse:
    return _build_summary(app_service.get_supplier_messages())


@router.get("/alerts", response_model=SupplierAlertsResponse)
def get_supplier_alerts() -> SupplierAlertsResponse:
    messages = app_service.get_supplier_messages()
    alerts = [SupplierMessageItem(**m) for m in messages if m["risk_status"] != "NORMAL_STATUS"]
    return SupplierAlertsResponse(total=len(alerts), alerts=alerts)


@router.get("/messages", response_model=SupplierMessagesResponse)
def list_supplier_messages(
    classification: Optional[str] = Query(default=None),
    supplier: Optional[str] = Query(default=None),
    product: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
) -> SupplierMessagesResponse:
    all_messages = app_service.get_supplier_messages()
    summary = _build_summary(all_messages)
    filtered = list(all_messages)

    if classification and classification != "ALL":
        filtered = [m for m in filtered if m["risk_status"] == classification]
    if supplier:
        s_low = supplier.strip().lower()
        filtered = [m for m in filtered if s_low in m["supplier_id"].lower()]
    if product:
        p_low = product.strip().lower()
        filtered = [
            m for m in filtered
            if p_low in m["sku_id"].lower() or p_low in m["product_name"].lower()
        ]
    if q:
        needle = q.strip().lower()
        filtered = [
            m for m in filtered
            if needle in m["supplier_id"].lower()
            or needle in m["sku_id"].lower()
            or needle in m["product_name"].lower()
            or needle in m["message_text"].lower()
        ]

    return SupplierMessagesResponse(
        total=len(filtered),
        summary=summary,
        messages=[SupplierMessageItem(**m) for m in filtered],
    )


@router.get("/messages/{message_id}", response_model=SupplierMessageItem)
def get_supplier_message_detail(message_id: str) -> SupplierMessageItem:
    messages = app_service.get_supplier_messages()
    for m in messages:
        if m["message_id"] == message_id:
            return SupplierMessageItem(**m)
    raise HTTPException(status_code=404, detail=f"Supplier message '{message_id}' not found.")


@router.post("/analyze", response_model=AnalyzeSupplierMessageResponse)
def analyze_supplier_message(payload: AnalyzeSupplierMessageRequest) -> AnalyzeSupplierMessageResponse:
    res = app_service.analyze_custom_message(
        message_text=payload.message_text,
        supplier_id=payload.supplier_id,
    )
    return AnalyzeSupplierMessageResponse(**res)
