"""High-level simulation service and three-policy comparison runner.

Executes Policy A, Policy B, and Policy C under identical demand sequences,
initial inventory conditions, supplier disruption schedules, and cost parameters,
and persists structured comparison artifacts to experiments/simulation/results/.
"""

from __future__ import annotations

import argparse
import dataclasses
from datetime import date, datetime
import json
from pathlib import Path
import platform
import sys
from typing import Any, Dict, List, Optional

import pandas as pd

from src.config import (
    DEFAULT_REGULARIZED_SALES_PATH,
    DEFAULT_TEST_END_DATE,
    DEFAULT_TRAIN_END_DATE,
    DEFAULT_VAL_END_DATE,
    EXPERIMENTS_DIR,
    RANDOM_SEED,
)
from src.forecasting.baselines import MA7Forecaster, NaiveForecaster
from src.forecasting.evaluation import run_chronological_evaluation_single_sku
from src.forecasting.ml_forecaster import RidgeForecaster
from src.pipeline import select_benchmark_skus
from src.simulation.engine import (
    build_supplier_schedule,
    generate_leak_free_forecasts,
    run_sku_simulation,
)
from src.simulation.metrics import compute_policy_metrics
from src.simulation.models import (
    PolicyComparisonReport,
    PolicySimulationResult,
    SimulationConfig,
    SKUSimulationResult,
)
from src.simulation.policies import VALID_POLICIES

SIMULATION_RESULTS_DIR = EXPERIMENTS_DIR / "simulation" / "results"


