"""Unit tests for synthetic message generation and database persistence.

Adheres strictly to Prompt 5 Sections 6, 7, and 8:
- Tests deterministic reproducibility with identical random seeds.
- Proves synthetic ground truth is NOT passed to the parser as an input feature.
- Validates is_synthetic provenance flags.
- Tests SQLite database persistence and retrieval preserving original text, parsed status, and ground truth.
"""

from datetime import date
from pathlib import Path
import pytest

from src.data.db import get_supplier_messages, init_database, insert_supplier_message
from src.supplier_risk.classifier import classify_supplier_message
from src.supplier_risk.models import RiskStatus
from src.supplier_risk.synthetic_generator import SyntheticSupplierMessageGenerator


@pytest.fixture
def temp_db(tmp_path: Path) -> Path:
    db_file = tmp_path / "test_supplier_inventory.db"
    init_database(db_file)
    return db_file


# =============================================================================
# 1. Determinism and Reproducibility
# =============================================================================


def test_deterministic_synthetic_generation_with_identical_seeds() -> None:
    """Test two generators initialized with identical seeds produce identical message batches."""
    gen1 = SyntheticSupplierMessageGenerator(seed=42)
    gen2 = SyntheticSupplierMessageGenerator(seed=42)

    suppliers = ["SUP_01", "SUP_02"]
    dates = [date(2021, 6, 1), date(2021, 6, 2)]

    batch1 = gen1.generate_batch(suppliers, dates)
    batch2 = gen2.generate_batch(suppliers, dates)

    assert len(batch1) == len(batch2)
    for r1, r2 in zip(batch1, batch2):
        assert r1.message_id == r2.message_id
        assert r1.supplier_id == r2.supplier_id
        assert r1.sent_date == r2.sent_date
        assert r1.message_text == r2.message_text
        assert r1.ground_truth_status == r2.ground_truth_status
        assert r1.ground_truth_delay_days == r2.ground_truth_delay_days
        assert r1.is_synthetic is True


# =============================================================================
# 2. Separation of Hidden Ground Truth from Visible Parser Input
# =============================================================================


def test_synthetic_ground_truth_not_passed_to_parser() -> None:
    """Test that parser does NOT have access to latent ground-truth delay for disruptions.

    For POTENTIAL_DISRUPTION, the true latent delay may be e.g. 3 days in simulation,
    but the message text visible to the parser contains NO numbers.
    The parser must extract reported_delay_days = None!
    """
    gen = SyntheticSupplierMessageGenerator(seed=123)

    # Force a potential disruption with latent delay of 3 days
    synth_record = gen.generate_message(
        supplier_id="SUP_TEST",
        sent_date=date(2021, 6, 1),
        force_status=RiskStatus.POTENTIAL_DISRUPTION,
        force_delay_days=3,
    )

    # Check synthetic record properties
    assert synth_record.ground_truth_status == RiskStatus.POTENTIAL_DISRUPTION
    assert synth_record.ground_truth_delay_days == 3  # Latent simulation truth
    assert synth_record.is_synthetic is True

    # Check visible text DOES NOT contain the number 3 or any digit
    assert "3" not in synth_record.message_text

    # Feed ONLY the visible text into the parser / classifier
    signal = classify_supplier_message(
        message_text=synth_record.message_text,
        supplier_id=synth_record.supplier_id,
        message_id=synth_record.message_id,
        message_date=synth_record.sent_date,
        is_synthetic=synth_record.is_synthetic,
    )

    # Parser MUST classify as POTENTIAL_DISRUPTION with reported_delay_days = None!
    assert signal.status == RiskStatus.POTENTIAL_DISRUPTION
    assert signal.reported_delay_days is None
    assert signal.is_delay_confirmed is False
    assert signal.is_synthetic is True


# =============================================================================
# 3. Database Persistence and Retrieval
# =============================================================================


