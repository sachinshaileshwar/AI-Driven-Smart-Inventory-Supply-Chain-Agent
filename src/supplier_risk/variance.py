"""Lead-time variance selection logic for supplier risk assessment.

Adheres strictly to ARCHITECTURE.md §13.4 and Prompt 5 Section 5:
- Distinguishes empirical historical variance from configured experimental tiers.
- Selection priority:
  1. Primary: Historical shipment lead times (N >= 5) around nominal lead time L_0:
     sigma_{L, empirical}^2 = (1 / (N - 1)) * sum((L_i - L_0)^2)  [days^2]
  2. Fallback: Configured experimental risk tier from src/config.py:
     - LOW: 1.0 days^2 (sigma_L = 1.0 day)
     - MODERATE (default): 4.0 days^2 (sigma_L = 2.0 days)
     - SEVERE: 9.0 days^2 (sigma_L = 3.0 days)
  3. Non-disruption status: Returns 0.0 days^2 with source "NONE".
- Units: days^2.
"""

from __future__ import annotations

from typing import Optional, Sequence, Union
import numpy as np

from src.config import (
    DISRUPTION_TIER_LOW_VARIANCE,
    DISRUPTION_TIER_MODERATE_VARIANCE,
    DISRUPTION_TIER_SEVERE_VARIANCE,
)
from src.supplier_risk.models import RiskStatus, VarianceSelectionResult

# Minimum historical deliveries required to trust empirical variance
MIN_HISTORICAL_SHIPMENT_OBSERVATIONS: int = 5


def select_lead_time_variance(
    status: RiskStatus,
    historical_lead_times: Optional[Sequence[float | int]] = None,
    nominal_lead_time: int = 7,
    risk_tier: str = "MODERATE",
    custom_tier_variance: Optional[float] = None,
) -> VarianceSelectionResult:
    """Select lead-time variance (sigma_L^2 in days^2) and record its provenance.

    Parameters
    ----------
    status : RiskStatus
        Parsed risk status of the message.
    historical_lead_times : Optional[Sequence[float | int]]
        Past recorded lead times for this supplier (days). Must have >= 5 entries to use.
    nominal_lead_time : int
        Base contracted lead time L_0 in days (default: 7).
    risk_tier : str
        Configured risk tier ('LOW', 'MODERATE', or 'SEVERE') used when historical records < 5.
    custom_tier_variance : Optional[float]
        Explicit experimental override for testing (in days^2).

    Returns
    -------
    VarianceSelectionResult
        Contains variance value, source string, sample size, and provenance details.
    """
    status_enum = RiskStatus(status)

    # 1. Confirmed delay or normal status: variance is strictly 0.0
    if status_enum in (RiskStatus.CONFIRMED_DELAY, RiskStatus.NORMAL_STATUS):
        return VarianceSelectionResult(
            variance=0.0,
            source="NONE",
            sample_size=0,
            details=f"Lead-time variance is 0.0 for status '{status_enum.value}'.",
        )

    # 2. Priority 1: Empirical historical delivery variance (N >= 5)
    # Applies to POTENTIAL_DISRUPTION and UNCLASSIFIED
    if historical_lead_times is not None:
        valid_lead_times = [
            float(x) for x in historical_lead_times if x is not None and np.isfinite(x)
        ]
        n = len(valid_lead_times)
        if n >= MIN_HISTORICAL_SHIPMENT_OBSERVATIONS:
            # Architecture Approved Formula (ARCHITECTURE.md §13.4):
            # sigma_{L, empirical}^2 = (1 / (N - 1)) * sum((L_i - L_0)^2) [days^2]
            # Note: This computes the mean squared deviation around nominal lead time L_0
            # (with Bessel's correction N - 1) rather than around the sample mean bar{L}.
            # In supply chain control, this ensures systematic delays relative to the contracted
            # baseline L_0 are penalized as operational lead-time risk rather than normalized.
            deviations_sq = [(lt - float(nominal_lead_time)) ** 2 for lt in valid_lead_times]
            empirical_var = sum(deviations_sq) / float(n - 1)
            if not np.isfinite(empirical_var) or empirical_var < 0.0:
                raise ValueError(f"Computed invalid empirical variance: {empirical_var}")

            status_context = (
                "potential disruption"
                if status_enum == RiskStatus.POTENTIAL_DISRUPTION
                else "unclassified message (preventing zero-risk assumption)"
            )
            return VarianceSelectionResult(
                variance=float(round(empirical_var, 4)),
                source="EMPIRICAL_HISTORICAL",
                sample_size=n,
                details=(
                    f"Computed empirical lead-time variance from N={n} historical shipments "
                    f"relative to nominal lead time L_0={nominal_lead_time} days for {status_context}."
                ),
            )

    # 3. Priority 2: Configured experimental risk tier fallback
    if custom_tier_variance is not None:
        if not np.isfinite(custom_tier_variance) or custom_tier_variance <= 0.0:
            raise ValueError(
                f"custom_tier_variance must be finite and positive, got {custom_tier_variance}"
            )
        return VarianceSelectionResult(
            variance=float(round(custom_tier_variance, 4)),
            source="CONFIGURED_EXPERIMENTAL_TIER",
            sample_size=len(historical_lead_times or []),
            details=f"Selected custom experimental fallback variance ({custom_tier_variance} days^2).",
        )

    tier_key = risk_tier.strip().upper()
    if tier_key == "LOW":
        tier_var = DISRUPTION_TIER_LOW_VARIANCE  # 1.0 days^2
    elif tier_key == "SEVERE":
        tier_var = DISRUPTION_TIER_SEVERE_VARIANCE  # 9.0 days^2
    elif tier_key == "MODERATE":
        tier_var = DISRUPTION_TIER_MODERATE_VARIANCE  # 4.0 days^2
    else:
        raise ValueError(
            f"Unknown risk_tier '{risk_tier}'. Expected 'LOW', 'MODERATE', or 'SEVERE'."
        )

    reason = (
        "potential disruption"
        if status_enum == RiskStatus.POTENTIAL_DISRUPTION
        else "unclassified message to prevent assuming zero supplier risk"
    )
    return VarianceSelectionResult(
        variance=float(tier_var),
        source="CONFIGURED_EXPERIMENTAL_TIER",
        sample_size=len(historical_lead_times or []),
        details=(
            f"Insufficient historical shipments (N={len(historical_lead_times or [])} < "
            f"{MIN_HISTORICAL_SHIPMENT_OBSERVATIONS}); selected configured experimental risk tier "
            f"'{tier_key}' ({tier_var} days^2) for {reason}."
        ),
    )
