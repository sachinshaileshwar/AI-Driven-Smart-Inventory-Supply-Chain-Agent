"""Shared Pydantic schemas for FastAPI endpoints."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

PolicyName = Literal["Policy A", "Policy B", "Policy C"]


class OptimizationSettings(BaseModel):
    policy_name: PolicyName = "Policy C"
    top_n_skus: int = Field(default=5, ge=1, le=50)
    service_level: float = Field(default=0.95, gt=0.5, lt=1.0)
    base_lead_time_days: int = Field(default=7, ge=1, le=60)


class HealthResponse(BaseModel):
    status: str
    database_exists: bool
    products_count: int
    supplier_messages_count: int
    recommendations_count: int
