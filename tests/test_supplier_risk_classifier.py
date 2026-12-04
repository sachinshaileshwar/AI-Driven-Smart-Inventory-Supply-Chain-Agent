"""Unit tests for SupplierRiskClassifier and lead-time variance selection.

Adheres strictly to Prompt 5 Sections 3, 4, 5, and 8:
- Validates SupplierRiskSignal contract invariants.
- Tests correct is_delay_confirmed semantics across all 3 statuses.
- Tests lead-time variance selection priority (empirical N>=5 vs configured tier fallback).
- Verifies variance units (days^2) and provenance source tagging.
"""

from datetime import date
import math
import pytest

from src.config import (
    DISRUPTION_TIER_LOW_VARIANCE,
    DISRUPTION_TIER_MODERATE_VARIANCE,
    DISRUPTION_TIER_SEVERE_VARIANCE,
)
from src.supplier_risk.classifier import (
    SupplierRiskClassifier,
    classify_supplier_message,
)
from src.supplier_risk.models import RiskStatus, SupplierRiskSignal
from src.supplier_risk.variance import select_lead_time_variance


# =============================================================================
# 1. Lead-Time Variance Selection Tests
# =============================================================================


def test_variance_selection_from_historical_observations() -> None:
    """Test empirical variance calculation when N >= 5 historical records exist.

    Nominal lead time L_0 = 7 days.
    Historical lead times: [7, 9, 8, 7, 10] (N = 5)
    Deviations from L_0 (7): [0, +2, +1, 0, +3]
    Squared deviations: [0, 4, 1, 0, 9] -> sum = 14
    Sample variance (N - 1 = 4): 14 / 4 = 3.50 days^2.
    """
    history = [7, 9, 8, 7, 10]
    res = select_lead_time_variance(
        status=RiskStatus.POTENTIAL_DISRUPTION,
        historical_lead_times=history,
        nominal_lead_time=7,
    )

    assert res.variance == pytest.approx(3.50, abs=1e-4)
    assert res.source == "EMPIRICAL_HISTORICAL"
    assert res.sample_size == 5
    assert "N=5" in res.details


def test_configured_fallback_variance_when_historical_data_unavailable() -> None:
    """Test fallback to configured experimental tiers when historical data has N < 5."""
    # 1. No historical data at all (None) -> Default MODERATE tier (4.0 days^2)
    res_default = select_lead_time_variance(
        status=RiskStatus.POTENTIAL_DISRUPTION,
        historical_lead_times=None,
    )
    assert res_default.variance == DISRUPTION_TIER_MODERATE_VARIANCE  # 4.0
    assert res_default.source == "CONFIGURED_EXPERIMENTAL_TIER"
    assert res_default.sample_size == 0

    # 2. Too few historical records (N = 3 < 5) -> Fallback triggered
    short_history = [7, 8, 9]
    res_short = select_lead_time_variance(
        status=RiskStatus.POTENTIAL_DISRUPTION,
        historical_lead_times=short_history,
        risk_tier="LOW",
    )
    assert res_short.variance == DISRUPTION_TIER_LOW_VARIANCE  # 1.0
    assert res_short.source == "CONFIGURED_EXPERIMENTAL_TIER"
    assert res_short.sample_size == 3

    # 3. Severe tier configured
    res_severe = select_lead_time_variance(
        status=RiskStatus.POTENTIAL_DISRUPTION,
        historical_lead_times=None,
        risk_tier="SEVERE",
    )
    assert res_severe.variance == DISRUPTION_TIER_SEVERE_VARIANCE  # 9.0
    assert res_severe.source == "CONFIGURED_EXPERIMENTAL_TIER"


