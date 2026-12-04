"""Data contracts and enumerations for supplier delivery risk analysis.

Adheres strictly to ARCHITECTURE.md §8.1 and Prompt 5 Section 3:
- RiskStatus: CONFIRMED_DELAY, POTENTIAL_DISRUPTION, NORMAL_STATUS.
- SupplierRiskSignal: Immutable structured signal container.
- VarianceSelectionResult: Structured container for lead-time variance selection.
- SyntheticMessageRecord: Container separating visible text from latent simulation truth.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum
import math
from typing import Any, Optional


class RiskStatus(str, Enum):
    """Categorical classification of supplier logistics messages.

    Matches Prompt 5 Objective and ARCHITECTURE.md §13.2:
    - CONFIRMED_DELAY: Explicit, positive delay duration is confirmed in days.
    - POTENTIAL_DISRUPTION: Qualitative risk warning without a confirmed numerical delay.
    - NORMAL_STATUS: Shipment proceeding as scheduled, or risk reported as resolved/negated.
    - UNCLASSIFIED: No recognized risk or normal-status triggers detected.
    """

    CONFIRMED_DELAY = "CONFIRMED_DELAY"
    POTENTIAL_DISRUPTION = "POTENTIAL_DISRUPTION"
    NORMAL_STATUS = "NORMAL_STATUS"
    UNCLASSIFIED = "UNCLASSIFIED"

    @classmethod
    def _missing_(cls, value: object) -> Any:
        """Handle legacy aliases (e.g., 'NORMAL' from ARCHITECTURE.md §8.1)."""
        if isinstance(value, str):
            norm = value.strip().upper()
            if norm in ("NORMAL", "NORMAL_STATUS"):
                return cls.NORMAL_STATUS
            if norm in ("CONFIRMED_DELAY", "DELAY_CONFIRMED", "DELAY"):
                return cls.CONFIRMED_DELAY
            if norm in ("POTENTIAL_DISRUPTION", "DISRUPTION", "WARNING"):
                return cls.POTENTIAL_DISRUPTION
            if norm in ("UNCLASSIFIED", "UNKNOWN", "AMBIGUOUS"):
                return cls.UNCLASSIFIED
        return super()._missing_(value)


# Alias for backwards compatibility with ARCHITECTURE.md §8.1 code block
RiskStatus.NORMAL = RiskStatus.NORMAL_STATUS  # type: ignore[attr-defined]


@dataclass(frozen=True)
class VarianceSelectionResult:
    """Structured result of lead-time variance selection."""

    variance: float  # In days^2
    source: str  # "EMPIRICAL_HISTORICAL", "CONFIGURED_EXPERIMENTAL_TIER", or "NONE"
    sample_size: int  # Number of historical observations used (0 if tier/none)
    details: str  # Human-readable provenance description


@dataclass(frozen=True)
class SupplierRiskSignal:
    """Immutable payload representing parsed supplier risk information.

    Adheres strictly to ARCHITECTURE.md §8.1 and Prompt 5 Section 3.
    """

    supplier_id: str
    message_id: str
    message_date: date
    status: RiskStatus
    reported_delay_days: Optional[int]
    is_delay_confirmed: bool
    lead_time_variance: float  # in days^2
    variance_source: str  # "EMPIRICAL_HISTORICAL", "CONFIGURED_EXPERIMENTAL_TIER", or "NONE"
    evidence_text: str
    confidence_score: float  # [0.0, 1.0]
    is_synthetic: bool = False

    def __post_init__(self) -> None:
        """Enforce strict invariant guarantees across statuses."""
        # Ensure status is an instance of RiskStatus
        object.__setattr__(self, "status", RiskStatus(self.status))

        # Confidence score validation
        if not math.isfinite(self.confidence_score) or not (0.0 <= self.confidence_score <= 1.0):
            raise ValueError(
                f"confidence_score must be a finite float in [0.0, 1.0], got {self.confidence_score}"
            )

        # Evidence text must not be empty
        if not self.evidence_text or not self.evidence_text.strip():
            raise ValueError("evidence_text must not be empty.")

        # Variance validation
        if not math.isfinite(self.lead_time_variance) or self.lead_time_variance < 0.0:
            raise ValueError(
                f"lead_time_variance must be finite and >= 0.0, got {self.lead_time_variance}"
            )

        valid_sources = {"EMPIRICAL_HISTORICAL", "CONFIGURED_EXPERIMENTAL_TIER", "NONE"}
        if self.variance_source not in valid_sources:
            raise ValueError(
                f"variance_source must be one of {valid_sources}, got '{self.variance_source}'"
            )

        # Status-specific invariant checks
        if self.status == RiskStatus.CONFIRMED_DELAY:
            if self.reported_delay_days is None or self.reported_delay_days <= 0:
                raise ValueError(
                    f"CONFIRMED_DELAY requires reported_delay_days > 0, got {self.reported_delay_days}"
                )
            if not self.is_delay_confirmed:
                raise ValueError("CONFIRMED_DELAY requires is_delay_confirmed == True")
            if self.lead_time_variance != 0.0:
                raise ValueError(
                    f"CONFIRMED_DELAY must have lead_time_variance == 0.0, got {self.lead_time_variance}"
                )
            if self.variance_source != "NONE":
                raise ValueError(
                    f"CONFIRMED_DELAY must have variance_source == 'NONE', got '{self.variance_source}'"
                )

        elif self.status == RiskStatus.POTENTIAL_DISRUPTION:
            if self.reported_delay_days is not None:
                raise ValueError(
                    f"POTENTIAL_DISRUPTION must have reported_delay_days == None (no invented delay), "
                    f"got {self.reported_delay_days}"
                )
            if self.is_delay_confirmed:
                raise ValueError("POTENTIAL_DISRUPTION requires is_delay_confirmed == False")
            if self.lead_time_variance <= 0.0:
                raise ValueError(
                    f"POTENTIAL_DISRUPTION requires positive lead_time_variance > 0.0, "
                    f"got {self.lead_time_variance}"
                )
            if self.variance_source not in ("EMPIRICAL_HISTORICAL", "CONFIGURED_EXPERIMENTAL_TIER"):
                raise ValueError(
                    f"POTENTIAL_DISRUPTION requires variance_source from historical or tier, "
                    f"got '{self.variance_source}'"
                )

        elif self.status == RiskStatus.NORMAL_STATUS:
            if self.reported_delay_days != 0:
                raise ValueError(
                    f"NORMAL_STATUS requires reported_delay_days == 0, got {self.reported_delay_days}"
                )
            if self.is_delay_confirmed:
                raise ValueError("NORMAL_STATUS requires is_delay_confirmed == False")
            if self.lead_time_variance != 0.0:
                raise ValueError(
                    f"NORMAL_STATUS requires lead_time_variance == 0.0, got {self.lead_time_variance}"
                )
            if self.variance_source != "NONE":
                raise ValueError(
                    f"NORMAL_STATUS requires variance_source == 'NONE', got '{self.variance_source}'"
                )

        elif self.status == RiskStatus.UNCLASSIFIED:
            if self.reported_delay_days is not None:
                raise ValueError(
                    f"UNCLASSIFIED requires reported_delay_days == None (no confirmed delay duration), "
                    f"got {self.reported_delay_days}"
                )
            if self.is_delay_confirmed:
                raise ValueError("UNCLASSIFIED requires is_delay_confirmed == False")
            if self.lead_time_variance <= 0.0:
                raise ValueError(
                    f"UNCLASSIFIED requires positive lead_time_variance > 0.0 to prevent downstream "
                    f"inventory decisions from assuming zero supplier risk, got {self.lead_time_variance}"
                )
            if self.variance_source not in ("EMPIRICAL_HISTORICAL", "CONFIGURED_EXPERIMENTAL_TIER"):
                raise ValueError(
                    f"UNCLASSIFIED requires variance_source from historical or tier, "
                    f"got '{self.variance_source}'"
                )

    def to_dict(self) -> dict[str, Any]:
        """Convert signal to dictionary representation."""
        return {
            "supplier_id": self.supplier_id,
            "message_id": self.message_id,
            "message_date": self.message_date.isoformat(),
            "status": self.status.value,
            "reported_delay_days": self.reported_delay_days,
            "is_delay_confirmed": self.is_delay_confirmed,
            "lead_time_variance": round(self.lead_time_variance, 4),
            "variance_source": self.variance_source,
            "evidence_text": self.evidence_text,
            "confidence_score": round(self.confidence_score, 4),
            "is_synthetic": self.is_synthetic,
        }


@dataclass(frozen=True)
class SyntheticMessageRecord:
    """Container for synthetic messages separating visible text from latent ground truth.

    Adheres strictly to Prompt 5 Section 6:
    - Visible message_text contains NO numerical delay for potential disruptions.
    - ground_truth_delay_days is latent for simulation tracking only and never passed to the parser.
    """

    message_id: str
    supplier_id: str
    sent_date: date
    message_text: str  # Visible text passed into the parser
    ground_truth_status: RiskStatus  # Latent simulation state
    ground_truth_delay_days: int  # Latent true delay (0 if normal)
    sku_id: Optional[str] = None
    is_synthetic: bool = True

    def to_dict(self) -> dict[str, Any]:
        """Convert record to dictionary representation."""
        return {
            "message_id": self.message_id,
            "supplier_id": self.supplier_id,
            "sku_id": self.sku_id,
            "sent_date": self.sent_date.isoformat(),
            "message_text": self.message_text,
            "ground_truth_status": self.ground_truth_status.value,
            "ground_truth_delay_days": self.ground_truth_delay_days,
            "is_synthetic": self.is_synthetic,
        }
