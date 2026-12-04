"""Unit tests for data ingestion pipeline (src/data/ingest.py).

Uses small, temporary in-memory/on-disk CSV fixtures.
Does not require an internet connection or external dataset.
"""

from pathlib import Path
import pytest
import pandas as pd

from src.data.ingest import ingest_sales_data, validate_raw_dataframe, IngestionSummary


@pytest.fixture
def sample_raw_transactions_csv(tmp_path: Path) -> Path:
    """Create a temporary raw transactions CSV with multiple records, returns, and duplicate dates."""
    csv_file = tmp_path / "raw_transactions.csv"
    data = """InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice,CustomerID,Country
536365,SKU_A,WHITE HANGING HEART,6,2021-01-01 08:26,2.50,17850,United Kingdom
536365,SKU_A,WHITE HANGING HEART,4,2021-01-01 09:15,2.50,17850,United Kingdom
536366,SKU_B,LANTERN METAL,10,2021-01-01 10:00,3.00,17851,United Kingdom
536367,SKU_A,WHITE HANGING HEART,5,2021-01-02 12:00,2.50,17852,United Kingdom
C536368,SKU_A,RETURN ITEM,-2,2021-01-02 14:00,2.50,17852,United Kingdom
536369,POST,POSTAGE FEE,1,2021-01-02 15:00,15.00,17853,United Kingdom
"""
    csv_file.write_text(data, encoding="utf-8")
    return csv_file


def test_ingestion_canonical_schema_and_aggregation(sample_raw_transactions_csv: Path, tmp_path: Path) -> None:
    """Verify raw transactions are converted to canonical daily rows with summed quantities."""
    output_csv = tmp_path / "daily_sales.csv"
    daily_df, summary = ingest_sales_data(
        input_path=sample_raw_transactions_csv,
        output_path=output_csv,
    )

    # Output file was created
    assert output_csv.exists()
    assert isinstance(summary, IngestionSummary)

    # Canonical columns present
    expected_cols = ["sku_id", "sale_date", "units_sold", "unit_price", "is_imputed_zero"]
    assert list(daily_df.columns) == expected_cols

    # SKU_A on 2021-01-01 should have 6 + 4 = 10 units aggregated to a single row
    sku_a_jan1 = daily_df[(daily_df["sku_id"] == "SKU_A") & (daily_df["sale_date"].astype(str) == "2021-01-01")]
    assert len(sku_a_jan1) == 1
    assert sku_a_jan1["units_sold"].iloc[0] == 10.0
    assert sku_a_jan1["unit_price"].iloc[0] == 2.50
    assert sku_a_jan1["is_imputed_zero"].iloc[0] is False or sku_a_jan1["is_imputed_zero"].iloc[0] == 0


def test_ingestion_filters_non_product_codes(sample_raw_transactions_csv: Path, tmp_path: Path) -> None:
    """Verify postage and administrative SKUs (e.g. POST) are filtered and logged."""
    output_csv = tmp_path / "daily_sales.csv"
    daily_df, summary = ingest_sales_data(
        input_path=sample_raw_transactions_csv,
        output_path=output_csv,
        filter_non_product_skus=True,
    )

    # POST should be filtered out
    assert "POST" not in daily_df["sku_id"].values
    assert summary.non_product_records_count == 1


def test_ingestion_negative_quantities_audited(sample_raw_transactions_csv: Path, tmp_path: Path) -> None:
    """Verify returns (Quantity < 0) are audited in summary and not silently converted to zero."""
    output_csv = tmp_path / "daily_sales.csv"
    daily_df, summary = ingest_sales_data(
        input_path=sample_raw_transactions_csv,
        output_path=output_csv,
    )

    # Negative return record C536368 was audited
    assert summary.negative_records_count == 1
    assert summary.negative_units_total == 2.0

    # Retained units_sold must strictly be positive
    assert (daily_df["units_sold"] > 0).all()


def test_ingestion_raw_file_unmodified(sample_raw_transactions_csv: Path, tmp_path: Path) -> None:
    """Verify raw source file is never modified or overwritten during ingestion."""
    initial_bytes = sample_raw_transactions_csv.read_bytes()
    output_csv = tmp_path / "daily_sales.csv"

    ingest_sales_data(sample_raw_transactions_csv, output_csv)

    post_bytes = sample_raw_transactions_csv.read_bytes()
    assert initial_bytes == post_bytes, "Raw file must remain strictly immutable"


def test_ingestion_deterministic_output(sample_raw_transactions_csv: Path, tmp_path: Path) -> None:
    """Verify two runs on identical input produce bit-for-bit identical DataFrame."""
    out1 = tmp_path / "out1.csv"
    out2 = tmp_path / "out2.csv"

    df1, _ = ingest_sales_data(sample_raw_transactions_csv, out1)
    df2, _ = ingest_sales_data(sample_raw_transactions_csv, out2)

    pd.testing.assert_frame_equal(df1, df2)


def test_ingestion_empty_file_error(tmp_path: Path) -> None:
    """Verify empty raw file raises an informative ValueError."""
    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="empty and contains no records"):
        ingest_sales_data(empty_csv, tmp_path / "out.csv")


def test_ingestion_missing_columns_error(tmp_path: Path) -> None:
    """Verify missing required mapped columns raises an informative ValueError."""
    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text("InvoiceNo,Description\n1,Test\n", encoding="utf-8")

    with pytest.raises(ValueError, match="missing required mapped columns"):
        ingest_sales_data(bad_csv, tmp_path / "out.csv")


def test_ingestion_invalid_dates_handling(tmp_path: Path) -> None:
    """Verify unparseable dates raise error if all invalid."""
    bad_dates_csv = tmp_path / "bad_dates.csv"
    bad_dates_csv.write_text(
        "StockCode,Quantity,InvoiceDate,UnitPrice\n"
        "SKU1,5,NOT_A_DATE,10.0\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="failed date parsing"):
        ingest_sales_data(bad_dates_csv, tmp_path / "out.csv")
