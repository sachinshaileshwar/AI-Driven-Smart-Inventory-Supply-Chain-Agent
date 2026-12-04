"""Pydantic schemas for Supplier Intelligence endpoints."""

from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field


class SupplierProfileItem(BaseModel):
    supplier_id: str
    sku_id: str
    product_name: str
    latest_status: str
    latest_label: str
    reported_delay_days: Optional[int] = None
    is_synthetic: bool


class SupplierMessageItem(BaseModel):
    message_id: str
    supplier_id: str
    sku_id: str
    product_name: str
    sent_date: Optional[str] = None
    message_text: str
    summary: str
    evidence_snippet: str
    risk_status: str
    classification_label: str
    reported_delay_days: Optional[int] = None
    reason: Optional[str] = None
    what_it_means: str
    suggested_attention: str
    is_synthetic: bool
    provenance_label: str
    confidence_score: float


class SupplierSummaryResponse(BaseModel):
    total_messages: int
    confirmed_delays: int
    possible_disruptions: int
    normal_updates: int
    needs_review: int


class SupplierMessagesResponse(BaseModel):
    total: int
    summary: SupplierSummaryResponse
    messages: List[SupplierMessageItem]


class SupplierAlertsResponse(BaseModel):
    total: int
    alerts: List[SupplierMessageItem]


class AnalyzeSupplierMessageRequest(BaseModel):
    message_text: str = Field(..., min_length=1, max_length=2000)
    supplier_id: str = "SUP_MANUAL"


class AnalyzeSupplierMessageResponse(BaseModel):
    risk_status: str
    classification_label: str
    reported_delay_days: Optional[int] = None
    evidence_text: str
    reason: Optional[str] = None
    what_it_means: str
    suggested_attention: str
    confidence_score: float