def test_zero_variance_for_confirmed_delay_and_normal_status() -> None:
    """Test that lead-time variance is strictly 0.0 for CONFIRMED_DELAY and NORMAL_STATUS."""
    history = [7, 9, 8, 7, 10]  # Valid history present, but should be ignored

    res_confirmed = select_lead_time_variance(
        status=RiskStatus.CONFIRMED_DELAY,
        historical_lead_times=history,
    )
    assert res_confirmed.variance == 0.0
    assert res_confirmed.source == "NONE"

    res_normal = select_lead_time_variance(
        status=RiskStatus.NORMAL_STATUS,
        historical_lead_times=history,
    )
    assert res_normal.variance == 0.0
    assert res_normal.source == "NONE"


# =============================================================================
# 2. SupplierRiskSignal Contract & Invariants
# =============================================================================


def test_signal_is_delay_confirmed_semantics_all_statuses() -> None:
    """Test is_delay_confirmed is True ONLY for CONFIRMED_DELAY."""
    today = date(2021, 6, 1)

    # 1. Confirmed delay
    sig_confirmed = classify_supplier_message(
        message_text="Shipment delayed by 4 days.",
        message_date=today,
    )
    assert sig_confirmed.status == RiskStatus.CONFIRMED_DELAY
    assert sig_confirmed.reported_delay_days == 4
    assert sig_confirmed.is_delay_confirmed is True
    assert sig_confirmed.lead_time_variance == 0.0
    assert sig_confirmed.variance_source == "NONE"

    # 2. Potential disruption
    sig_disruption = classify_supplier_message(
        message_text="Severe storm may cause transportation delays.",
        message_date=today,
    )
    assert sig_disruption.status == RiskStatus.POTENTIAL_DISRUPTION
    assert sig_disruption.reported_delay_days is None
    assert sig_disruption.is_delay_confirmed is False
    assert sig_disruption.lead_time_variance > 0.0
    assert sig_disruption.variance_source == "CONFIGURED_EXPERIMENTAL_TIER"

    # 3. Normal status
    sig_normal = classify_supplier_message(
        message_text="Your order is in transit and on schedule.",
        message_date=today,
    )
    assert sig_normal.status == RiskStatus.NORMAL_STATUS
    assert sig_normal.reported_delay_days == 0
    assert sig_normal.is_delay_confirmed is False
    assert sig_normal.lead_time_variance == 0.0
    assert sig_normal.variance_source == "NONE"


def test_supplier_risk_signal_contract_validation() -> None:
    """Test SupplierRiskSignal post-init asserts strict invariants."""
    today = date(2021, 6, 1)

    # Error: Confirmed delay with 0 days
    with pytest.raises(ValueError, match="CONFIRMED_DELAY requires reported_delay_days > 0"):
        SupplierRiskSignal(
            supplier_id="SUP_1",
            message_id="M_1",
            message_date=today,
            status=RiskStatus.CONFIRMED_DELAY,
            reported_delay_days=0,
            is_delay_confirmed=True,
            lead_time_variance=0.0,
            variance_source="NONE",
            evidence_text="test",
            confidence_score=1.0,
        )

    # Error: Potential disruption with invented delay days
    with pytest.raises(ValueError, match="POTENTIAL_DISRUPTION must have reported_delay_days == None"):
        SupplierRiskSignal(
            supplier_id="SUP_1",
            message_id="M_1",
            message_date=today,
            status=RiskStatus.POTENTIAL_DISRUPTION,
            reported_delay_days=2,  # INVENTED DELAY!
            is_delay_confirmed=False,
            lead_time_variance=4.0,
            variance_source="CONFIGURED_EXPERIMENTAL_TIER",
            evidence_text="test",
            confidence_score=1.0,
        )

    # Error: Normal status with non-zero delay
    with pytest.raises(ValueError, match="NORMAL_STATUS requires reported_delay_days == 0"):
        SupplierRiskSignal(
            supplier_id="SUP_1",
            message_id="M_1",
            message_date=today,
            status=RiskStatus.NORMAL_STATUS,
            reported_delay_days=1,
            is_delay_confirmed=False,
            lead_time_variance=0.0,
            variance_source="NONE",
            evidence_text="test",
            confidence_score=1.0,
        )


