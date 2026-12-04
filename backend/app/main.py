"""FastAPI application entry point for Smart Inventory Agent."""

from __future__ import annotations

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.routes import (
    dashboard,
    forecasting,
    inventory,
    optimization,
    policies,
    procurement,
    suppliers,
)
from backend.app.core.config import get_cors_origins
from backend.app.schemas.common import HealthResponse
from backend.app.services.data_service import app_service

app = FastAPI(
    title="Smart Inventory Agent API",
    description="Enterprise REST API wrapping demand forecasting, supplier intelligence, inventory optimization, and 3-policy simulations.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def safe_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Return clean error payloads without leaking local filesystem paths."""
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal processing error occurred while fulfilling the request."},
    )


@app.get("/api/health", response_model=HealthResponse, tags=["System"])
def health_check() -> HealthResponse:
    db = app_service.get_health()
    return HealthResponse(
        status="ok",
        database_exists=bool(db.get("exists", False)),
        products_count=int(db.get("products", 0)),
        supplier_messages_count=int(db.get("supplier_messages", 0)),
        recommendations_count=int(db.get("recommendations", 0)),
    )


app.include_router(dashboard.router)
app.include_router(inventory.router)
app.include_router(forecasting.router)
app.include_router(suppliers.router)
app.include_router(optimization.router)
app.include_router(procurement.router)
app.include_router(policies.router)
