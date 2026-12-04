"""Demand forecasting chronological evaluation runner.

Adheres strictly to ARCHITECTURE.md §2, §7, and Prompt 7 Phase 2:
- Evaluates Naive, MA7, and Ridge regression models.
- Strict chronological expanding-window validation (no future leakage).
- Computes MAE, RMSE, Filtered MAPE (safely filtered for y > 0).
- Computes per-horizon error breakdown (Days 1 to 7).
- Preserves validation residual uncertainty (sigma_e).
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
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
from src.forecasting.train import select_benchmark_skus


def _parse_date(d: Any) -> date:
    if isinstance(d, date):
        return d
    return datetime.strptime(str(d), "%Y-%m-%d").date()


def run_forecasting_evaluation(
    data_path: Optional[Path] = None,
    train_end: Optional[Any] = None,
    val_end: Optional[Any] = None,
    test_end: Optional[Any] = None,
    top_n_skus: int = 10,
    horizon_days: int = 7,
    stride_days: int = 7,
) -> Dict[str, Any]:
    """Execute complete chronological demand forecasting benchmark.

    Parameters
    ----------
    data_path : Optional[Path]
        Path to regularized daily sales CSV.
    train_end, val_end, test_end : date or str
        Strict chronological partition boundaries.
    top_n_skus : int
        Number of benchmark SKUs to select by volume (>= 300 active days).
    horizon_days : int
        Prediction horizon (default: 7).
    stride_days : int
        Step size between origins (default: 7 for non-overlapping windows).

    Returns
    -------
    Dict[str, Any]
        Structured evaluation payload with summary tables and per-horizon metrics.
    """
    t_end = _parse_date(train_end or DEFAULT_TRAIN_END_DATE)
    v_end = _parse_date(val_end or DEFAULT_VAL_END_DATE)
    te_end = _parse_date(test_end or DEFAULT_TEST_END_DATE)
    resolved_path = data_path or DEFAULT_REGULARIZED_SALES_PATH
    if not resolved_path.exists():
        raise FileNotFoundError(f"Regularized sales file not found at: {resolved_path}")

    df = pd.read_csv(resolved_path, dtype={"sku_id": str}, low_memory=False)
    df["sale_date"] = pd.to_datetime(df["sale_date"]).dt.date

    selected_skus = select_benchmark_skus(df, top_n=top_n_skus, min_active_days=300)

    model_factories = [
        ("Naive", lambda: NaiveForecaster()),
        ("MA7", lambda: MA7Forecaster()),
        (
            "Ridge",
            lambda: RidgeForecaster(
                alpha=1.0,
                min_history_days=28,
                random_state=RANDOM_SEED,
            ),
        ),
    ]

    all_summaries: List[EvaluationSummary] = []
    sku_records: List[Dict[str, Any]] = []

    for sku_id in selected_skus:
        sku_df = df[df["sku_id"] == sku_id].sort_values("sale_date").reset_index(drop=True)

        for model_name, factory in model_factories:
            forecaster = factory()
            summary = run_chronological_evaluation_single_sku(
                sku_df=sku_df,
                forecaster=forecaster,
                train_end_date=t_end,
                val_end_date=v_end,
                test_end_date=te_end,
                horizon_days=horizon_days,
                stride_days=stride_days,
            )
            all_summaries.append(summary)

            rec = {
                "sku_id": sku_id,
                "model_name": model_name,
                "test_mae": summary.overall_mae,
                "test_rmse": summary.overall_rmse,
                "test_filtered_mape": summary.overall_filtered_mape,
                "val_sigma_e": summary.validation_sigma_e,
                "origins_evaluated": summary.evaluated_origins_count,
            }
            for h_idx, h_mae in enumerate(summary.per_horizon_mae, 1):
                rec[f"day_{h_idx}_mae"] = h_mae
            sku_records.append(rec)

    sku_df_out = pd.DataFrame(sku_records)

    # Aggregate by model
    model_summary_records: List[Dict[str, Any]] = []
    horizon_summary_records: List[Dict[str, Any]] = []

    for model_name, _ in model_factories:
        m_subset = sku_df_out[sku_df_out["model_name"] == model_name]

        model_summary_records.append(
            {
                "model_name": model_name,
                "mean_test_mae": float(m_subset["test_mae"].mean()),
                "mean_test_rmse": float(m_subset["test_rmse"].mean()),
                "mean_filtered_mape": float(m_subset["test_filtered_mape"].mean()),
                "mean_validation_sigma_e": float(m_subset["val_sigma_e"].mean()),
                "skus_evaluated": len(m_subset),
            }
        )

        h_rec = {"model_name": model_name}
        for h in range(1, horizon_days + 1):
            h_rec[f"day_{h}_mae"] = float(m_subset[f"day_{h}_mae"].mean())
        horizon_summary_records.append(h_rec)

    model_summary_df = pd.DataFrame(model_summary_records)
    horizon_summary_df = pd.DataFrame(horizon_summary_records)

    return {
        "benchmark_summary": model_summary_df.to_dict(orient="records"),
        "horizon_summary": horizon_summary_df.to_dict(orient="records"),
        "sku_details": sku_df_out.to_dict(orient="records"),
        "selected_skus": selected_skus,
        "chronological_splits": {
            "train_end": str(t_end),
            "val_end": str(v_end),
            "test_end": str(te_end),
            "horizon_days": horizon_days,
            "stride_days": stride_days,
        },
    }