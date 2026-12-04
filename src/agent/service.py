"""Centralized application service for the AI-Driven Smart Inventory & Supply Chain Agent.

Connects all backend modules into a single coherent, stateful workflow:
1. Load historical sales and inventory data (raw or regularized).
2. Preprocess and validate the data.
3. Store structured records in the SQLite database.
4. Generate demand forecasts.
5. Analyze supplier communications.
6. Identify supplier risks.
7. Calculate inventory requirements (SS, ROP, EOQ).
8. Generate procurement recommendations.
9. Return structured outputs with execution status and error logs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional

import pandas as pd

from src.config import (
    DEFAULT_DB_PATH,
    DEFAULT_RAW_ONLINE_RETAIL_PATH,
    DEFAULT_REGULARIZED_SALES_PATH,
    EXPERIMENTS_RESULTS_DIR,
)
from src.data.db import (
    get_db_connection,
    init_database,
)
from src.data.ingest import ingest_sales_data
from src.data.preprocessor import regularize_sales_calendar
from src.pipeline import run_pipeline
from src.supplier_risk.classifier import classify_supplier_message
from src.supplier_risk.models import SupplierRiskSignal


@dataclass
class AgentExecutionReport:
    """Structured execution report returned to the UI or CLI caller."""

    status: str  # "SUCCESS", "PARTIAL_SUCCESS", "FAILED"
    started_at: str
    completed_at: str
    duration_seconds: float
    policy_name: str
    service_level: float
    base_lead_time_days: int
    skus_requested: int
    skus_processed: int
    recommendations: List[Dict[str, Any]] = field(default_factory=list)
    stage_statuses: Dict[str, str] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    simulation_comparison: Optional[Dict[str, Any]] = None


class SupplyChainAgentService:
    """Centralized orchestrator connecting data, forecasting, risk, and optimization."""

    def __init__(
        self,
        raw_data_path: Path = DEFAULT_RAW_ONLINE_RETAIL_PATH,
        regularized_data_path: Path = DEFAULT_REGULARIZED_SALES_PATH,
        db_path: Path = DEFAULT_DB_PATH,
        results_dir: Path = EXPERIMENTS_RESULTS_DIR,
    ) -> None:
        self.raw_data_path = Path(raw_data_path)
        self.regularized_data_path = Path(regularized_data_path)
        self.db_path = Path(db_path)
        self.results_dir = Path(results_dir)

    def ensure_data_and_database_ready(
        self,
        force_reprocess: bool = False,
    ) -> Dict[str, str]:
        """Ensure preprocessed sales data and SQLite database exist and are initialized."""
        statuses: Dict[str, str] = {}

        # 1. Database initialization
        init_database(self.db_path)
        statuses["database_init"] = "OK"

        # 2. Check / run ingestion & preprocessing only if missing or forced
        if force_reprocess or not self.regularized_data_path.exists():
            if not self.raw_data_path.exists():
                raise FileNotFoundError(
                    f"Neither regularized data ({self.regularized_data_path}) nor raw data "
                    f"({self.raw_data_path}) is available."
                )
            canonical_path = self.regularized_data_path.parent / "daily_sales_canonical.csv"
            ingest_sales_data(
                raw_path=self.raw_data_path,
                output_path=canonical_path,
                persist_db=False,
            )
            statuses["data_ingestion"] = "EXECUTED"

            canonical_df = pd.read_csv(canonical_path, dtype={"sku_id": str}, low_memory=False)
            reg_df, _ = regularize_sales_calendar(canonical_df)
            self.regularized_data_path.parent.mkdir(parents=True, exist_ok=True)
            reg_df.to_csv(self.regularized_data_path, index=False)
            statuses["data_preprocessing"] = "EXECUTED"
        else:
            statuses["data_ingestion"] = "CACHED"
            statuses["data_preprocessing"] = "CACHED"

        return statuses

    def run_workflow(
        self,
        top_n_skus: int = 5,
        policy_name: str = "Policy C",
        service_level: float = 0.95,
        base_lead_time_days: int = 7,
        force_refresh: bool = False,
        force_reprocess_data: bool = False,
    ) -> AgentExecutionReport:
        """Execute or retrieve the end-to-end supply chain optimization workflow."""
        t0 = time.perf_counter()
        started_at = datetime.now().isoformat()
        stage_statuses: Dict[str, str] = {}
        errors: List[str] = []
        warnings: List[str] = []

        # Fast path: return cached pipeline results if parameters match and refresh not forced
        json_path = self.results_dir / "pipeline_results.json"
        if not force_refresh and not force_reprocess_data and json_path.exists():
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    cached = json.load(f)
                cached_recs = cached.get("recommendations", [])
                if (
                    cached.get("policy") == policy_name
                    and abs(float(cached.get("service_level", 0.0)) - service_level) < 1e-6
                    and int(cached.get("base_lead_time_days", -1)) == base_lead_time_days
                    and len(cached_recs) >= top_n_skus
                    # Verify enriched schema fields are present
                    and len(cached_recs) > 0
                    and "hist_daily_mean_demand" in cached_recs[0]
                    and "recommendation_priority" in cached_recs[0]
                ):
                    init_database(self.db_path)
                    stage_statuses = {
                        "database_init": "OK",
                        "data_ingestion": "CACHED",
                        "data_preprocessing": "CACHED",
                        "forecasting_and_optimization": "CACHED",
                    }
                    return AgentExecutionReport(
                        status="SUCCESS",
                        started_at=started_at,
                        completed_at=datetime.now().isoformat(),
                        duration_seconds=round(time.perf_counter() - t0, 4),
                        policy_name=policy_name,
                        service_level=service_level,
                        base_lead_time_days=base_lead_time_days,
                        skus_requested=top_n_skus,
                        skus_processed=top_n_skus,
                        recommendations=cached_recs[:top_n_skus],
                        stage_statuses=stage_statuses,
                        errors=errors,
                        warnings=warnings,
                    )
            except Exception as exc:
                warnings.append(f"Cache read skipped ({exc}); running live backend pipeline.")

        # Full workflow execution
        try:
            prep_statuses = self.ensure_data_and_database_ready(force_reprocess=force_reprocess_data)
            stage_statuses.update(prep_statuses)
        except Exception as exc:
            errors.append(f"Data/Database preparation failed: {exc}")
            stage_statuses["data_preparation"] = "FAILED"
            return AgentExecutionReport(
                status="FAILED",
                started_at=started_at,
                completed_at=datetime.now().isoformat(),
                duration_seconds=round(time.perf_counter() - t0, 4),
                policy_name=policy_name,
                service_level=service_level,
                base_lead_time_days=base_lead_time_days,
                skus_requested=top_n_skus,
                skus_processed=0,
                recommendations=[],
                stage_statuses=stage_statuses,
                errors=errors,
                warnings=warnings,
            )

        try:
            recommendations = run_pipeline(
                data_path=self.regularized_data_path,
                db_path=self.db_path,
                top_n_skus=top_n_skus,
                policy_name=policy_name,
                service_level=service_level,
                base_lead_time=base_lead_time_days,
                results_dir=self.results_dir,
            )
            stage_statuses["forecasting_and_optimization"] = "EXECUTED"
            stage_statuses["database_persistence"] = "OK"
            if len(recommendations) < top_n_skus:
                warnings.append(
                    f"Requested {top_n_skus} SKUs, but only {len(recommendations)} had sufficient history."
                )
            overall_status = "SUCCESS" if recommendations else "PARTIAL_SUCCESS"
        except Exception as exc:
            errors.append(f"Backend pipeline execution failed: {exc}")
            stage_statuses["forecasting_and_optimization"] = "FAILED"
            recommendations = []
            overall_status = "FAILED"

        return AgentExecutionReport(
            status=overall_status,
            started_at=started_at,
            completed_at=datetime.now().isoformat(),
            duration_seconds=round(time.perf_counter() - t0, 4),
            policy_name=policy_name,
            service_level=service_level,
            base_lead_time_days=base_lead_time_days,
            skus_requested=top_n_skus,
            skus_processed=len(recommendations),
            recommendations=recommendations,
            stage_statuses=stage_statuses,
            errors=errors,
            warnings=warnings,
        )

    def analyze_supplier_message(
        self,
        message_text: str,
        supplier_id: str = "SUP_MANUAL",
        message_id: Optional[str] = None,
        nominal_lead_time: int = 7,
    ) -> SupplierRiskSignal:
        """Analyze an arbitrary supplier message using the deterministic NLP classifier."""
        msg_id = message_id or f"MSG_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        return classify_supplier_message(
            message_text=message_text,
            supplier_id=supplier_id,
            message_id=msg_id,
            message_date=datetime.now().date(),
            nominal_lead_time=nominal_lead_time,
            is_synthetic=False,
        )

    def get_database_health(self) -> Dict[str, Any]:
        """Return persistent database table counts for UI health monitoring."""
        if not self.db_path.exists():
            return {"exists": False, "products": 0, "daily_sales": 0, "supplier_messages": 0, "recommendations": 0}
        try:
            with get_db_connection(self.db_path) as conn:
                products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
                sales = conn.execute("SELECT COUNT(*) FROM sales_daily").fetchone()[0]
                msgs = conn.execute("SELECT COUNT(*) FROM supplier_messages").fetchone()[0]
                recs = conn.execute("SELECT COUNT(*) FROM recommendation_logs").fetchone()[0]
            return {
                "exists": True,
                "products": int(products),
                "daily_sales": int(sales),
                "supplier_messages": int(msgs),
                "recommendations": int(recs),
            }
        except Exception as exc:
            return {"exists": True, "error": str(exc)}

    def run_simulation_comparison(
        self,
        top_n_skus: int = 5,
        service_level: float = 0.95,
        base_lead_time_days: int = 7,
        save_artifacts: bool = True,
    ) -> Dict[str, Any]:
        """Run the 3-policy chronological simulation comparison (Policy A vs B vs C)."""
        from src.simulation.models import SimulationConfig
        from src.simulation.service import SimulationService

        self.ensure_data_and_database_ready(force_reprocess=False)
        sim_service = SimulationService(data_path=self.regularized_data_path)
        cfg = SimulationConfig(
            base_lead_time_days=base_lead_time_days,
            service_level_target=service_level,
        )
        report = sim_service.run_comparison(
            top_n_skus=top_n_skus,
            config=cfg,
            save_artifacts=save_artifacts,
        )
        sku_metrics = []
        for policy_name, p_res in report.policies.items():
            for sr in p_res.sku_results:
                sku_metrics.append(
                    {
                        "sku_id": sr.sku_id,
                        "policy_name": sr.policy_name,
                        "total_demand": sr.metrics.total_demand,
                        "units_fulfilled": sr.metrics.units_fulfilled,
                        "units_unfulfilled": sr.metrics.units_unfulfilled,
                        "stockout_days": sr.metrics.stockout_days,
                        "stockout_frequency": sr.metrics.stockout_frequency,
                        "fill_rate": sr.metrics.fill_rate,
                        "average_inventory": sr.metrics.average_inventory,
                        "total_holding_cost": sr.metrics.total_holding_cost,
                        "ordering_cost": sr.metrics.ordering_cost,
                        "stockout_cost": sr.metrics.stockout_cost,
                        "total_inventory_cost": sr.metrics.total_inventory_cost,
                        "number_of_purchase_orders": sr.metrics.number_of_purchase_orders,
                        "average_replenishment_lead_time": sr.metrics.average_replenishment_lead_time,
                    }
                )
        return {
            "created_at": report.created_at,
            "simulation_period": {
                "start_date": report.start_date,
                "end_date": report.end_date,
                "simulation_days": report.simulation_days,
            },
            "skus_evaluated": report.skus_evaluated,
            "config": report.config,
            "policy_comparison": report.comparison_rows,
            "sku_level_performance": sku_metrics,
            "artifact_paths": report.artifact_paths,
        }
