"""Experiment runner for chronological demand forecasting benchmark.

Compares Naive, MA7, and Ridge regression across representative retail SKUs.
Outputs reproducible evaluation tables to experiments/results/.
"""

import argparse
from datetime import date, datetime
import json
from pathlib import Path
import sys
from typing import List, Optional
import numpy as np
import pandas as pd

from src.config import (
    DEFAULT_REGULARIZED_SALES_PATH,
    DEFAULT_TEST_END_DATE,
    DEFAULT_TRAIN_END_DATE,
    DEFAULT_VAL_END_DATE,
    EXPERIMENTS_RESULTS_DIR,
    RANDOM_SEED,
)
from src.forecasting.base import BaseForecaster
from src.forecasting.baselines import MA7Forecaster, NaiveForecaster
from src.forecasting.evaluation import (
    EvaluationSummary,
    run_chronological_evaluation_single_sku,
)
from src.forecasting.ml_forecaster import RidgeForecaster


def select_benchmark_skus(
    df: pd.DataFrame,
    top_n: int = 10,
    min_active_days: int = 300,
) -> List[str]:
    """Select representative benchmark SKUs objectively.

    Selection Rule:
    Select top SKUs by total sales volume that possess continuous observation
    history across at least min_active_days (>= 300 days).
    This rule is based purely on data density and volume, strictly before
    evaluating test performance.
    """
    sku_stats = (
        df.groupby("sku_id")
        .agg(
            total_days=("sale_date", "count"),
            total_units=("units_sold", "sum"),
            observed_sales_days=("units_sold", lambda s: (s > 0).sum()),
        )
        .reset_index()
    )

    # Filter for continuous density
    qualified = sku_stats[sku_stats["total_days"] >= min_active_days].copy()
    # Sort by total demand volume
    top_skus = (
        qualified.sort_values(by="total_units", ascending=False)
        .head(top_n)["sku_id"]
        .astype(str)
        .tolist()
    )
    return top_skus


