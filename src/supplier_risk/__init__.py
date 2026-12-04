"""Supplier communication risk analysis and parsing module.

Adheres strictly to ARCHITECTURE.md §8.1 and §13:
- Deterministic regex & keyword message parsing.
- Three-tier status classification: CONFIRMED_DELAY, POTENTIAL_DISRUPTION, NORMAL_STATUS.
- Lead-time variance selection (empirical historical vs configured risk-tier fallback).
- Controlled synthetic message generator for Policy C experiments.
- SQLite database persistence with synthetic ground-truth isolation.
"""

from typing import Any

from src.supplier_risk.models import (
    RiskStatus,
    SupplierRiskSignal,
    SyntheticMessageRecord,
    VarianceSelectionResult,
)

__all__ = [
    "RiskStatus",
    "SupplierRiskSignal",
    "VarianceSelectionResult",
    "SyntheticMessageRecord",
    "SupplierMessageParser",
    "ParsedMessageResult",
    "parse_supplier_message",
    "SupplierRiskClassifier",
    "classify_supplier_message",
    "select_lead_time_variance",
    "MIN_HISTORICAL_SHIPMENT_OBSERVATIONS",
    "SyntheticSupplierMessageGenerator",
    "insert_supplier_message",
    "get_supplier_messages",
    "ensure_supplier_exists",
]


def __getattr__(name: str) -> Any:
    """Lazy-load module components to support clean CLI execution without runpy warnings."""
    if name in ("SupplierMessageParser", "ParsedMessageResult", "parse_supplier_message"):
        from src.supplier_risk import parser
        return getattr(parser, name)
    if name in ("SupplierRiskClassifier", "classify_supplier_message"):
        from src.supplier_risk import classifier
        return getattr(classifier, name)
    if name in ("select_lead_time_variance", "MIN_HISTORICAL_SHIPMENT_OBSERVATIONS"):
        from src.supplier_risk import variance
        return getattr(variance, name)
    if name in ("SyntheticSupplierMessageGenerator",):
        from src.supplier_risk import synthetic_generator
        return getattr(synthetic_generator, name)
    if name in ("insert_supplier_message", "get_supplier_messages", "ensure_supplier_exists"):
        from src.data import db
        return getattr(db, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
