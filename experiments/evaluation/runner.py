"""Master research evaluation runner orchestrating all Prompt 7 evaluation phases.

Saves machine-readable JSON/CSV artifacts to experiments/results/ and prints
a consolidated, reproducible research evaluation report.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
from typing import Any, Dict, Optional
import pandas as pd

from experiments.evaluation.eval_forecasting import run_forecasting_evaluation
from experiments.evaluation.eval_performance import run_performance_benchmarking
from experiments.evaluation.eval_procurement import run_procurement_evaluation
from experiments.evaluation.eval_supplier_risk import evaluate_supplier_risk_extraction
from src.config import EXPERIMENTS_RESULTS_DIR


def run_full_evaluation_suite(
    results_dir: Optional[Path] = None,
    quick_mode: bool = False,
) -> Dict[str, Any]:
    """Execute complete research evaluation suite across all parameters.

    Parameters
    ----------
    results_dir : Optional[Path]
        Directory where machine-readable evaluation outputs will be stored.
    quick_mode : bool
        If True, runs with reduced SKU and iteration count for rapid verification.

    Returns
    -------
    Dict[str, Any]
        Consolidated evaluation dictionary across all four evaluation domains.
    """
    out_dir = results_dir or EXPERIMENTS_RESULTS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().isoformat()
    print("=" * 80)
    print("AI-Driven Smart Inventory & Supply Chain Agent: Research Evaluation Suite")
    print(f"Timestamp: {timestamp}")
    print("=" * 80)

    # -------------------------------------------------------------------------
    # 1. Demand Forecasting Evaluation (Phase 2)
    # -------------------------------------------------------------------------
    print("\n[1/4] Running Demand Forecasting Chronological Evaluation...")
    top_n = 5 if quick_mode else 10
    forecast_results = run_forecasting_evaluation(top_n_skus=top_n)
    print(f"  -> Evaluated {len(forecast_results['selected_skus'])} continuous-density SKUs.")
    for row in forecast_results["benchmark_summary"]:
        print(
            f"     Model: {row['model_name']:<8} | "
            f"MAE: {row['mean_test_mae']:<8.2f} | "
            f"RMSE: {row['mean_test_rmse']:<8.2f} | "
            f"Filtered MAPE: {row['mean_filtered_mape']:<6.2f}% | "
            f"Val sigma_e: {row['mean_validation_sigma_e']:<8.2f}"
        )

    # -------------------------------------------------------------------------
    # 2. Supplier Information Extraction & Risk Evaluation (Phases 3 & 4)
    # -------------------------------------------------------------------------
    print("\n[2/4] Running Supplier Information Extraction & Risk Evaluation...")
    synth_samples = 50 if quick_mode else 150
    risk_results = evaluate_supplier_risk_extraction(synthetic_sample_size=synth_samples)
    print(f"  -> Evaluated {risk_results['risk_detection_summary']['total_evaluated_messages']} messages total.")
    synth_m = risk_results["synthetic_evaluation"]["metrics"]
    chal_m = risk_results["challenge_evaluation"]["metrics"]
    print(
        f"     Synthetic Corpus Acc: {synth_m['accuracy'] * 100:.2f}% | "
        f"Macro F1: {synth_m['macro_f1']:.4f} | "
        f"Delay Extraction Acc: {risk_results['synthetic_evaluation']['delay_extraction_accuracy'] * 100:.2f}%"
    )
    print(
        f"     Challenge Corpus Acc: {chal_m['accuracy'] * 100:.2f}% | "
        f"Macro F1: {chal_m['macro_f1']:.4f} | "
        f"Delay Extraction Acc: {risk_results['challenge_evaluation']['delay_extraction_accuracy'] * 100:.2f}%"
    )

    # -------------------------------------------------------------------------
    # 3. Procurement Recommendation Evaluation (Phase 5)
    # -------------------------------------------------------------------------
    print("\n[3/4] Running Procurement Policy Comparative Evaluation (Policies A, B, C)...")
    procurement_results = run_procurement_evaluation(benchmark_skus_count=top_n)
    print(f"  -> Evaluated {len(procurement_results['benchmark_skus_evaluated'])} benchmark SKUs.")
    print("     Policy Comparison Summary (Mean Safety Stock & ROP across scenarios):")
    for row in procurement_results["policy_comparison_table"]:
        print(
            f"     {row['policy']:<10} [{row['scenario']:<20}] -> "
            f"Mean SS: {row['mean_safety_stock']:<8.2f} | "
            f"Mean ROP: {row['mean_reorder_point']:<8.2f} | "
            f"Mean EOQ: {row['mean_eoq']:<8.2f} | "
            f"Mean Order Qty: {row['mean_order_qty']:<8.2f}"
        )

    # -------------------------------------------------------------------------
    # 4. Processing Time & System Performance Evaluation (Phase 6)
    # -------------------------------------------------------------------------
    print("\n[4/4] Running Processing Time & System Performance Benchmarks...")
    runs = 3 if quick_mode else 5
    perf_results = run_performance_benchmarking(num_runs=runs)
    print("     Execution Times (Mean +/- Std Dev):")
    for comp_name, stats in perf_results["components"].items():
        print(
            f"     - {comp_name:<38}: {stats['mean'] * 1000:<8.2f} ms "
            f"(median: {stats['median'] * 1000:<7.2f} ms, std: {stats['std'] * 1000:<6.2f} ms, n={stats['count']})"
        )

    # -------------------------------------------------------------------------
    # Save Machine-Readable Artifacts (Phase 7)
    # -------------------------------------------------------------------------
    consolidated = {
        "evaluation_timestamp": timestamp,
        "forecasting": forecast_results,
        "supplier_risk_extraction": risk_results,
        "procurement_optimization": procurement_results,
        "performance_benchmarks": perf_results,
    }

    # 1. Consolidated JSON
    json_path = out_dir / "evaluation_summary.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(consolidated, f, indent=2)
    print(f"\n[OK] Saved consolidated evaluation summary to {json_path}")

    # 2. Forecast benchmark CSV
    fc_csv_path = out_dir / "forecast_benchmark_summary.csv"
    pd.DataFrame(forecast_results["benchmark_summary"]).to_csv(fc_csv_path, index=False)

    # 3. Forecast per-horizon CSV
    h_csv_path = out_dir / "forecast_horizon_mae.csv"
    pd.DataFrame(forecast_results["horizon_summary"]).to_csv(h_csv_path, index=False)

    # 4. Policy comparison CSV
    pol_csv_path = out_dir / "policy_comparative_summary.csv"
    pd.DataFrame(procurement_results["policy_comparison_table"]).to_csv(pol_csv_path, index=False)

    # 5. Performance benchmarks CSV
    perf_records = []
    for comp, stats in perf_results["components"].items():
        perf_records.append(
            {
                "subsystem": comp,
                "mean_seconds": stats["mean"],
                "median_seconds": stats["median"],
                "std_seconds": stats["std"],
                "min_seconds": stats["min"],
                "max_seconds": stats["max"],
                "iterations": stats["count"],
                "mean_ms": stats["mean"] * 1000.0,
            }
        )
    perf_csv_path = out_dir / "performance_benchmarks.csv"
    pd.DataFrame(perf_records).to_csv(perf_csv_path, index=False)

    # 6. Confusion Matrix CSV (for Synthetic & Challenge combined)
    labels = risk_results["synthetic_evaluation"]["metrics"]["labels"]
    cm_synth = risk_results["synthetic_evaluation"]["metrics"]["confusion_matrix"]
    cm_df = pd.DataFrame(cm_synth, index=[f"True_{l}" for l in labels], columns=[f"Pred_{l}" for l in labels])
    cm_csv_path = out_dir / "classification_confusion_matrix.csv"
    cm_df.to_csv(cm_csv_path)

    print(f"[OK] Saved all evaluation tables to {out_dir}/")
    print("=" * 80)

    return consolidated


def main() -> None:
    parser = argparse.ArgumentParser(description="Run complete research evaluation suite.")
    parser.add_argument("--quick", action="store_true", help="Run in quick mode with fewer SKUs and iterations.")
    args = parser.parse_args()

    run_full_evaluation_suite(quick_mode=args.quick)


if __name__ == "__main__":
    main()