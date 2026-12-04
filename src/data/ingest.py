"""Data ingestion and normalization pipeline.

Converts raw transaction-level or daily sales datasets into a canonical,
validated internal schema (sku_id, sale_date, units_sold, unit_price, is_imputed_zero).
Aggregates multiple intraday transactions to one record per SKU per calendar day.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import io
import json
from pathlib import Path
import sys
from typing import Any, Final, Optional
import urllib.request

import numpy as np
import pandas as pd

from src.config import (
    CANONICAL_SALES_COLUMNS,
    DEFAULT_PROCESSED_SALES_PATH,
    DEFAULT_RAW_ONLINE_RETAIL_PATH,
)

# Verified public mirror URL for UCI Online Retail dataset
ONLINE_RETAIL_UCI_CSV_URL: Final[str] = (
    "https://raw.githubusercontent.com/guipsamora/pandas_exercises/master/"
    "07_Visualization/Online_Retail/Online_Retail.csv"
)

# Source-to-canonical column mapping for UCI Online Retail
DEFAULT_ONLINE_RETAIL_MAPPING: Final[dict[str, str]] = {
    "StockCode": "sku_id",
    "InvoiceDate": "sale_date",
    "Quantity": "units_sold",
    "UnitPrice": "unit_price",
}

# Administrative non-product codes common in retail transaction ledgers
NON_PRODUCT_SKU_PATTERNS: Final[tuple[str, ...]] = (
    "POST",
    "D",
    "DOT",
    "M",
    "BANK CHARGES",
    "AMAZONFEE",
    "CRUK",
    "DCGSS",
    "S",
)


@dataclass(frozen=True)
class IngestionSummary:
    """Audit summary produced by the ingestion process."""

    raw_records_count: int
    cleaned_transactions_count: int
    daily_aggregated_records_count: int
    unique_skus_count: int
    min_date: str
    max_date: str
    negative_records_count: int
    negative_units_total: float
    invalid_date_count: int
    non_product_records_count: int
    output_path: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def download_raw_dataset(
    url: str = ONLINE_RETAIL_UCI_CSV_URL,
    target_path: Path = DEFAULT_RAW_ONLINE_RETAIL_PATH,
    timeout_seconds: int = 60,
) -> Path:
    """Download a verified public raw dataset to data/raw/ if not already present.

    Requires an explicit opt-in call and does not run automatically on import.
    """
    target_path.parent.mkdir(parents=True, exist_ok=True)
    if target_path.exists() and target_path.stat().st_size > 0:
        print(f"[INFO] Raw dataset already exists at {target_path} ({target_path.stat().st_size:,} bytes).")
        return target_path

    print(f"[INFO] Downloading raw dataset from {url} to {target_path}...")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (AI-Inventory-Agent/1.0)"})
    with urllib.request.urlopen(req, timeout=timeout_seconds) as response:
        content = response.read()

    target_path.write_bytes(content)
    print(f"[SUCCESS] Downloaded {len(content):,} bytes to {target_path}.")
    return target_path


def validate_raw_dataframe(
    df: pd.DataFrame,
    column_mapping: dict[str, str],
) -> None:
    """Validate that the raw input DataFrame contains all mapped required columns."""
    if df.empty:
        raise ValueError("Input file or DataFrame is empty and contains no records.")

    missing_cols = [src_col for src_col in column_mapping.keys() if src_col not in df.columns]
    if missing_cols:
        raise ValueError(
            f"Input dataset is missing required mapped columns: {missing_cols}. "
            f"Available columns are: {list(df.columns)}"
        )


def ingest_sales_data(
    input_path: Path | str,
    output_path: Path | str = DEFAULT_PROCESSED_SALES_PATH,
    column_mapping: Optional[dict[str, str]] = None,
    filter_non_product_skus: bool = True,
    encoding: str = "latin1",
) -> tuple[pd.DataFrame, IngestionSummary]:
    """Ingest, validate, clean, and aggregate raw sales transactions.

    Parameters
    ----------
    input_path : Path | str
        Path to raw CSV file.
    output_path : Path | str
        Destination path for normalized daily CSV.
    column_mapping : Optional[dict[str, str]]
        Mapping from raw columns to canonical names: sku_id, sale_date, units_sold, unit_price.
    filter_non_product_skus : bool
        If True, filters out non-inventory administrative codes (postage, bank charges).
    encoding : str
        File encoding (default 'latin1' compatible with Online Retail).

    Returns
    -------
    tuple[pd.DataFrame, IngestionSummary]
        The cleaned, aggregated daily sales DataFrame and the audit summary.
    """
    input_path = Path(input_path).resolve()
    output_path = Path(output_path).resolve()

    if not input_path.exists():
        raise FileNotFoundError(f"Raw dataset file not found at: {input_path}")

    # Explicit check for 0-byte or empty file
    if input_path.stat().st_size == 0:
        raise ValueError("Input file or DataFrame is empty and contains no records.")

    try:
        # Use default Online Retail mapping if none provided
        if column_mapping is None:
            # Check if already canonical
            sample = pd.read_csv(input_path, nrows=5, encoding=encoding)
            if all(col in sample.columns for col in ["sku_id", "sale_date", "units_sold", "unit_price"]):
                column_mapping = {
                    "sku_id": "sku_id",
                    "sale_date": "sale_date",
                    "units_sold": "units_sold",
                    "unit_price": "unit_price",
                }
            else:
                column_mapping = DEFAULT_ONLINE_RETAIL_MAPPING

        raw_df = pd.read_csv(input_path, encoding=encoding, low_memory=False)
    except pd.errors.EmptyDataError:
        raise ValueError("Input file or DataFrame is empty and contains no records.")

    validate_raw_dataframe(raw_df, column_mapping)

    raw_count = len(raw_df)

    # Work on a copy with mapped columns
    work_df = raw_df[list(column_mapping.keys())].rename(columns=column_mapping).copy()

    # 1. Parse dates strictly
    parsed_dates = pd.to_datetime(work_df["sale_date"], errors="coerce")
    invalid_dates_mask = parsed_dates.isna()
    invalid_date_count = int(invalid_dates_mask.sum())

    if invalid_date_count == len(work_df):
        raise ValueError(
            f"All {len(work_df)} records in column '{column_mapping.get('sale_date', 'sale_date')}' "
            "failed date parsing."
        )

    # Drop unparseable dates if any
    work_df = work_df.loc[~invalid_dates_mask].copy()
    work_df["sale_date"] = parsed_dates[~invalid_dates_mask].dt.date

    # 2. Clean SKU IDs
    work_df["sku_id"] = work_df["sku_id"].astype(str).str.strip()
    work_df = work_df[work_df["sku_id"] != ""].copy()

    # Filter out administrative codes if enabled
    non_product_count = 0
    if filter_non_product_skus:
        non_product_mask = work_df["sku_id"].str.upper().isin(NON_PRODUCT_SKU_PATTERNS)
        non_product_count = int(non_product_mask.sum())
        work_df = work_df[~non_product_mask].copy()

    # 3. Numeric conversion of units and prices
    work_df["units_sold"] = pd.to_numeric(work_df["units_sold"], errors="coerce")
    work_df["unit_price"] = pd.to_numeric(work_df["unit_price"], errors="coerce")

    # Drop missing quantity/price rows
    work_df = work_df.dropna(subset=["units_sold", "unit_price"]).copy()

    # 4. Audit negative quantities (cancellations/returns)
    # In retail transactions, negative quantities represent returns or cancellations.
    # Rather than silently converting to zero, we audit and exclude them from consumer demand.
    negative_mask = work_df["units_sold"] < 0
    negative_records_count = int(negative_mask.sum())
    negative_units_total = float(abs(work_df.loc[negative_mask, "units_sold"].sum()))

    # Retain strictly valid positive purchase demand
    valid_transactions = work_df[work_df["units_sold"] > 0].copy()

    # Retain non-negative unit prices
    valid_transactions = valid_transactions[valid_transactions["unit_price"] >= 0.0].copy()

    cleaned_trans_count = len(valid_transactions)
    if cleaned_trans_count == 0:
        raise ValueError("No positive transaction records remain after cleaning.")

    # 5. Aggregate transactions to daily SKU level
    # Calculate revenue = units * price for weighted average unit price
    valid_transactions["transaction_revenue"] = (
        valid_transactions["units_sold"] * valid_transactions["unit_price"]
    )

    daily_agg = (
        valid_transactions.groupby(["sku_id", "sale_date"], as_index=False)
        .agg(
            units_sold=("units_sold", "sum"),
            total_revenue=("transaction_revenue", "sum"),
        )
    )

    # Compute weighted average unit price; fallback to 0.0 if units == 0
    daily_agg["unit_price"] = np.where(
        daily_agg["units_sold"] > 0,
        daily_agg["total_revenue"] / daily_agg["units_sold"],
        0.0,
    )
    daily_agg["unit_price"] = daily_agg["unit_price"].round(4)
    daily_agg = daily_agg.drop(columns=["total_revenue"])

    # Add imputation flag (False for empirical observations)
    daily_agg["is_imputed_zero"] = False

    # Sort deterministically
    daily_agg = daily_agg.sort_values(["sku_id", "sale_date"]).reset_index(drop=True)

    # Enforce canonical column order
    daily_agg = daily_agg[list(CANONICAL_SALES_COLUMNS)]

    # 6. Save normalized output (never overwrite raw input)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    daily_agg.to_csv(output_path, index=False)

    summary = IngestionSummary(
        raw_records_count=raw_count,
        cleaned_transactions_count=cleaned_trans_count,
        daily_aggregated_records_count=len(daily_agg),
        unique_skus_count=int(daily_agg["sku_id"].nunique()),
        min_date=str(daily_agg["sale_date"].min()),
        max_date=str(daily_agg["sale_date"].max()),
        negative_records_count=negative_records_count,
        negative_units_total=negative_units_total,
        invalid_date_count=invalid_date_count,
        non_product_records_count=non_product_count,
        output_path=str(output_path),
    )

    return daily_agg, summary


def main() -> None:
    """CLI entry point for data ingestion."""
    parser = argparse.ArgumentParser(
        description="Ingest and normalize raw retail sales transactions to canonical daily sales."
    )
    parser.add_argument(
        "--input",
        "--raw-path",
        dest="input",
        type=str,
        default=str(DEFAULT_RAW_ONLINE_RETAIL_PATH),
        help=f"Path to raw input CSV (default: {DEFAULT_RAW_ONLINE_RETAIL_PATH})",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=str(DEFAULT_PROCESSED_SALES_PATH),
        help=f"Path to processed daily CSV (default: {DEFAULT_PROCESSED_SALES_PATH})",
    )
    parser.add_argument(
        "--download",
        action="store_true",
        help="Download verified public raw dataset to data/raw/ before ingestion.",
    )
    parser.add_argument(
        "--download-url",
        type=str,
        default=ONLINE_RETAIL_UCI_CSV_URL,
        help="URL to download raw dataset from (used only with --download).",
    )

    args = parser.parse_args()

    input_file = Path(args.input)
    output_file = Path(args.output)

    if args.download or not input_file.exists():
        if args.download or input_file == DEFAULT_RAW_ONLINE_RETAIL_PATH:
            print("[INFO] Target input raw file not found locally or --download specified.")
            download_raw_dataset(args.download_url, input_file)
        else:
            print(f"[ERROR] Input file does not exist: {input_file}", file=sys.stderr)
            sys.exit(1)

    print(f"[INFO] Ingesting sales data from {input_file}...")
    try:
        _, summary = ingest_sales_data(input_file, output_file)
        print("\n=== Ingestion Audit Summary ===")
        for key, val in summary.to_dict().items():
            print(f"  {key}: {val}")
        print(f"\n[SUCCESS] Normalized daily sales written to: {output_file}")
    except Exception as exc:
        print(f"[ERROR] Ingestion failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
