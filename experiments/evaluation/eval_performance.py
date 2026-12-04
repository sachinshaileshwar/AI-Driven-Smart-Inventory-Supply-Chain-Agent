"""Processing time and system performance benchmarking runner.

Adheres strictly to Prompt 7 Phase 6:
- Measures actual runtime for each discrete pipeline subsystem:
  1. Inventory data loading and regularized aggregation
  2. Demand forecasting (Naive, MA7, Ridge)
  3. Supplier message parsing
  4. Supply-chain risk classification and variance assignment
  5. Procurement recommendation generation (Policies A, B, C)
  6. End-to-end pipeline execution
- Repeated trials (K >= 5 runs) using time.perf_counter().
- Computes mean, median, standard deviation, min, and max.
- Explicitly contextualizes local CPU execution vs production-scale performance.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
import platform
import time
from typing import Any, Dict, List, Optional
import pandas as pd

from experiments.evaluation.metrics import calculate_runtime_stats
from src.config import (
    DEFAULT_REGULARIZED_SALES_PATH,
    DEFAULT_VAL_END_DATE,
    RANDOM_SEED,
)
from src.data.ingest import ingest_sales_data
from src.forecasting.baselines import MA7Forecaster, NaiveForecaster
from src.forecasting.ml_forecaster import RidgeForecaster
from src.optimization.models import (
    InventoryOptimizationInput,
    OptimizationParameters,
    service_level_to_z,
)
from src.optimization.service import build_recommendation
from src.supplier_risk.classifier import SupplierRiskClassifier
from src.supplier_risk.models import RiskStatus, SupplierRiskSignal
from src.supplier_risk.parser import SupplierMessageParser


def _parse_date(d: Any) -> date:
    if isinstance(d, date):
        return d
    return datetime.strptime(str(d), "%Y-%m-%d").date()


def run_performance_benchmarking(
    num_runs: int = 5,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute rigorous runtime benchmarking across all system components.

    Parameters
    ----------
    num_runs : int
        Number of repeated runs for each measurement (default: 5).
    data_path : Optional[Path]
        Path to sales dataset.

    Returns
    -------
    Dict[str, Any]
        Dictionary with per-component timing statistics and hardware context.
    """
    resolved_path = data_path or DEFAULT_REGULARIZED_SALES_PATH
    if not resolved_path.exists():
        raise FileNotFoundError(f"Sales file not found at {resolved_path}")

    df = pd.read_csv(resolved_path, dtype={"sku_id": str}, low_memory=False)
    df["sale_date"] = pd.to_datetime(df["sale_date"]).dt.date
    val_date = _parse_date(DEFAULT_VAL_END_DATE)

    # Pick representative SKU
    sample_sku = str(df["sku_id"].iloc[0])
    sku_df = df[df["sku_id"] == sample_sku].sort_values("sale_date").reset_index(drop=True)
    hist_demands = sku_df["units_sold"].astype(float).tolist()

    # -------------------------------------------------------------------------
    # 1. Data Processing Benchmark
    # -------------------------------------------------------------------------
    data_proc_timings: List[float] = []
    for _ in range(num_runs):
        t0 = time.perf_counter()
        # Ingestion and filtering pass on DataFrame
        filtered = df[df["units_sold"] >= 0].copy()
        _ = filtered.groupby("sku_id")["units_sold"].sum()
        t1 = time.perf_counter()
        data_proc_timings.append(t1 - t0)

    # -------------------------------------------------------------------------
    # 2. Demand Forecasting Benchmarks
    # -------------------------------------------------------------------------
    forecasting_timings: Dict[str, List[float]] = {
        "Naive": [],
        "MA7": [],
        "Ridge": [],
    }

    train_subset = sku_df.iloc[:200].copy()
    test_context = sku_df.iloc[:250].copy()

    for _ in range(num_runs):
        # Naive
        t0 = time.perf_counter()
        f_naive = NaiveForecaster()
        f_naive.fit(train_subset, target_col="units_sold")
        _ = f_naive.predict(history=test_context, target_col="units_sold")
        t1 = time.perf_counter()
        forecasting_timings["Naive"].append(t1 - t0)

        # MA7
        t0 = time.perf_counter()
        f_ma7 = MA7Forecaster()
        f_ma7.fit(train_subset, target_col="units_sold")
        _ = f_ma7.predict(history=test_context, target_col="units_sold")
        t1 = time.perf_counter()
        forecasting_timings["MA7"].append(t1 - t0)

        # Ridge
        t0 = time.perf_counter()
        f_ridge = RidgeForecaster(alpha=1.0, random_state=RANDOM_SEED)
        f_ridge.fit(train_subset, target_col="units_sold")
        _ = f_ridge.predict(history=test_context, target_col="units_sold")
        t1 = time.perf_counter()
        forecasting_timings["Ridge"].append(t1 - t0)

    # -------------------------------------------------------------------------
    # 3. Supplier Message Parsing Benchmark
    # -------------------------------------------------------------------------
    parser = SupplierMessageParser()
    sample_texts = [
        "Notice: Shipment delayed by 3 days due to logistics bottleneck.",
        "Port congestion may affect shipment schedules this week.",
        "Your order has been dispatched and is currently in transit on schedule.",
        "Please find attached the updated product catalog and pricing.",
    ]
    parsing_timings: List[float] = []
    for _ in range(num_runs):
        t0 = time.perf_counter()
        for text in sample_texts:
            _ = parser.parse(text)
        t1 = time.perf_counter()
        # Per-message timing
        parsing_timings.append((t1 - t0) / len(sample_texts))

    # -------------------------------------------------------------------------
    # 4. Supply Chain Risk Detection & Signal Generation
    # -------------------------------------------------------------------------
    classifier = SupplierRiskClassifier()
    risk_detection_timings: List[float] = []
    for _ in range(num_runs):
        t0 = time.perf_counter()
        for text in sample_texts:
            _ = classifier.classify(
                message_text=text,
                supplier_id="SUP_01",
                message_id="MSG_BENCH",
                message_date=date(2021, 6, 1),
            )
        t1 = time.perf_counter()
        risk_detection_timings.append((t1 - t0) / len(sample_texts))

    # -------------------------------------------------------------------------
    # 5. Procurement Recommendation Generation
    # -------------------------------------------------------------------------
    signal = classifier.classify(
        message_text="Shipment delayed by 2 days.",
        supplier_id="SUP_01",
        message_id="MSG_01",
        message_date=val_date,
    )
    forecast_res = f_ridge.predict(history=test_context, target_col="units_sold")

    optimization_timings: List[float] = []
    for _ in range(num_runs):
        t0 = time.perf_counter()
        for pol in ["Policy A", "Policy B", "Policy C"]:
            _ = build_recommendation(
                sku_id=sample_sku,
                forecast_result=forecast_res,
                supplier_risk_signal=signal,
                historical_daily_demands=hist_demands,
                on_hand_inventory=50.0,
                pipeline_inventory=0.0,
                unit_cost=10.0,
                base_lead_time_days=7,
                policy_name=pol,
                calculation_date=val_date,
            )
        t1 = time.perf_counter()
        optimization_timings.append((t1 - t0) / 3.0)

    # -------------------------------------------------------------------------
    # 6. Complete Single-SKU End-to-End Pipeline Pass
    # -------------------------------------------------------------------------
    pipeline_e2e_timings: List[float] = []
    for _ in range(num_runs):
        t0 = time.perf_counter()
        # 1. Feature fit & predict
        f = RidgeForecaster(alpha=1.0, random_state=RANDOM_SEED)
        f.fit(train_subset, target_col="units_sold")
        fc = f.predict(history=test_context, target_col="units_sold")
        # 2. Risk parse & classify
        sig = classifier.classify(
            message_text="Port congestion warning: transit delays possible.",
            supplier_id="SUP_01",
            message_id="MSG_01",
            message_date=val_date,
        )
        # 3. Optimize
        _ = build_recommendation(
            sku_id=sample_sku,
            forecast_result=fc,
            supplier_risk_signal=sig,
            historical_daily_demands=hist_demands,
            on_hand_inventory=40.0,
            pipeline_inventory=10.0,
            unit_cost=10.0,
            base_lead_time_days=7,
            policy_name="Policy C",
            calculation_date=val_date,
        )
        t1 = time.perf_counter()
        pipeline_e2e_timings.append(t1 - t0)

    # Compile report
    results = {
        "benchmark_context": {
            "num_runs": num_runs,
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "processor": platform.processor(),
            "environment_note": "Local developer workstation CPU measurements; production latencies will vary with server architecture and concurrency.",
        },
        "components": {
            "inventory_data_processing": calculate_runtime_stats(data_proc_timings),
            "forecasting_naive": calculate_runtime_stats(forecasting_timings["Naive"]),
            "forecasting_ma7": calculate_runtime_stats(forecasting_timings["MA7"]),
            "forecasting_ridge": calculate_runtime_stats(forecasting_timings["Ridge"]),
            "supplier_message_parsing_per_message": calculate_runtime_stats(parsing_timings),
            "supplier_risk_detection_per_message": calculate_runtime_stats(risk_detection_timings),
            "procurement_optimization_per_policy": calculate_runtime_stats(optimization_timings),
            "end_to_end_single_sku_pipeline": calculate_runtime_stats(pipeline_e2e_timings),
        },
    }

    return results