class SimulationService:
    """Orchestrates controlled three-policy inventory simulations."""

    def __init__(
        self,
        data_path: Path = DEFAULT_REGULARIZED_SALES_PATH,
        results_dir: Path = SIMULATION_RESULTS_DIR,
    ) -> None:
        self.data_path = Path(data_path)
        self.results_dir = Path(results_dir)

    def run_comparison(
        self,
        *,
        top_n_skus: int = 5,
        sku_ids: Optional[List[str]] = None,
        config: Optional[SimulationConfig] = None,
        sim_start_date: Optional[date] = None,
        sim_end_date: Optional[date] = None,
        save_artifacts: bool = True,
    ) -> PolicyComparisonReport:
        """Run Policy A, Policy B, and Policy C across identical SKU traces."""
        if not self.data_path.exists():
            raise FileNotFoundError(f"Regularized sales dataset not found: {self.data_path}")

        cfg = config or SimulationConfig()

        df = pd.read_csv(self.data_path, dtype={"sku_id": str}, low_memory=False)
        df["sale_date"] = pd.to_datetime(df["sale_date"]).dt.date

        train_end = datetime.strptime(DEFAULT_TRAIN_END_DATE, "%Y-%m-%d").date()
        val_end = datetime.strptime(DEFAULT_VAL_END_DATE, "%Y-%m-%d").date()
        test_end = datetime.strptime(DEFAULT_TEST_END_DATE, "%Y-%m-%d").date()

        # Default simulation period: test split (2011-11-01 to 2011-12-09)
        start_dt = sim_start_date or (val_end + pd.Timedelta(days=1)).date() if hasattr(val_end + pd.Timedelta(days=1), "date") else (sim_start_date or date(2011, 11, 1))
        if sim_start_date is None:
            from datetime import timedelta
            start_dt = val_end + timedelta(days=1)
        end_dt = sim_end_date or test_end

        target_skus = sku_ids if sku_ids else select_benchmark_skus(df, top_n=top_n_skus)

        policy_sku_results: Dict[str, List[SKUSimulationResult]] = {p: [] for p in VALID_POLICIES}
        evaluated_skus: List[str] = []

        for idx, sku_id in enumerate(target_skus):
            sku_df = (
                df[df["sku_id"] == str(sku_id)]
                .copy()
                .sort_values("sale_date")
                .reset_index(drop=True)
            )
            sim_window_df = sku_df[
                (sku_df["sale_date"] >= start_dt) & (sku_df["sale_date"] <= end_dt)
            ]
            if sim_window_df.empty:
                continue

            # Derive deterministic unit_cost and initial_inventory shared across all 3 policies
            pos_prices = sku_df[sku_df["unit_price"] > 0]["unit_price"]
            unit_cost = max(float(pos_prices.median()) if not pos_prices.empty else 1.0, 0.01)

            pre_sim_df = sku_df[sku_df["sale_date"] < start_dt]
            pre_mean = float(pre_sim_df.tail(30)["units_sold"].mean()) if not pre_sim_df.empty else 10.0
            initial_inventory = max(round(pre_mean * cfg.base_lead_time_days), 10.0)

            # Select best forecaster strictly on pre-simulation train/val split
            best_forecaster = MA7Forecaster(window_size=7, horizon_days=cfg.forecast_horizon_days)
            best_sigma_e = float(pre_sim_df["units_sold"].std()) if len(pre_sim_df) > 1 else 1.0
            best_rmse = float("inf")
            for candidate in (
                RidgeForecaster(alpha=1.0, horizon_days=cfg.forecast_horizon_days, min_history_days=28, random_state=cfg.random_seed),
                MA7Forecaster(window_size=7, horizon_days=cfg.forecast_horizon_days),
                NaiveForecaster(horizon_days=cfg.forecast_horizon_days),
            ):
                try:
                    ev = run_chronological_evaluation_single_sku(
                        sku_df=sku_df[sku_df["sale_date"] <= val_end],
                        forecaster=candidate,
                        train_end_date=train_end,
                        val_end_date=val_end,
                        test_end_date=val_end,
                        horizon_days=cfg.forecast_horizon_days,
                        stride_days=7,
                        target_col="units_sold",
                    )
                    if ev.overall_rmse < best_rmse:
                        best_rmse = ev.overall_rmse
                        best_forecaster = candidate
                        best_sigma_e = ev.validation_sigma_e
                except Exception:
                    continue

            sim_dates = sim_window_df["sale_date"].tolist()
            supplier_id = f"SUP_{sku_id}"

            # Shared supplier disruption schedule and leak-free forecasts for fairness
            supplier_schedule = build_supplier_schedule(
                sku_id=str(sku_id),
                supplier_id=supplier_id,
                sim_dates=sim_dates,
                seed=cfg.random_seed + idx,
            )
            precomputed_forecasts = generate_leak_free_forecasts(
                sku_id=str(sku_id),
                full_sku_df=sku_df,
                sim_dates=sim_dates,
                forecaster=best_forecaster,
                sigma_e=best_sigma_e,
                horizon_days=cfg.forecast_horizon_days,
            )

            evaluated_skus.append(str(sku_id))
            for policy_name in VALID_POLICIES:
                sku_res = run_sku_simulation(
                    sku_id=str(sku_id),
                    policy_name=policy_name,
                    full_sku_df=sku_df,
                    sim_start_date=start_dt,
                    sim_end_date=end_dt,
                    initial_inventory=initial_inventory,
                    unit_cost=unit_cost,
                    config=cfg,
                    supplier_id=supplier_id,
                    supplier_schedule=supplier_schedule,
                    precomputed_forecasts=precomputed_forecasts,
                    sigma_e=best_sigma_e,
                )
                policy_sku_results[policy_name].append(sku_res)

        if not evaluated_skus:
            raise ValueError("No SKUs had valid observations inside the simulation window.")

        policies_summary: Dict[str, PolicySimulationResult] = {}
        comparison_rows: List[Dict[str, Any]] = []
        for policy_name in VALID_POLICIES:
            agg = compute_policy_metrics(
                policy_name=policy_name,
                sku_results=policy_sku_results[policy_name],
                start_date=start_dt,
                end_date=end_dt,
            )
            policies_summary[policy_name] = agg
            comparison_rows.append(
                {
                    "policy_name": policy_name,
                    "sku_count": agg.sku_count,
                    "simulation_days": agg.simulation_days,
                    "total_demand": agg.total_demand,
                    "units_fulfilled": agg.units_fulfilled,
                    "units_unfulfilled": agg.units_unfulfilled,
                    "stockout_days": agg.stockout_days,
                    "stockout_frequency": agg.stockout_frequency,
                    "stockout_units": agg.stockout_units,
                    "fill_rate": agg.fill_rate,
                    "average_inventory": agg.average_inventory,
                    "total_holding_cost": agg.total_holding_cost,
                    "average_daily_holding_cost": agg.average_daily_holding_cost,
                    "ordering_cost": agg.ordering_cost,
                    "stockout_cost": agg.stockout_cost,
                    "total_inventory_cost": agg.total_inventory_cost,
                    "number_of_purchase_orders": agg.number_of_purchase_orders,
                    "average_replenishment_lead_time": agg.average_replenishment_lead_time,
                }
            )

        report = PolicyComparisonReport(
            created_at=datetime.now().isoformat(),
            start_date=start_dt.isoformat(),
            end_date=end_dt.isoformat(),
            simulation_days=policies_summary["Policy A"].simulation_days,
            skus_evaluated=evaluated_skus,
            config=dataclasses.asdict(cfg),
            policies=policies_summary,
            comparison_rows=comparison_rows,
        )

        if save_artifacts:
            report.artifact_paths = self._save_artifacts(report)

        return report

    def _save_artifacts(self, report: PolicyComparisonReport) -> Dict[str, str]:
        """Persist comparison CSV, SKU-level CSV, and aggregate/reproducibility JSON."""
        self.results_dir.mkdir(parents=True, exist_ok=True)

        # 1. Policy comparison CSV
        comp_path = self.results_dir / "policy_comparison.csv"
        pd.DataFrame(report.comparison_rows).to_csv(comp_path, index=False)

        # 2. Detailed SKU-level results CSV
        sku_rows = []
        for policy_name, p_res in report.policies.items():
            for sr in p_res.sku_results:
                sku_rows.append(dataclasses.asdict(sr.metrics))
        sku_path = self.results_dir / "sku_level_results.csv"
        pd.DataFrame(sku_rows).to_csv(sku_path, index=False)

        # 3. Aggregate metrics, simulation config & reproducibility JSON
        agg_path = self.results_dir / "aggregate_metrics.json"
        payload = {
            "created_at": report.created_at,
            "simulation_period": {
                "start_date": report.start_date,
                "end_date": report.end_date,
                "simulation_days": report.simulation_days,
            },
            "skus_evaluated": report.skus_evaluated,
            "simulation_config": report.config,
            "reproducibility": {
                "random_seed": report.config.get("random_seed", RANDOM_SEED),
                "python_version": sys.version.split()[0],
                "platform": platform.platform(),
                "dataset_path": str(self.data_path),
            },
            "policy_comparison": report.comparison_rows,
        }
        with open(agg_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

        return {
            "policy_comparison_csv": str(comp_path),
            "sku_level_results_csv": str(sku_path),
            "aggregate_metrics_json": str(agg_path),
        }


def run_three_policy_comparison(
    top_n_skus: int = 5,
    service_level: float = 0.95,
    base_lead_time_days: int = 7,
    random_seed: int = RANDOM_SEED,
    save_artifacts: bool = True,
) -> PolicyComparisonReport:
    """Convenience wrapper to execute the three-policy simulation comparison."""
    cfg = SimulationConfig(
        base_lead_time_days=base_lead_time_days,
        service_level_target=service_level,
        random_seed=random_seed,
    )
    service = SimulationService()
    return service.run_comparison(
        top_n_skus=top_n_skus,
        config=cfg,
        save_artifacts=save_artifacts,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run chronological 3-policy inventory simulation (Policy A vs B vs C)."
    )
    parser.add_argument("--skus", type=int, default=5, help="Number of benchmark SKUs.")
    parser.add_argument("--service-level", type=float, default=0.95, help="Target service level.")
    parser.add_argument("--lead-time", type=int, default=7, help="Nominal lead time L0 (days).")
    parser.add_argument("--seed", type=int, default=RANDOM_SEED, help="Random seed.")
    args = parser.parse_args()

    report = run_three_policy_comparison(
        top_n_skus=args.skus,
        service_level=args.service_level,
        base_lead_time_days=args.lead_time,
        random_seed=args.seed,
        save_artifacts=True,
    )
    print(f"\nSimulation Period: {report.start_date} -> {report.end_date} ({report.simulation_days} days)")
    print(f"SKUs Evaluated ({len(report.skus_evaluated)}): {report.skus_evaluated}\n")
    print(pd.DataFrame(report.comparison_rows).to_string(index=False))
    print("\nArtifacts saved:")
    for k, v in report.artifact_paths.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()