def test_signal_to_dict_serialization() -> None:
    """Test serialization of SupplierRiskSignal to dictionary format."""
    today = date(2021, 6, 1)
    sig = classify_supplier_message(
        message_text="Consignment delayed by 5 days.",
        supplier_id="SUP_ACME",
        message_id="MSG_99",
        message_date=today,
    )
    d = sig.to_dict()
    assert d["supplier_id"] == "SUP_ACME"
    assert d["message_id"] == "MSG_99"
    assert d["message_date"] == "2021-06-01"
    assert d["status"] == "CONFIRMED_DELAY"
    assert d["reported_delay_days"] == 5
    assert d["is_delay_confirmed"] is True
    assert d["lead_time_variance"] == 0.0
    assert d["confidence_score"] == 1.0


# =============================================================================
# 3. Prompt 5.1 UNCLASSIFIED Invariants & Variance Verification
# =============================================================================


def test_unclassified_signal_semantics_and_variance() -> None:
    """Test UNCLASSIFIED messages do NOT yield zero variance or zero delay."""
    today = date(2021, 6, 1)

    sig = classify_supplier_message(
        message_text="Thank you for your business. Please see invoice attached.",
        supplier_id="SUP_UNKNOWN",
        message_id="MSG_UNK_1",
        message_date=today,
    )

    assert sig.status == RiskStatus.UNCLASSIFIED
    assert sig.reported_delay_days is None  # NOT 0!
    assert sig.is_delay_confirmed is False
    # CRITICAL INVARIANT: Lead-time variance must be > 0 so downstream optimization does not assume zero risk
    assert sig.lead_time_variance > 0.0
    assert sig.variance_source == "CONFIGURED_EXPERIMENTAL_TIER"


def test_unclassified_contract_validation() -> None:
    """Test SupplierRiskSignal asserts invariants for UNCLASSIFIED status."""
    today = date(2021, 6, 1)

    # Error: UNCLASSIFIED with reported_delay_days = 0 (forbidden!)
    with pytest.raises(ValueError, match="UNCLASSIFIED requires reported_delay_days == None"):
        SupplierRiskSignal(
            supplier_id="SUP_1",
            message_id="M_1",
            message_date=today,
            status=RiskStatus.UNCLASSIFIED,
            reported_delay_days=0,  # MUST BE None!
            is_delay_confirmed=False,
            lead_time_variance=4.0,
            variance_source="CONFIGURED_EXPERIMENTAL_TIER",
            evidence_text="test",
            confidence_score=0.0,
        )

    # Error: UNCLASSIFIED with lead_time_variance = 0.0 (forbidden!)
    with pytest.raises(ValueError, match="UNCLASSIFIED requires positive lead_time_variance > 0.0"):
        SupplierRiskSignal(
            supplier_id="SUP_1",
            message_id="M_1",
            message_date=today,
            status=RiskStatus.UNCLASSIFIED,
            reported_delay_days=None,
            is_delay_confirmed=False,
            lead_time_variance=0.0,  # Zero variance is forbidden for UNCLASSIFIED!
            variance_source="NONE",
            evidence_text="test",
            confidence_score=0.0,
        )


def test_variance_selection_rejects_invalid_values() -> None:
    """Test select_lead_time_variance rejects negative or non-finite variance."""
    with pytest.raises(ValueError, match="custom_tier_variance must be finite and positive"):
        select_lead_time_variance(
            status=RiskStatus.POTENTIAL_DISRUPTION,
            custom_tier_variance=-2.0,
        )

    with pytest.raises(ValueError, match="custom_tier_variance must be finite and positive"):
        select_lead_time_variance(
            status=RiskStatus.POTENTIAL_DISRUPTION,
            custom_tier_variance=float("nan"),
        )


