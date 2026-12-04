"""Supplier risk classification and structured signal synthesis.

Adheres strictly to ARCHITECTURE.md §8.1, §13.2, §13.4 and Prompt 5 Section 4:
- Combines deterministic parsing with lead-time variance selection.
- Produces fully validated SupplierRiskSignal instances.
- Maintains strict auditability and classification rationale.
- Guarantees zero generative hallucinations and zero invented delays.
"""

from __future__ import annotations

from datetime import date
from typing import Optional, Sequence, Union

from src.supplier_risk.models import RiskStatus, SupplierRiskSignal
from src.supplier_risk.parser import ParsedMessageResult, SupplierMessageParser
from src.supplier_risk.variance import select_lead_time_variance


class SupplierRiskClassifier:
    """Classifies supplier correspondence and attaches appropriate uncertainty parameters."""

    def __init__(self, parser: Optional[SupplierMessageParser] = None) -> None:
        self.parser: SupplierMessageParser = parser or SupplierMessageParser()

    def classify(
        self,
        message_text: str,
        supplier_id: str,
        message_id: str,
        message_date: date,
        historical_lead_times: Optional[Sequence[float | int]] = None,
        nominal_lead_time: int = 7,
        risk_tier: str = "MODERATE",
        custom_tier_variance: Optional[float] = None,
        is_synthetic: bool = False,
    ) -> SupplierRiskSignal:
        """Classify a supplier message and return a structured SupplierRiskSignal.

        Parameters
        ----------
        message_text : str
            Visible text of the message received from supplier.
        supplier_id : str
            Identifier of the supplier.
        message_id : str
            Unique identifier for the message.
        message_date : date
            Date the message was sent / logged.
        historical_lead_times : Optional[Sequence[float | int]]
            Observed historical lead times (days) for this supplier (N >= 5 to compute variance).
        nominal_lead_time : int
            Base nominal lead time L_0 in days.
        risk_tier : str
            Configured experimental tier ('LOW', 'MODERATE', 'SEVERE') for potential disruptions.
        custom_tier_variance : Optional[float]
            Explicit override variance in days^2 for testing.
        is_synthetic : bool
            True if the message originated from the synthetic simulation generator.

        Returns
        -------
        SupplierRiskSignal
            Validated data contract matching ARCHITECTURE.md §8.1.
        """
        # 1. Deterministic text parsing
        parsed: ParsedMessageResult = self.parser.parse(message_text)

        # 2. Select lead-time variance based on parsed status and historical data
        var_result = select_lead_time_variance(
            status=parsed.status,
            historical_lead_times=historical_lead_times,
            nominal_lead_time=nominal_lead_time,
            risk_tier=risk_tier,
            custom_tier_variance=custom_tier_variance,
        )

        # 3. Construct and validate immutable signal
        return SupplierRiskSignal(
            supplier_id=str(supplier_id),
            message_id=str(message_id),
            message_date=message_date,
            status=parsed.status,
            reported_delay_days=parsed.reported_delay_days,
            is_delay_confirmed=parsed.is_delay_confirmed,
            lead_time_variance=var_result.variance,
            variance_source=var_result.source,
            evidence_text=parsed.evidence_sentence,
            confidence_score=parsed.confidence_score,
            is_synthetic=is_synthetic,
        )


def classify_supplier_message(
    message_text: str,
    supplier_id: str = "SUPPLIER_01",
    message_id: str = "MSG_001",
    message_date: Optional[date] = None,
    historical_lead_times: Optional[Sequence[float | int]] = None,
    nominal_lead_time: int = 7,
    risk_tier: str = "MODERATE",
    custom_tier_variance: Optional[float] = None,
    is_synthetic: bool = False,
) -> SupplierRiskSignal:
    """Functional convenience wrapper for SupplierRiskClassifier."""
    classifier = SupplierRiskClassifier()
    return classifier.classify(
        message_text=message_text,
        supplier_id=supplier_id,
        message_id=message_id,
        message_date=message_date or date.today(),
        historical_lead_times=historical_lead_times,
        nominal_lead_time=nominal_lead_time,
        risk_tier=risk_tier,
        custom_tier_variance=custom_tier_variance,
        is_synthetic=is_synthetic,
    )