def test_database_persistence_and_retrieval(temp_db: Path) -> None:
    """Test storing and retrieving supplier messages in SQLite.

    Preserves difference between:
    - Original message text
    - Parsed risk status & extracted delay
    - Latent simulation ground truth
    """
    # 1. Insert a confirmed delay message
    msg_id_1 = insert_supplier_message(
        supplier_id="SUP_ALPHA",
        sent_date=date(2021, 6, 1),
        message_text="Shipment delayed by 4 days due to weather.",
        risk_status="CONFIRMED_DELAY",
        extracted_delay_days=4,
        evidence_snippet="Shipment delayed by 4 days due to weather.",
        is_synthetic=True,
        ground_truth_delay_days=4,
        confidence_score=1.0,
        lead_time_variance=0.0,
        variance_source="NONE",
        db_path=temp_db,
    )
    assert msg_id_1 > 0

    # 2. Insert a potential disruption message
    msg_id_2 = insert_supplier_message(
        supplier_id="SUP_ALPHA",
        sent_date=date(2021, 6, 2),
        message_text="Port congestion may affect shipment schedules.",
        risk_status="POTENTIAL_DISRUPTION",
        extracted_delay_days=None,
        evidence_snippet="Port congestion may affect shipment schedules.",
        is_synthetic=True,
        ground_truth_delay_days=2,  # Latent simulation truth!
        confidence_score=0.95,
        lead_time_variance=4.0,
        variance_source="CONFIGURED_EXPERIMENTAL_TIER",
        db_path=temp_db,
    )
    assert msg_id_2 > 0

    # 3. Query all messages for SUP_ALPHA
    retrieved = get_supplier_messages(supplier_id="SUP_ALPHA", db_path=temp_db)
    assert len(retrieved) == 2

    rec1 = retrieved[0]
    assert rec1["supplier_id"] == "SUP_ALPHA"
    assert rec1["sent_date"] == "2021-06-01"
    assert rec1["risk_status"] == "CONFIRMED_DELAY"
    assert rec1["extracted_delay_days"] == 4
    assert rec1["ground_truth_delay_days"] == 4
    assert rec1["is_synthetic"] == 1

    rec2 = retrieved[1]
    assert rec2["supplier_id"] == "SUP_ALPHA"
    assert rec2["sent_date"] == "2021-06-02"
    assert rec2["risk_status"] == "POTENTIAL_DISRUPTION"
    assert rec2["extracted_delay_days"] is None  # Extracted is None!
    assert rec2["ground_truth_delay_days"] == 2  # Latent ground truth preserved!
    assert rec2["lead_time_variance"] == 4.0
    assert rec2["variance_source"] == "CONFIGURED_EXPERIMENTAL_TIER"


def test_synthetic_csv_export(tmp_path: Path) -> None:
    """Test exporting synthetic messages to CSV."""
    gen = SyntheticSupplierMessageGenerator(seed=99)
    records = gen.generate_batch(["SUP_A"], [date(2021, 6, 1), date(2021, 6, 2)])

    csv_path = tmp_path / "test_synth.csv"
    exported_path = SyntheticSupplierMessageGenerator.save_to_csv(records, csv_path)

    assert exported_path.exists()
    assert exported_path.stat().st_size > 0


# =============================================================================
# 4. Prompt 5.1 Additions: Truncated Poisson and UNCLASSIFIED DB Persistence
# =============================================================================


def test_truncated_poisson_distribution_support() -> None:
    """Test that all synthetic potential disruptions have ground truth strictly in [1, 6].

    Verifies rejection sampling of Poisson(lam=2.0) truncated to support [1, 6].
    """
    gen = SyntheticSupplierMessageGenerator(seed=42)
    sample_delays = []

    for i in range(500):
        rec = gen.generate_message(
            supplier_id=f"SUP_{i % 5}",
            sent_date=date(2021, 6, 1),
            force_status=RiskStatus.POTENTIAL_DISRUPTION,
        )
        assert rec.ground_truth_delay_days is not None
        assert 1 <= rec.ground_truth_delay_days <= 6
        sample_delays.append(rec.ground_truth_delay_days)

    # Check that minimum is >= 1, maximum is <= 6
    assert min(sample_delays) >= 1
    assert max(sample_delays) <= 6
    # Check that we observed multiple distinct values in [1, 6]
    unique_vals = set(sample_delays)
    assert len(unique_vals) >= 4  # Should easily hit 1, 2, 3, 4, etc.


def test_unclassified_database_persistence_and_retrieval(temp_db: Path) -> None:
    """Test storing and retrieving UNCLASSIFIED messages in SQLite.

    Ensures UNCLASSIFIED messages are preserved with extracted_delay_days = None,
    risk_status = 'UNCLASSIFIED', and lead_time_variance > 0.0 to prevent zero-risk assumption.
    """
    msg_id = insert_supplier_message(
        supplier_id="SUP_BETA",
        sent_date=date(2021, 6, 3),
        message_text="Thank you for your order. We appreciate your business.",
        risk_status="UNCLASSIFIED",
        extracted_delay_days=None,
        evidence_snippet="",
        is_synthetic=False,
        ground_truth_delay_days=None,
        confidence_score=0.0,
        lead_time_variance=4.0,
        variance_source="CONFIGURED_EXPERIMENTAL_TIER",
        db_path=temp_db,
    )
    assert msg_id > 0

    records = get_supplier_messages(supplier_id="SUP_BETA", db_path=temp_db)
    assert len(records) == 1
    rec = records[0]
    assert rec["supplier_id"] == "SUP_BETA"
    assert rec["risk_status"] == "UNCLASSIFIED"
    assert rec["extracted_delay_days"] is None
    assert rec["lead_time_variance"] == 4.0
    assert rec["variance_source"] == "CONFIGURED_EXPERIMENTAL_TIER"


