"""Policy Performance & Three-Policy Simulation API routes."""

from __future__ import annotations

from fastapi import APIRouter

from backend.app.schemas.policies import (
    PolicyComparisonResponse,
    PolicySimulateRequest,
)
from backend.app.services.data_service import app_service

router = APIRouter(prefix="/api/policies", tags=["Policy Performance"])


@router.get("/results", response_model=PolicyComparisonResponse)
def get_policy_results() -> PolicyComparisonResponse:
    data = app_service.get_simulation_comparison(force_run=False)
    return PolicyComparisonResponse(**data)


@router.get("/comparison", response_model=PolicyComparisonResponse)
def get_policy_comparison() -> PolicyComparisonResponse:
    data = app_service.get_simulation_comparison(force_run=False)
    return PolicyComparisonResponse(**data)


@router.post("/simulate", response_model=PolicyComparisonResponse)
def run_policy_simulation(payload: PolicySimulateRequest) -> PolicyComparisonResponse:
    data = app_service.get_simulation_comparison(
        top_n_skus=payload.top_n_skus,
        service_level=payload.service_level,
        base_lead_time_days=payload.base_lead_time_days,
        random_seed=payload.random_seed,
        force_run=True,
        save_artifacts=True,
    )
    return PolicyComparisonResponse(**data)
