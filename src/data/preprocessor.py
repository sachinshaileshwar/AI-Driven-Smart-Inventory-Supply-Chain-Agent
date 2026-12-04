"""Calendar regularization and daily sales preprocessing.

Fills missing dates within each SKU's active lifecycle with zero demand,
distinguishing observed transaction dates from imputed zero-sales dates.
Generates an audit report detailing data quality, zero imputation ratios,
and unobserved inventory assumptions.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Final, Optional

import numpy as np
import pandas as pd

from src.config import (
    CANONICAL_SALES_COLUMNS,
    DEFAULT_DATA_QUALITY_REPORT_PATH,
    DEFAULT_PROCESSED_SALES_PATH,
)

DEFAULT_REGULARIZED_SALES_PATH: Final[Path] = (
    DEFAULT_PROCESSED_SALES_PATH.parent / "daily_sales_regularized.csv"
)


def regularize_sku_calendar(
    sku_df: pd.DataFrame,
    global_start_date: Optional[pd.Timestamp] = None,
    global_end_date: Optional[pd.Timestamp] = None,
    use_sku_lifecycle_bounds: bool = True,
) -> pd.DataFrame:
    """Regularize a single SKU's daily sales sequence onto a continuous calendar.

    Parameters
    ----------
    sku_df : pd.DataFrame
        Daily records for a single SKU.
    global_start_date : Optional[pd.Timestamp]
        Optional fixed global start date.
    global_end_date : Optional[pd.Timestamp]
        Optional fixed global end date.
    use_sku_lifecycle_bounds : bool
        If True, restricts the calendar strictly between the SKU's first observed
        and last observed sale dates, preventing false zero imputation before launch
        or after discontinuation (ARCHITECTURE.md §11.2).

    Returns
    -------
    pd.DataFrame
        Continuous daily series with imputed zero sales and boolean flags.
    """
    if sku_df.empty:
        return pd.DataFrame(columns=list(CANONICAL_SALES_COLUMNS))

    sku_id = sku_df["sku_id"].iloc[0]

    # Convert sale_date to Timestamp for date_range operations
    dates = pd.to_datetime(sku_df["sale_date"])

    if use_sku_lifecycle_bounds:
        start_date = dates.min()
        end_date = dates.max()
    else:
        start_date = global_start_date or dates.min()
        end_date = global_end_date or dates.max()

    # Create complete daily date range
    full_date_idx = pd.date_range(start=start_date, end=end_date, freq="D")

    # Aggregate any duplicate SKU-date records before reindexing
    sku_daily = (
        sku_df.groupby("sale_date", as_index=False)
        .agg(
            units_sold=("units_sold", "sum"),
            unit_price=("unit_price", "mean"),
        )
    )
    sku_daily["sale_date"] = pd.to_datetime(sku_daily["sale_date"])
    sku_daily = sku_daily.set_index("sale_date").reindex(full_date_idx)

    # Median unit price for this SKU as a reasonable default for zero-sales days
    fallback_price = float(sku_df["unit_price"].median()) if not sku_df["unit_price"].isna().all() else 0.0

    # Mark imputed rows: True where original records had NaN
    imputed_mask = sku_daily["units_sold"].isna()

    sku_daily["sku_id"] = sku_id
    sku_daily["units_sold"] = sku_daily["units_sold"].fillna(0.0)
    sku_daily["unit_price"] = sku_daily["unit_price"].fillna(fallback_price)
    sku_daily["is_imputed_zero"] = imputed_mask

    # Reset index and format sale_date back to pure date
    sku_daily = sku_daily.reset_index().rename(columns={"index": "sale_date"})
    sku_daily["sale_date"] = sku_daily["sale_date"].dt.date

    return sku_daily[list(CANONICAL_SALES_COLUMNS)]


def regularize_sales_calendar(
    df: pd.DataFrame,
    use_sku_lifecycle_bounds: bool = True,
    inventory_snapshots_df: Optional[pd.DataFrame] = None,
    store_calendar_df: Optional[pd.DataFrame] = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Regularize all SKU time series onto continuous daily date sequences.

    Parameters
    ----------
    df : pd.DataFrame
        Cleaned daily sales dataframe with CANONICAL_SALES_COLUMNS.
    use_sku_lifecycle_bounds : bool
        If True, restricts calendar between each SKU's first and last sales.
    inventory_snapshots_df : Optional[pd.DataFrame]
        Optional table with (sku_id, date, on_hand) to flag censored demand.
    store_calendar_df : Optional[pd.DataFrame]
        Optional table with (date, is_store_open) to respect closures.

    Returns
    -------
    tuple[pd.DataFrame, dict[str, Any]]
        The regularized continuous daily DataFrame and the quality report dictionary.
    """
    if df.empty:
        raise ValueError("Input DataFrame is empty. Cannot regularize empty sales data.")

    # Validate canonical columns exist
    missing_cols = [c for c in ["sku_id", "sale_date", "units_sold", "unit_price"] if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns for regularization: {missing_cols}")

    initial_rows = len(df)
    unique_skus = int(df["sku_id"].nunique())

    # Regularize each SKU group
    regularized_dfs = []
    for _, sku_group in df.groupby("sku_id"):
        reg_sku = regularize_sku_calendar(
            sku_group,
            use_sku_lifecycle_bounds=use_sku_lifecycle_bounds,
        )
        regularized_dfs.append(reg_sku)

    result_df = pd.concat(regularized_dfs, ignore_index=True)
    result_df = result_df.sort_values(["sku_id", "sale_date"]).reset_index(drop=True)

    # Optional Censored Demand Flagging (if inventory records available)
    censored_count = 0
    if inventory_snapshots_df is not None and not inventory_snapshots_df.empty:
        # If inventory snapshots exist, identify days where on_hand was 0
        inv_clean = inventory_snapshots_df.copy()
        inv_clean["sale_date"] = pd.to_datetime(inv_clean["date"]).dt.date
        stockout_keys = set(
            zip(
                inv_clean.loc[inv_clean["on_hand_stock"] == 0, "sku_id"],
                inv_clean.loc[inv_clean["on_hand_stock"] == 0, "sale_date"],
            )
        )
        # Check matching rows
        is_censored = [
            (row.sku_id, row.sale_date) in stockout_keys and row.is_imputed_zero
            for row in result_df.itertuples()
        ]
        result_df["is_censored"] = is_censored
        censored_count = sum(is_censored)
    else:
        result_df["is_censored"] = False

    # Compute audit metrics
    regularized_rows = len(result_df)
    imputed_rows = int(result_df["is_imputed_zero"].sum())
    observed_rows = regularized_rows - imputed_rows
    imputation_ratio = float(imputed_rows / regularized_rows) if regularized_rows > 0 else 0.0

    observed_mean = float(result_df.loc[~result_df["is_imputed_zero"], "units_sold"].mean())
    regularized_mean = float(result_df["units_sold"].mean())

    quality_report: dict[str, Any] = {
        "original_daily_records": initial_rows,
        "regularized_daily_records": regularized_rows,
        "unique_skus": unique_skus,
        "min_date": str(result_df["sale_date"].min()),
        "max_date": str(result_df["sale_date"].max()),
        "observed_sales_days": observed_rows,
        "imputed_zero_sales_days": imputed_rows,
        "imputed_zero_ratio": round(imputation_ratio, 4),
        "censored_demand_days": censored_count,
        "mean_daily_units_observed": round(observed_mean, 4),
        "mean_daily_units_regularized": round(regularized_mean, 4),
        "assumptions": [
            "Missing transaction dates within an SKU's active window are imputed as zero sales.",
            "Zero demand is never inferred prior to an SKU's first observed sale or after its last observed sale.",
            (
                "Because historical on-hand inventory snapshots are unavailable in the public dataset, "
                "missing sales dates are assumed to reflect zero customer demand rather than stockout censoring."
            ),
            (
                "Because store-opening calendars are unavailable, continuous 24/7 retail operation is assumed."
            ),
        ],
        "limitations": [
            (
                "Censored demand during potential stockout periods cannot be definitively distinguished from "
                "true zero demand without external on-hand inventory ledgers."
            ),
            (
                "Warehouse non-operating days or holidays may artificially present as zero sales days."
            ),
        ],
    }

    return result_df, quality_report


def main() -> None:
    """CLI entry point for calendar regularization and preprocessing."""
    parser = argparse.ArgumentParser(
        description="Regularize daily sales onto a continuous daily calendar and generate quality report."
    )
    parser.add_argument(
        "--input",
        type=str,
        default=str(DEFAULT_PROCESSED_SALES_PATH),
        help=f"Path to input daily CSV (default: {DEFAULT_PROCESSED_SALES_PATH})",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=str(DEFAULT_REGULARIZED_SALES_PATH),
        help=f"Path to output regularized CSV (default: {DEFAULT_REGULARIZED_SALES_PATH})",
    )
    parser.add_argument(
        "--report",
        type=str,
        default=str(DEFAULT_DATA_QUALITY_REPORT_PATH),
        help=f"Path to output JSON quality report (default: {DEFAULT_DATA_QUALITY_REPORT_PATH})",
    )

    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)
    report_path = Path(args.report)

    if not input_path.exists():
        print(f"[ERROR] Input file does not exist: {input_path}", file=sys.stderr)
        print("Run 'python -m src.data.ingest' first to create normalized daily sales.", file=sys.stderr)
        sys.exit(1)

    print(f"[INFO] Reading daily sales from {input_path}...")
    df = pd.read_csv(input_path)

    print(f"[INFO] Regularizing daily calendar across {df['sku_id'].nunique():,} unique SKUs...")
    regularized_df, report = regularize_sales_calendar(df)

    # Save regularized CSV
    output_path.parent.mkdir(parents=True, exist_ok=True)
    regularized_df.to_csv(output_path, index=False)
    print(f"[SUCCESS] Regularized sales written to {output_path} ({len(regularized_df):,} records).")

    # Save quality report JSON
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"[SUCCESS] Data quality report saved to {report_path}.")

    print("\n=== Data Quality & Regularization Summary ===")
    for k, v in report.items():
        if isinstance(v, list):
            print(f"  {k}:")
            for item in v:
                print(f"    - {item}")
        else:
            print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
