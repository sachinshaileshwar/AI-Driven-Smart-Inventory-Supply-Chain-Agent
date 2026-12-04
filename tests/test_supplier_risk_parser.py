"""Unit tests for deterministic supplier message parsing.

Adheres strictly to Prompt 5 Sections 2 and 8:
- Explicit confirmed delay extraction across multiple phrasing variations.
- Isolation of delay duration from unrelated numbers (quantities, order IDs).
- Strict handling of negations and resolved disruptions.
- Potential disruption trigger detection with zero invented delay durations.
- Sentence-level evidence retention and mixed-message precedence.
- Parser idempotency and determinism.
"""

import pytest

from src.supplier_risk.models import RiskStatus
from src.supplier_risk.parser import SupplierMessageParser, parse_supplier_message


@pytest.fixture
def parser() -> SupplierMessageParser:
    return SupplierMessageParser()


# =============================================================================
# 1. Confirmed Delay Extraction & Phrasing Variations
# =============================================================================


def test_explicit_confirmed_delay_extraction(parser: SupplierMessageParser) -> None:
    """Test extracting explicit delay duration, status, and evidence sentence."""
    text = "Shipment delayed by 3 days due to carrier rescheduling."
    res = parser.parse(text)

    assert res.status == RiskStatus.CONFIRMED_DELAY
    assert res.reported_delay_days == 3
    assert res.is_delay_confirmed is True
    assert res.evidence_sentence == text
    assert res.confidence_score == 1.0
    assert "3 days" in res.explanation


def test_multiple_delay_durations_and_wording_variations(parser: SupplierMessageParser) -> None:
    """Test various sentence structures and duration magnitudes."""
    test_cases = [
        ("Delivery is postponed by 2 days.", 2, False),
        ("The order will arrive 4 days later than expected.", 4, False),
        ("Dispatch has been delayed for 5 working days.", 5, True),
        ("There is a delay of 1 day on the consignment.", 1, False),
        ("Shipment postponed for 7 days.", 7, False),
        ("Order delayed 6 days due to technical issues.", 6, False),
        ("We anticipate a 3-day delay before shipping.", 3, False),
        ("Consignment delayed by 10 business days.", 10, True),
    ]

    for msg, expected_days, expected_biz in test_cases:
        res = parser.parse(msg)
        assert res.status == RiskStatus.CONFIRMED_DELAY, f"Failed on: {msg}"
        assert res.reported_delay_days == expected_days, f"Expected {expected_days} in: {msg}"
        assert res.is_delay_confirmed is True
        assert res.is_business_days is expected_biz


# =============================================================================
# 2. Isolation of Delay Duration from Unrelated Numbers
# =============================================================================


def test_messages_containing_unrelated_numbers(parser: SupplierMessageParser) -> None:
    """Test parser does NOT confuse order IDs, quantities, or prices with delay days."""
    msg1 = "Order #98765 for 400 units of SKU 21212 has been delayed by 3 days."
    res1 = parser.parse(msg1)
    assert res1.status == RiskStatus.CONFIRMED_DELAY
    assert res1.reported_delay_days == 3  # NOT 98765, 400, or 21212

    msg2 = "Invoice 54321 for 1000 items is progressing on schedule."
    res2 = parser.parse(msg2)
    assert res2.status == RiskStatus.NORMAL_STATUS
    assert res2.reported_delay_days == 0
    assert res2.is_delay_confirmed is False

    msg3 = "We shipped 50 units on 2021-05-10. Delivery postponed by 1 day."
    res3 = parser.parse(msg3)
    assert res3.status == RiskStatus.CONFIRMED_DELAY
    assert res3.reported_delay_days == 1


# =============================================================================
# 3. Negated Statements and Resolved Disruptions
# =============================================================================


def test_negated_delay_statements(parser: SupplierMessageParser) -> None:
    """Test statements negating delay are classified as NORMAL_STATUS, not CONFIRMED_DELAY."""
    negated_messages = [
        "Shipment is not delayed.",
        "There is no delay with your shipment.",
        "The order is not delayed by 3 days; it was dispatched on time.",
        "We do not anticipate any delay with this delivery.",
        "No disruptions or delays are expected for this batch.",
        "The shipment is progressing without delay.",
    ]

    for msg in negated_messages:
        res = parser.parse(msg)
        assert res.status == RiskStatus.NORMAL_STATUS, f"Negation failed for: {msg}"
        assert res.reported_delay_days == 0
        assert res.is_delay_confirmed is False


def test_resolved_disruption_messages(parser: SupplierMessageParser) -> None:
    """Test resolved disruptions are classified as NORMAL_STATUS with 0 delay."""
    resolved_messages = [
        "Port congestion has been resolved and deliveries are back on schedule.",
        "Customs inspection is completed without issues; order dispatched.",
        "The transport strike has ended and operations have resumed.",
        "The supply bottleneck was cleared yesterday.",
    ]

    for msg in resolved_messages:
        res = parser.parse(msg)
        assert res.status == RiskStatus.NORMAL_STATUS, f"Resolved failed for: {msg}"
        assert res.reported_delay_days == 0
        assert res.is_delay_confirmed is False


# =============================================================================
# 4. Potential Disruptions & No Arbitrary Delay Invariant
# =============================================================================


