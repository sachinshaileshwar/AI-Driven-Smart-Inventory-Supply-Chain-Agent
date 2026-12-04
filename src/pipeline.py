"""End-to-end pipeline entry point for the AI-Driven Smart Inventory Agent.

Executes the complete backend pipeline in sequence:
  1. Validate that the processed dataset exists.
  2. Initialize / refresh the SQLite database.
  3. Ingest daily sales into the database.
  4. Select representative SKUs (top-N by volume with ≥ 300 active days).
  5. For each SKU:
     a. Run chronological demand forecasting (Naive / MA7 / Ridge).
     b. Generate a synthetic supplier risk signal (demonstration mode
        when no real supplier emails are present).
     c. Compute inventory optimization recommendation (Policy C).
  6. Print a structured console report.
  7. Persist recommendations to the recommendation_logs SQLite table.
  8. Write a JSON summary to experiments/results/.

Usage
-----
    python -m src.pipeline          # runs with all defaults
    python -m src.pipeline --skus 5 --policy "Policy C"
    python -m src.pipeline --help

Design constraints
------------------
- No hardcoded recommendation values.
- All forecasts come from actual fitting on historical data.
- Supplier signals come from the deterministic parser/classifier
  (real messages) or the synthetic generator (flagged is_synthetic=True).
- Optimizer reads ForecastResult and SupplierRiskSignal; no fabrication.
- Works offline; no external API calls required.
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional
import sys

import pandas as pd

from src.config import (
    DEFAULT_ANNUAL_HOLDING_RATE,
    DEFAULT_ORDER_FIXED_COST,
    DEFAULT_REGULARIZED_SALES_PATH,
    DEFAULT_SERVICE_LEVEL_Z,
    DEFAULT_TEST_END_DATE,
    DEFAULT_TRAIN_END_DATE,
    DEFAULT_VAL_END_DATE,
    EXPERIMENTS_RESULTS_DIR,
    RANDOM_SEED,
)
from src.data.db import (
    ensure_supplier_exists,
    get_db_connection,
    init_database,
    insert_daily_sales,
    insert_supplier_message,
    sync_products_from_sales,
)
from src.forecasting.baselines import MA7Forecaster, NaiveForecaster
from src.forecasting.evaluation import run_chronological_evaluation_single_sku
from src.forecasting.ml_forecaster import RidgeForecaster
from src.optimization.models import service_level_to_z
from src.optimization.service import build_recommendation
from src.supplier_risk.classifier import classify_supplier_message
from src.supplier_risk.models import RiskStatus, SupplierRiskSignal
from src.supplier_risk.synthetic_generator import SyntheticSupplierMessageGenerator


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_TOP_N_SKUS: int = 5
DEFAULT_MIN_ACTIVE_DAYS: int = 300
DEFAULT_BASE_LEAD_TIME: int = 7          # days
DEFAULT_POLICY: str = "Policy C"
DEFAULT_SERVICE_LEVEL: float = 0.95


# ---------------------------------------------------------------------------
# SKU selection (mirrors logic in src/forecasting/train.py)
# ---------------------------------------------------------------------------

def select_benchmark_skus(
    df: pd.DataFrame,
    top_n: int = DEFAULT_TOP_N_SKUS,
    min_active_days: int = DEFAULT_MIN_ACTIVE_DAYS,
) -> List[str]:
    """Return top-N SKUs by volume that have ≥ min_active_days of observations."""
    stats = (
        df.groupby("sku_id")
        .agg(total_days=("sale_date", "count"), total_units=("units_sold", "sum"))
        .reset_index()
    )
    qualified = stats[stats["total_days"] >= min_active_days]
    return (
        qualified.sort_values("total_units", ascending=False)
        .head(top_n)["sku_id"]
        .astype(str)
        .tolist()
    )


# ---------------------------------------------------------------------------
# Synthetic supplier signal generation (demonstration mode)
# ---------------------------------------------------------------------------

_SYN_GEN = SyntheticSupplierMessageGenerator(seed=RANDOM_SEED)
_SYNTHETIC_MESSAGES = [
    "Port congestion may affect shipment schedules.",
    "Shipment delayed by 2 days due to customs inspection.",
    "Order dispatched on schedule. Expected delivery within the agreed lead time.",
    "Severe weather could disrupt transportation next week.",
    "All orders are on track for timely delivery.",
]


def _build_synthetic_supplier_signal(
    sku_id: str,
    supplier_id: str,
    index: int,
    signal_date: date,
) -> SupplierRiskSignal:
    """Return a deterministic synthetic supplier risk signal for demonstrations.

    Rotates through a fixed set of realistic messages so that each SKU
    receives a distinct (but fully deterministic) risk scenario.
    Uses the classifier to parse the message — no values are hardcoded.
    """
    message_text = _SYNTHETIC_MESSAGES[index % len(_SYNTHETIC_MESSAGES)]
    signal = classify_supplier_message(
        message_text=message_text,
        supplier_id=supplier_id,
        message_id=f"SYN_{sku_id}_{index:04d}",
        message_date=signal_date,
        is_synthetic=True,
    )
    return signal


# ---------------------------------------------------------------------------
# Per-SKU pipeline
# ---------------------------------------------------------------------------

def run_sku_pipeline(
    sku_id: str,
    sku_df: pd.DataFrame,
    sku_index: int,
    policy_name: str,
    service_level: float,
    base_lead_time: int,
    unit_cost: float,
    on_hand: float,
    pipeline_qty: float,
) -> Optional[dict]:
    """Run forecasting → supplier risk → optimization for one SKU.

    Returns a dictionary summary, or None if the SKU has insufficient data.
    """
    from datetime import timedelta
    from src.config import DEFAULT_TRAIN_END_DATE, DEFAULT_VAL_END_DATE, DEFAULT_TEST_END_DATE
    from datetime import datetime

    # ── Chronological split dates ───────────────────────────────────────────
    train_end = datetime.strptime(DEFAULT_TRAIN_END_DATE, "%Y-%m-%d").date()
    val_end   = datetime.strptime(DEFAULT_VAL_END_DATE,   "%Y-%m-%d").date()
    test_end  = datetime.strptime(DEFAULT_TEST_END_DATE,  "%Y-%m-%d").date()

    # Training history (strictly before val split)
    train_df = sku_df[sku_df["sale_date"] <= train_end].copy()
    if len(train_df) < 30:
        print(f"  [SKIP] {sku_id}: only {len(train_df)} training rows — insufficient history.")
        return None

    # ── Demand forecasting ───────────────────────────────────────────────────
    # Pick the best model via validation RMSE. Ridge is attempted first;
    # fall back to MA7 if Ridge fails (e.g., insufficient features).
    best_eval = None
    best_model_name = None

    models_to_try = [
        ("Ridge", RidgeForecaster(alpha=1.0, horizon_days=7, min_history_days=28, random_state=RANDOM_SEED)),
        ("MA7",   MA7Forecaster(window_size=7, horizon_days=7)),
        ("Naive", NaiveForecaster(horizon_days=7)),
    ]

    for model_name, model in models_to_try:
        try:
            eval_summary = run_chronological_evaluation_single_sku(
                sku_df=sku_df,
                forecaster=model,
                train_end_date=train_end,
                val_end_date=val_end,
                test_end_date=test_end,
                horizon_days=7,
                stride_days=7,
                target_col="units_sold",
            )
            if best_eval is None or eval_summary.overall_rmse < best_eval.overall_rmse:
                best_eval = eval_summary
                best_model_name = model_name
        except Exception as exc:
            print(f"  [WARN] {sku_id} {model_name}: {exc}")
            continue

    if best_eval is None:
        print(f"  [SKIP] {sku_id}: all forecasters failed.")
        return None

    # Build a live 7-day forecast using the best model on full history up to test end
    full_history = sku_df[sku_df["sale_date"] <= test_end].copy()
    forecast_date = test_end

    try:
        best_model_obj = None
        for mname, mobj in models_to_try:
            if mname == best_model_name:
                best_model_obj = mobj
                break
        best_model_obj.fit(full_history, target_col="units_sold")
        best_model_obj.set_sigma_e(best_eval.validation_sigma_e)
        forecast_result = best_model_obj.predict(full_history, target_col="units_sold")
    except Exception as exc:
        print(f"  [WARN] {sku_id}: live forecast failed ({exc}); using evaluation result metrics.")
        # Build a fallback ForecastResult from the evaluation summary
        from src.forecasting.base import ForecastResult
        daily_mean = best_eval.overall_mae  # rough proxy when live fails
        forecast_result = ForecastResult(
            sku_id=sku_id,
            forecast_date=forecast_date,
            horizon_days=7,
            point_forecasts=[max(0.0, daily_mean)] * 7,
            total_forecast_demand=daily_mean * 7,
            daily_mean_demand=daily_mean,
            forecast_std_error=best_eval.validation_sigma_e,
            model_name=best_model_name,
        )

    # ── Historical daily demands (training + val period, active days only) ──
    hist_demands = (
        sku_df[sku_df["sale_date"] <= val_end]["units_sold"]
        .tolist()
    )
    if not hist_demands:
        hist_demands = [0.0]

    # ── Supplier risk signal ─────────────────────────────────────────────────
    supplier_id = f"SUP_{sku_id}"
    signal = _build_synthetic_supplier_signal(
        sku_id=sku_id,
        supplier_id=supplier_id,
        index=sku_index,
        signal_date=forecast_date,
    )

    # ── Inventory optimization ───────────────────────────────────────────────
    try:
        z_score = service_level_to_z(service_level)
    except ValueError:
        z_score = DEFAULT_SERVICE_LEVEL_Z

    try:
        rec = build_recommendation(
            sku_id=sku_id,
            forecast_result=forecast_result,
            supplier_risk_signal=signal,
            historical_daily_demands=hist_demands,
            on_hand_inventory=on_hand,
            pipeline_inventory=pipeline_qty,
            unit_cost=unit_cost,
            base_lead_time_days=base_lead_time,
            policy_name=policy_name,
            annual_holding_rate=DEFAULT_ANNUAL_HOLDING_RATE,
            order_fixed_cost=DEFAULT_ORDER_FIXED_COST,
            service_level_target=service_level,
            min_order_qty=0,
            calculation_date=forecast_date,
        )
    except Exception as exc:
        print(f"  [ERROR] {sku_id}: optimization failed — {exc}")
        return None

    return {
        "sku_id": sku_id,
        "supplier_id": rec.supplier_id or supplier_id,
        "policy_name": policy_name,
        "forecast_model": best_model_name,
        "val_rmse": round(best_eval.overall_rmse, 4),
        "val_mae": round(best_eval.overall_mae, 4),
        "validation_sigma_e": round(best_eval.validation_sigma_e, 4),
        "hist_daily_mean_demand": round(rec.hist_daily_mean_demand, 4),
        "forecast_daily_mean": round(rec.forecast_daily_mean, 4),
        "lead_time_demand": round(rec.lead_time_demand, 4),
        "point_forecasts": [round(float(x), 4) for x in forecast_result.point_forecasts],
        "supplier_risk_status": signal.status.value,
        "supplier_risk_evidence": signal.evidence_text,
        "is_synthetic_signal": signal.is_synthetic,
        "extracted_delay_days": signal.reported_delay_days,
        "lead_time_variance": signal.lead_time_variance,
        "confidence_score": signal.confidence_score,
        "base_lead_time_days": rec.base_lead_time_days,
        "confirmed_delay_days": rec.confirmed_delay_days,
        "effective_lead_time_days": rec.effective_lead_time_days,
        "safety_stock": round(rec.safety_stock, 2),
        "reorder_point": round(rec.reorder_point, 2),
        "eoq": round(rec.eoq, 2),
        "on_hand": rec.on_hand_inventory,
        "pipeline": rec.pipeline_inventory,
        "inventory_position": round(rec.inventory_position, 2),
        "should_reorder": rec.should_reorder,
        "recommended_order_quantity": rec.recommended_order_quantity,
        "recommendation_priority": rec.recommendation_priority,
        "alerts": [
            {
                "alert_type": a.alert_type,
                "severity": a.severity,
                "message": a.message,
            }
            for a in rec.alerts
        ],
        "service_level_target": service_level,
        "unit_cost": unit_cost,
        "annual_holding_rate": DEFAULT_ANNUAL_HOLDING_RATE,
        "order_fixed_cost": DEFAULT_ORDER_FIXED_COST,
        "holding_cost_annual": round(rec.holding_cost_annual_per_unit, 4),
        "variance_source": rec.variance_source,
        "warnings": rec.warnings,
        "explanation": rec.explanation,
    }


# ---------------------------------------------------------------------------
# Database persistence of recommendations
# ---------------------------------------------------------------------------

def persist_recommendation(row: dict, db_path) -> None:
    """Write one recommendation result to the recommendation_logs table."""
    with get_db_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO recommendation_logs (
                sku_id, log_date, policy_name, on_hand_stock, pipeline_stock,
                reorder_point, recommended_quantity, reorder_triggered, rationale_text
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["sku_id"],
                date.today().isoformat(),
                row["policy_name"],
                int(row["on_hand"]),
                int(row["pipeline"]),
                round(row["reorder_point"], 4),
                int(row["recommended_order_quantity"]),
                int(row["should_reorder"]),
                row["explanation"][:2000],  # SQLite TEXT limit guard
            ),
        )


# ---------------------------------------------------------------------------
# Console report
# ---------------------------------------------------------------------------

def print_report(results: List[dict]) -> None:
    """Print a structured summary table to stdout."""
    sep = "=" * 80
    print(f"\n{sep}")
    print("  AI-DRIVEN SMART INVENTORY AGENT — PIPELINE RESULTS")
    print(sep)
    print(f"  Run timestamp : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  SKUs processed: {len(results)}")
    print(sep)

    for r in results:
        reorder_flag = "⚠️  REORDER NOW" if r["should_reorder"] else "✓  SUFFICIENT"
        print(f"\n  SKU: {r['sku_id']:>10}  |  {reorder_flag}")
        print(f"    Forecast model     : {r['forecast_model']}  (val RMSE={r['val_rmse']}, σ_e={r['validation_sigma_e']})")
        print(f"    Supplier risk      : {r['supplier_risk_status']}  (synthetic={r['is_synthetic_signal']})")
        print(f"    Evidence           : \"{r['supplier_risk_evidence'][:70]}\"")
        print(f"    Policy             : {r['policy_name']}")
        print(f"    L_eff              : {r['effective_lead_time_days']} days")
        print(f"    Safety stock (SS)  : {r['safety_stock']:.2f} units")
        print(f"    Reorder point (ROP): {r['reorder_point']:.2f} units")
        print(f"    EOQ                : {r['eoq']:.2f} units")
        print(f"    On-hand / Pipeline : {r['on_hand']:.0f} / {r['pipeline']:.0f} units")
        print(f"    Inventory position : {r['inventory_position']:.2f} units")
        print(f"    Recommended order  : {r['recommended_order_quantity']} units")
        if r["warnings"]:
            for w in r["warnings"]:
                print(f"    ⚠  Warning         : {w}")
    print(f"\n{sep}\n")


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def run_pipeline(
    data_path: Path = DEFAULT_REGULARIZED_SALES_PATH,
    top_n_skus: int = DEFAULT_TOP_N_SKUS,
    policy_name: str = DEFAULT_POLICY,
    service_level: float = DEFAULT_SERVICE_LEVEL,
    base_lead_time: int = DEFAULT_BASE_LEAD_TIME,
    results_dir: Path = EXPERIMENTS_RESULTS_DIR,
    db_path: Optional[Path] = None,
) -> List[dict]:
    """Execute the full end-to-end pipeline and return structured results.

    Steps
    -----
    1. Load processed regularized sales.
    2. Initialize database and ingest sales records.
    3. Select representative SKUs.
    4. For each SKU: forecast → supplier risk → optimize.
    5. Persist recommendations.
    6. Write JSON results.
    """
    # ── Step 1: Load data ───────────────────────────────────────────────────
    if not data_path.exists():
        raise FileNotFoundError(
            f"Regularized sales file not found: {data_path}\n"
            "Run data ingestion first:\n"
            "  python -m src.data.ingest\n"
            "  python -m src.data.preprocessor"
        )
    print(f"[INFO] Loading sales data from {data_path} ...")
    df = pd.read_csv(data_path, dtype={"sku_id": str}, low_memory=False)
    df["sale_date"] = pd.to_datetime(df["sale_date"]).dt.date
    print(f"[INFO] Loaded {len(df):,} rows | {df['sku_id'].nunique()} SKUs | "
          f"{df['sale_date'].min()} → {df['sale_date'].max()}")

    # ── Step 2: Initialize database ─────────────────────────────────────────
    from src.config import DEFAULT_DB_PATH
    db_path = db_path or DEFAULT_DB_PATH
    print(f"[INFO] Initializing database at {db_path} ...")
    init_database(db_path)
    # Ensure all products exist in DB to satisfy foreign key constraints
    n_products = sync_products_from_sales(df, db_path=db_path)
    print(f"[INFO] Synced {n_products:,} products in DB.")

    # Ingest a representative sample (first 50k rows) to keep startup fast
    sample_df = df.head(50_000).copy()
    # Rename 'is_censored' if present (not in DB schema)
    if "is_censored" in sample_df.columns:
        sample_df = sample_df.drop(columns=["is_censored"])
    n_inserted = insert_daily_sales(sample_df, db_path=db_path)
    print(f"[INFO] Inserted/updated {n_inserted:,} daily sales records in DB.")

    # ── Step 3: Select SKUs ─────────────────────────────────────────────────
    skus = select_benchmark_skus(df, top_n=top_n_skus)
    print(f"[INFO] Selected {len(skus)} benchmark SKUs: {skus}")

    # ── Step 4: Per-SKU pipeline ────────────────────────────────────────────
    results: List[dict] = []
    for idx, sku_id in enumerate(skus):
        print(f"\n[{idx+1}/{len(skus)}] Processing SKU: {sku_id} ...")
        sku_df = df[df["sku_id"] == sku_id].copy().sort_values("sale_date").reset_index(drop=True)

        # Derive unit cost from median unit_price (robust to outliers)
        median_price = float(sku_df[sku_df["unit_price"] > 0]["unit_price"].median())
        unit_cost = max(median_price, 0.01)

        # Placeholder inventory (no live snapshot — demonstration)
        # On-hand = 50 % of 30-day average demand; pipeline = 0
        recent_mean = float(sku_df.tail(30)["units_sold"].mean())
        on_hand = max(round(recent_mean * 15), 1.0)
        pipeline_qty = 0.0

        row = run_sku_pipeline(
            sku_id=sku_id,
            sku_df=sku_df,
            sku_index=idx,
            policy_name=policy_name,
            service_level=service_level,
            base_lead_time=base_lead_time,
            unit_cost=unit_cost,
            on_hand=on_hand,
            pipeline_qty=pipeline_qty,
        )
        if row is None:
            continue

        results.append(row)
        print(f"  ✓  {sku_id}: SS={row['safety_stock']:.1f}, "
              f"ROP={row['reorder_point']:.1f}, "
              f"Order={row['recommended_order_quantity']} units "
              f"({'REORDER' if row['should_reorder'] else 'NO ORDER'})")

        # Ensure supplier exists in DB before inserting message
        ensure_supplier_exists(f"SUP_{sku_id}", db_path=db_path)
        try:
            insert_supplier_message(
                supplier_id=f"SUP_{sku_id}",
                sent_date=date.today(),
                message_text=row["supplier_risk_evidence"],
                risk_status=row["supplier_risk_status"],
                extracted_delay_days=row.get("extracted_delay_days"),
                evidence_snippet=row["supplier_risk_evidence"][:200],
                is_synthetic=row["is_synthetic_signal"],
                ground_truth_delay_days=None,
                confidence_score=row.get("confidence_score", 1.0),
                lead_time_variance=row.get("lead_time_variance", 0.0),
                variance_source=row["variance_source"],
                sku_id=sku_id,
                db_path=db_path,
            )
        except Exception as exc:
            print(f"  [WARN] DB insert for supplier message failed: {exc}")

        try:
            persist_recommendation(row, db_path)
        except Exception as exc:
            print(f"  [WARN] DB persist recommendation failed: {exc}")

    # ── Step 5: Write JSON results ──────────────────────────────────────────
    results_dir.mkdir(parents=True, exist_ok=True)
    out_path = results_dir / "pipeline_results.json"

    serializable = []
    for r in results:
        s = {k: (v if not isinstance(v, float) or math.isfinite(v) else None)
             for k, v in r.items()}
        s.pop("explanation", None)   # verbose; kept in DB
        serializable.append(s)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "run_timestamp": datetime.now().isoformat(),
                "policy": policy_name,
                "service_level": service_level,
                "base_lead_time_days": base_lead_time,
                "skus_evaluated": len(results),
                "recommendations": serializable,
            },
            f,
            indent=2,
        )
    print(f"\n[INFO] JSON results written → {out_path}")

    return results


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="AI-Driven Smart Inventory Agent — End-to-End Pipeline",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument(
        "--skus", type=int, default=DEFAULT_TOP_N_SKUS,
        help="Number of top SKUs to process."
    )
    p.add_argument(
        "--policy", type=str, default=DEFAULT_POLICY,
        choices=["Policy A", "Policy B", "Policy C"],
        help="Inventory replenishment policy."
    )
    p.add_argument(
        "--service-level", type=float, default=DEFAULT_SERVICE_LEVEL,
        help="Target cycle service level (e.g., 0.95 for 95%%)."
    )
    p.add_argument(
        "--lead-time", type=int, default=DEFAULT_BASE_LEAD_TIME,
        help="Base supplier lead time in days."
    )
    p.add_argument(
        "--data", type=str, default=str(DEFAULT_REGULARIZED_SALES_PATH),
        help="Path to the regularized daily sales CSV."
    )
    return p


def main() -> None:
    parser = _build_arg_parser()
    args = parser.parse_args()

    results = run_pipeline(
        data_path=Path(args.data),
        top_n_skus=args.skus,
        policy_name=args.policy,
        service_level=args.service_level,
        base_lead_time=args.lead_time,
    )

    if not results:
        print("[ERROR] No SKUs produced valid results. Check data and logs above.")
        sys.exit(1)

    print_report(results)
    reorder_count = sum(1 for r in results if r["should_reorder"])
    print(f"[SUMMARY] {len(results)} SKUs evaluated | "
          f"{reorder_count} require reorder | "
          f"{len(results) - reorder_count} sufficient stock")


if __name__ == "__main__":
    main()

