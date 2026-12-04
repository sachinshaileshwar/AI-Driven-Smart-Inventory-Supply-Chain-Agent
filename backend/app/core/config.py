"""Core backend settings loaded from environment variables."""

from __future__ import annotations

import os
from typing import List


def get_cors_origins() -> List[str]:
    """Return allowed CORS origins from BACKEND_CORS_ORIGINS env var."""
    raw = os.getenv(
        "BACKEND_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173",
    )
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


DEFAULT_POLICY_NAME: str = os.getenv("DEFAULT_POLICY_NAME", "Policy C")
DEFAULT_TOP_N_SKUS: int = int(os.getenv("DEFAULT_TOP_N_SKUS", "5"))
DEFAULT_SERVICE_LEVEL: float = float(os.getenv("DEFAULT_SERVICE_LEVEL", "0.95"))
DEFAULT_BASE_LEAD_TIME: int = int(os.getenv("DEFAULT_BASE_LEAD_TIME", "7"))