def test_potential_disruption_classification_and_no_arbitrary_delay(
    parser: SupplierMessageParser,
) -> None:
    """Test qualitative disruption warnings are classified without inventing delays."""
    disruption_messages = [
        "Port congestion may affect shipment schedules.",
        "Severe weather could disrupt transportation.",
        "Customs inspection may delay dispatch.",
        "Our facility is experiencing a supply bottleneck.",
        "A transport strike is expected next week.",
        "Raw material shortages are causing supply chain disruptions.",
    ]

    for msg in disruption_messages:
        res = parser.parse(msg)
        assert res.status == RiskStatus.POTENTIAL_DISRUPTION, f"Failed on: {msg}"
        # CRITICAL ARCHITECTURAL INVARIANT: reported_delay_days MUST be None!
        assert res.reported_delay_days is None, f"Invented delay for: {msg}"
        assert res.is_delay_confirmed is False
        assert res.evidence_sentence == msg


# =============================================================================
# 5. Normal Status Classification
# =============================================================================


def test_normal_status_classification(parser: SupplierMessageParser) -> None:
    """Test standard operational updates are classified as NORMAL_STATUS."""
    normal_messages = [
        "Your order has been dispatched.",
        "Shipment is on schedule.",
        "Delivery is expected on time.",
        "The order is currently in transit.",
        "All goods have shipped without issues.",
    ]

    for msg in normal_messages:
        res = parser.parse(msg)
        assert res.status == RiskStatus.NORMAL_STATUS, f"Failed on: {msg}"
        assert res.reported_delay_days == 0
        assert res.is_delay_confirmed is False


# =============================================================================
# 6. Mixed Messages, Precedence, and Evidence Retention
# =============================================================================


def test_mixed_messages_precedence_and_evidence_retention(
    parser: SupplierMessageParser,
) -> None:
    """Test precedence rules and exact sentence retention in multi-sentence text."""
    # 1. Confirmed delay overrides normal greeting
    msg1 = (
        "Order #5512 has been processed. "
        "Shipment delayed by 4 days due to localized flooding. "
        "We apologize for the inconvenience."
    )
    res1 = parser.parse(msg1)
    assert res1.status == RiskStatus.CONFIRMED_DELAY
    assert res1.reported_delay_days == 4
    assert res1.is_delay_confirmed is True
    assert res1.evidence_sentence == "Shipment delayed by 4 days due to localized flooding."

    # 2. Qualitative warning overrides normal greeting
    msg2 = (
        "Your package is currently in transit. "
        "Port congestion may affect shipment schedules later this week."
    )
    res2 = parser.parse(msg2)
    assert res2.status == RiskStatus.POTENTIAL_DISRUPTION
    assert res2.reported_delay_days is None
    assert (
        res2.evidence_sentence
        == "Port congestion may affect shipment schedules later this week."
    )


# =============================================================================
# 7. Determinism and Idempotency
# =============================================================================


def test_repeated_parser_execution_returning_identical_results(
    parser: SupplierMessageParser,
) -> None:
    """Test parsing the exact same input repeatedly yields bit-identical outputs."""
    msg = "Order delayed by 2 days due to weather."
    first_res = parser.parse(msg)
    for _ in range(10):
        next_res = parser.parse(msg)
        assert first_res == next_res


# =============================================================================
# 8. Prompt 5.1 Corrections: Clause-Level Negation & Unclassified Status
# =============================================================================


def test_prompt_5_1_clause_negation_and_resolved_scenarios(
    parser: SupplierMessageParser,
) -> None:
    """Verify the specific clause-level negation and resolution cases from Prompt 5.1."""
    # Case A: Mixed clause with negated disruption but unnegated confirmed delay
    # "No disruption is expected, but shipment is delayed by 3 days." -> CONFIRMED_DELAY
    msg_a = "No disruption is expected, but shipment is delayed by 3 days."
    res_a = parser.parse(msg_a)
    assert res_a.status == RiskStatus.CONFIRMED_DELAY
    assert res_a.reported_delay_days == 3
    assert res_a.is_delay_confirmed is True

    # Case B: Negated delay combined with on-schedule confirmation
    # "Shipment is not delayed, and delivery remains on schedule." -> NORMAL_STATUS
    msg_b = "Shipment is not delayed, and delivery remains on schedule."
    res_b = parser.parse(msg_b)
    assert res_b.status == RiskStatus.NORMAL_STATUS
    assert res_b.reported_delay_days == 0
    assert res_b.is_delay_confirmed is False

    # Case C: Resolved disruption via 'no longer affecting'
    # "Port congestion is no longer affecting shipments." -> NORMAL_STATUS
    msg_c = "Port congestion is no longer affecting shipments."
    res_c = parser.parse(msg_c)
    assert res_c.status == RiskStatus.NORMAL_STATUS
    assert res_c.reported_delay_days == 0
    assert res_c.is_delay_confirmed is False


def test_unclassified_messages_do_not_default_to_normal(
    parser: SupplierMessageParser,
) -> None:
    """Test messages without risk or normal indicators produce UNCLASSIFIED, not NORMAL_STATUS."""
    unknown_messages = [
        "Thank you for contacting customer support.",
        "Please find attached invoice #4001 for account reconciliation.",
        "Our office hours are Monday to Friday 9am to 5pm.",
        "We have received your catalog inquiry.",
    ]

    for msg in unknown_messages:
        res = parser.parse(msg)
        assert res.status == RiskStatus.UNCLASSIFIED, f"Improperly classified: {msg}"
        assert res.reported_delay_days is None
        assert res.is_delay_confirmed is False
        assert res.confidence_score == 0.0

    # Empty text case
    res_empty = parser.parse("")
    assert res_empty.status == RiskStatus.UNCLASSIFIED
    assert res_empty.reported_delay_days is None
    assert res_empty.is_delay_confirmed is False