def run_forecasting_benchmark(
    data_path: Path = DEFAULT_REGULARIZED_SALES_PATH,
    results_dir: Path = EXPERIMENTS_RESULTS_DIR,
    top_n_skus: int = 10,
    train_end_str: str = DEFAULT_TRAIN_END_DATE,
    val_end_str: str = DEFAULT_VAL_END_DATE,
    test_end_str: str = DEFAULT_TEST_END_DATE,
) -> dict:
    """Run chronological benchmark across Naive, MA7, and Ridge."""
    if not data_path.exists():
        raise FileNotFoundError(f"Input regularized sales file not found: {data_path}")

    results_dir.mkdir(parents=True, exist_ok=True)

    print(f"[INFO] Loading regularized sales data from {data_path}...")
    df = pd.read_csv(data_path, dtype={"sku_id": str}, low_memory=False)
    df["sale_date"] = pd.to_datetime(df["sale_date"]).dt.date

    train_end = datetime.strptime(train_end_str, "%Y-%m-%d").date()
    val_end = datetime.strptime(val_end_str, "%Y-%m-%d").date()
    test_end = datetime.strptime(test_end_str, "%Y-%m-%d").date()

    selected_skus = select_benchmark_skus(df, top_n=top_n_skus, min_active_days=300)
    print(f"[INFO] Selected {len(selected_skus)} representative benchmark SKUs: {selected_skus}")

    eval_summaries: List[EvaluationSummary] = []

    for sku in selected_skus:
        sku_df = df[df["sku_id"] == sku].copy()
        print(f"\n[INFO] Evaluating SKU: {sku} ({len(sku_df)} total observations)...")

        models: List[BaseForecaster] = [
            NaiveForecaster(horizon_days=7),
            MA7Forecaster(window_size=7, horizon_days=7),
            RidgeForecaster(alpha=1.0, horizon_days=7, min_history_days=28, random_state=RANDOM_SEED),
        ]

        for model in models:
            summary = run_chronological_evaluation_single_sku(
                sku_df=sku_df,
                forecaster=model,
                train_end_date=train_end,
                val_end_date=val_end,
                test_end_date=test_end,
                horizon_days=7,
                stride_days=7,
                target_col="units_sold",
            )
            eval_summaries.append(summary)
            print(
                f"  -> Model {summary.model_name:<7}: Test MAE={summary.overall_mae:.2f}, "
                f"RMSE={summary.overall_rmse:.2f}, Filtered MAPE={summary.overall_filtered_mape:.1f}%, "
                f"Val sigma_e={summary.validation_sigma_e:.2f}"
            )

    # 1. Detailed SKU table
    details_records = []
    for s in eval_summaries:
        details_records.append(
            {
                "sku_id": s.sku_id,
                "model_name": s.model_name,
                "overall_mae": round(s.overall_mae, 4),
                "overall_rmse": round(s.overall_rmse, 4),
                "overall_filtered_mape": round(s.overall_filtered_mape, 2)
                if not np.isnan(s.overall_filtered_mape)
                else None,
                "validation_sigma_e": round(s.validation_sigma_e, 4),
                "test_eval_origins": s.evaluated_origins_count,
                "test_predictions_count": s.total_predictions_count,
            }
        )
    details_df = pd.DataFrame(details_records)
    details_csv_path = results_dir / "forecast_sku_details.csv"
    details_df.to_csv(details_csv_path, index=False)

    # 2. Macro-average summary table
    summary_records = []
    for model_name in ["Naive", "MA7", "Ridge"]:
        m_rows = details_df[details_df["model_name"] == model_name]
        summary_records.append(
            {
                "model_name": model_name,
                "mean_test_mae": round(m_rows["overall_mae"].mean(), 4),
                "mean_test_rmse": round(m_rows["overall_rmse"].mean(), 4),
                "mean_filtered_mape": round(m_rows["overall_filtered_mape"].dropna().mean(), 2),
                "mean_validation_sigma_e": round(m_rows["validation_sigma_e"].mean(), 4),
                "skus_evaluated": len(m_rows),
            }
        )
    summary_df = pd.DataFrame(summary_records)
    summary_csv_path = results_dir / "forecast_benchmark_summary.csv"
    summary_df.to_csv(summary_csv_path, index=False)

    # 3. Per-horizon MAE table (Days 1 to 7)
    horizon_records = []
    for model_name in ["Naive", "MA7", "Ridge"]:
        m_summaries = [s for s in eval_summaries if s.model_name == model_name]
        horizon_matrix = np.array([s.per_horizon_mae for s in m_summaries])
        mean_horizons = np.mean(horizon_matrix, axis=0)
        row_dict = {"model_name": model_name}
        for day_idx, h_mae in enumerate(mean_horizons, start=1):
            row_dict[f"day_{day_idx}_mae"] = round(float(h_mae), 4)
        horizon_records.append(row_dict)

    horizon_df = pd.DataFrame(horizon_records)
    horizon_csv_path = results_dir / "forecast_horizon_mae.csv"
    horizon_df.to_csv(horizon_csv_path, index=False)

    # 4. Metadata JSON
    metadata = {
        "timestamp": datetime.now().isoformat(),
        "dataset": "UCI Online Retail (daily_sales_regularized.csv)",
        "sku_selection_rule": f"Top {top_n_skus} continuous-density SKUs by sales volume (>= 300 active days)",
        "selected_skus": selected_skus,
        "chronological_splits": {
            "train_period": f"2010-12-01 to {train_end_str}",
            "validation_period": f"{train_end_str} to {val_end_str}",
            "test_period": f"{val_end_str} to {test_end_str}",
            "horizon_days": 7,
            "stride_days": 7,
        },
        "models_evaluated": ["Naive", "MA7", "Ridge"],
        "ridge_hyperparameters": {
            "alpha": 1.0,
            "min_history_days": 28,
            "random_state": RANDOM_SEED,
            "scaler": "StandardScaler (fitted on train only)",
            "forecasting_mode": "Recursive multi-step roll-forward",
        },
        "output_files": {
            "summary_table": str(summary_csv_path),
            "sku_details": str(details_csv_path),
            "horizon_mae": str(horizon_csv_path),
        },
    }
    meta_json_path = results_dir / "forecast_experiment_metadata.json"
    with open(meta_json_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print("\n=== Forecast Benchmark Summary ===")
    print(summary_df.to_string(index=False))

    print("\n=== Per-Horizon MAE (Days 1 to 7) ===")
    print(horizon_df.to_string(index=False))

    return metadata


def main() -> None:
    """CLI entry point for running forecasting experiments."""
    parser = argparse.ArgumentParser(description="Run chronological demand forecasting benchmark.")
    parser.add_argument(
        "--input",
        type=str,
        default=str(DEFAULT_REGULARIZED_SALES_PATH),
        help=f"Path to regularized daily sales CSV (default: {DEFAULT_REGULARIZED_SALES_PATH})",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(EXPERIMENTS_RESULTS_DIR),
        help=f"Output directory for results (default: {EXPERIMENTS_RESULTS_DIR})",
    )
    parser.add_argument(
        "--top-n-skus",
        type=int,
        default=10,
        help="Number of representative SKUs to benchmark (default: 10)",
    )
    args = parser.parse_args()

    run_forecasting_benchmark(
        data_path=Path(args.input),
        results_dir=Path(args.output_dir),
        top_n_skus=args.top_n_skus,
    )


if __name__ == "__main__":
    main()
