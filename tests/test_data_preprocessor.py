"""Unit tests for calendar regularization and preprocessing (src/data/preprocessor.py)."""

from datetime import date
from pathlib import Path
import pytest
import pandas as pd

from src.data.preprocessor import (
    regularize_sales_calendar,
    regularize_sku_calendar,
)


@pytest.fixture
def sample_cleaned_daily_sales() -> pd.DataFrame:
    """Create a sample daily sales DataFrame with gaps in dates for two SKUs."""
    records = [
        # SKU_1 active from Jan 1 to Jan 5, with missing Jan 2, Jan 4
        {"sku_id": "SKU_1", "sale_date": date(2021, 1, 1), "units_sold": 5.0, "unit_price": 10.0, "is_imputed_zero": False},
        {"sku_id": "SKU_1", "sale_date": date(2021, 1, 3), "units_sold": 8.0, "unit_price": 10.0, "is_imputed_zero": False},
        {"sku_id": "SKU_1", "sale_date": date(2021, 1, 5), "units_sold": 2.0, "unit_price": 10.0, "is_imputed_zero": False},
        # SKU_2 active from Jan 3 to Jan 4, with no gaps
        {"sku_id": "SKU_2", "sale_date": date(2021, 1, 3), "units_sold": 15.0, "unit_price": 20.0, "is_imputed_zero": False},
        {"sku_id": "SKU_2", "sale_date": date(2021, 1, 4), "units_sold": 12.0, "unit_price": 20.0, "is_imputed_zero": False},
    ]
    return pd.DataFrame(records)


def test_regularization_fills_active_gaps(sample_cleaned_daily_sales: pd.DataFrame) -> None:
    """Verify missing dates within the active window are filled with 0.0 units and is_imputed_zero=True."""
    regularized_df, report = regularize_sales_calendar(sample_cleaned_daily_sales)

    sku1_records = regularized_df[regularized_df["sku_id"] == "SKU_1"].sort_values("sale_date")
    # Jan 1 to Jan 5 = 5 days
    assert len(sku1_records) == 5

    # Check observed days (Jan 1, 3, 5)
    jan1 = sku1_records[sku1_records["sale_date"] == date(2021, 1, 1)].iloc[0]
    assert jan1["units_sold"] == 5.0
    assert jan1["is_imputed_zero"] is False or jan1["is_imputed_zero"] == 0

    # Check imputed gap days (Jan 2, 4)
    jan2 = sku1_records[sku1_records["sale_date"] == date(2021, 1, 2)].iloc[0]
    assert jan2["units_sold"] == 0.0
    assert jan2["unit_price"] == 10.0
    assert jan2["is_imputed_zero"] is True or jan2["is_imputed_zero"] == 1

    jan4 = sku1_records[sku1_records["sale_date"] == date(2021, 1, 4)].iloc[0]
    assert jan4["units_sold"] == 0.0
    assert jan4["is_imputed_zero"] is True or jan4["is_imputed_zero"] == 1


def test_no_imputation_outside_sku_lifecycle(sample_cleaned_daily_sales: pd.DataFrame) -> None:
    """Verify SKU_2 (active Jan 3-4) has no dates created for Jan 1, Jan 2, or Jan 5."""
    regularized_df, _ = regularize_sales_calendar(sample_cleaned_daily_sales)

    sku2_records = regularized_df[regularized_df["sku_id"] == "SKU_2"]
    dates = list(sku2_records["sale_date"])

    # Must only contain Jan 3 and Jan 4
    assert len(dates) == 2
    assert dates == [date(2021, 1, 3), date(2021, 1, 4)]
    assert date(2021, 1, 1) not in dates
    assert date(2021, 1, 5) not in dates


def test_quality_report_metadata(sample_cleaned_daily_sales: pd.DataFrame) -> None:
    """Verify generated data quality report contains required audit metrics, assumptions, and limitations."""
    _, report = regularize_sales_calendar(sample_cleaned_daily_sales)

    assert report["original_daily_records"] == 5
    assert report["regularized_daily_records"] == 7  # 5 original + 2 imputed for SKU_1
    assert report["imputed_zero_sales_days"] == 2
    assert report["observed_sales_days"] == 5
    assert report["unique_skus"] == 2
    assert "assumptions" in report and len(report["assumptions"]) > 0
    assert "limitations" in report and len(report["limitations"]) > 0


def test_censored_demand_flagging_with_inventory() -> None:
    """Verify dates with stockout inventory are flagged as censored demand when snapshots are provided."""
    sales_df = pd.DataFrame([
        {"sku_id": "SKU_1", "sale_date": date(2021, 1, 1), "units_sold": 5.0, "unit_price": 10.0, "is_imputed_zero": False},
        {"sku_id": "SKU_1", "sale_date": date(2021, 1, 3), "units_sold": 5.0, "unit_price": 10.0, "is_imputed_zero": False},
    ])
    # Inventory snapshot shows stockout on Jan 2
    inv_df = pd.DataFrame([
        {"sku_id": "SKU_1", "date": "2021-01-02", "on_hand_stock": 0},
    ])

    regularized_df, report = regularize_sales_calendar(sales_df, inventory_snapshots_df=inv_df)
    jan2_row = regularized_df[regularized_df["sale_date"] == date(2021, 1, 2)].iloc[0]

    assert bool(jan2_row["is_imputed_zero"]) is True
    assert bool(jan2_row["is_censored"]) is True
    assert report["censored_demand_days"] == 1
