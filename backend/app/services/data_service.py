"""Pure-Python backend service layer bridging FastAPI routes and src/ research modules.

Zero dependency on Streamlit. Uses the existing SQLite database, regularized
sales dataset, forecasting models, deterministic supplier NLP classifier,
inventory optimization module, and 3-policy simulator.
"""

from __future__ import annotations

from datetime import date, datetime
from functools import lru_cache
import json
from pathlib import Path
import re
import threading
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from backend.app.core.config import (
    DEFAULT_BASE_LEAD_TIME,
    DEFAULT_POLICY_NAME,
    DEFAULT_SERVICE_LEVEL,
    DEFAULT_TOP_N_SKUS,
)
from backend.app.schemas.common import OptimizationSettings
from src.agent.service import AgentExecutionReport, SupplyChainAgentService
from src.config import (
    DEFAULT_DB_PATH,
    DEFAULT_RAW_ONLINE_RETAIL_PATH,
    DEFAULT_REGULARIZED_SALES_PATH,
    DEFAULT_TEST_END_DATE,
    DEFAULT_TRAIN_END_DATE,
    DEFAULT_VAL_END_DATE,
    EXPERIMENTS_RESULTS_DIR,
    RANDOM_SEED,
)
from src.data.db import get_supplier_messages
from src.forecasting.baselines import MA7Forecaster, NaiveForecaster
from src.forecasting.evaluation import run_chronological_evaluation_single_sku
from src.forecasting.ml_forecaster import RidgeForecaster
from src.simulation.models import SimulationConfig
from src.simulation.service import SIMULATION_RESULTS_DIR, SimulationService
from src.supplier_risk.classifier import classify_supplier_message

_TEST_SKU_PREFIXES = ("SKU_HIGH", "SKU_MOD", "SKU_TEST", "SKU_INT", "SKU_A", "SKU_B", "SKU_C")

RISK_LABEL_MAP = {
    "CONFIRMED_DELAY": {
        "label": "Confirmed Delay",
        "meaning": "The delivery may arrive later than originally expected.",
        "attention": "Review available stock and upcoming demand before the shipment arrives.",
    },
    "POTENTIAL_DISRUPTION": {
        "label": "Possible Disruption",
        "meaning": "Delivery timing may become uncertain. No confirmed delay duration was reported.",
        "attention": "Monitor this product because the supplier mentioned a possible logistics problem.",
    },
    "NORMAL_STATUS": {
        "label": "Normal Update",
        "meaning": "No delivery issue was identified in this message.",
        "attention": "No immediate delivery concern was identified.",
    },
    "UNCLASSIFIED": {
        "label": "Needs Review",
        "meaning": "The system could not confidently identify the message type.",
        "attention": "Review this message manually because its meaning is unclear.",
    },
}

STRATEGY_DISPLAY_NAMES = {
    "Policy A": "Policy A — Traditional Restocking",
    "Policy B": "Policy B — Forecast-Based",
    "Policy C": "Policy C — Forecast & Supplier-Aware",
}

PRIORITY_RANK = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "NONE": 3}
ATTENTION_RANK = {
    "CONFIRMED_DELAY": 0,
    "POTENTIAL_DISRUPTION": 1,
    "UNCLASSIFIED": 2,
    "NORMAL_STATUS": 3,
}


@lru_cache(maxsize=2)
def get_product_descriptions(
    raw_path: str = str(DEFAULT_RAW_ONLINE_RETAIL_PATH),
) -> Dict[str, str]:
    """Load SKU -> human-readable product description mapping."""
    path = Path(raw_path)
    if not path.exists():
        return {}
    try:
        df = pd.read_csv(
            path,
            encoding="ISO-8859-1",
            usecols=["StockCode", "Description"],
            low_memory=False,
        )
        df = df.dropna().drop_duplicates("StockCode")
        return dict(
            zip(
                df["StockCode"].astype(str).str.strip(),
                df["Description"].astype(str).str.strip(),
            )
        )
    except Exception:
        return {}


@lru_cache(maxsize=2)
def load_regularized_sales(
    data_path: str = str(DEFAULT_REGULARIZED_SALES_PATH),
) -> pd.DataFrame:
    """Load preprocessed regularized daily sales dataset."""
    path = Path(data_path)
    if not path.exists():
        raise FileNotFoundError(f"Regularized sales dataset not found: {path}")
    df = pd.read_csv(path, dtype={"sku_id": str}, low_memory=False)
    df["sale_date"] = pd.to_datetime(df["sale_date"]).dt.date
    return df


def format_stock_status(on_hand: float, safety_stock: float, should_reorder: bool) -> Tuple[str, str]:
    if on_hand <= 0:
        return ("OUT_OF_STOCK", "Out of Stock")
    if should_reorder:
        return ("REORDER_TRIGGERED", "Restocking Needed")
    if on_hand <= safety_stock:
        return ("LOW_BUFFER", "Stock Running Low")
    return ("SUFFICIENT", "Stock Healthy")


def format_priority_label(priority: str) -> str:
    return {
        "CRITICAL": "Urgent",
        "HIGH": "High",
        "MEDIUM": "Moderate",
        "NONE": "No Action",
    }.get(str(priority), str(priority).title())


def extract_delay_reason(text: str) -> str:
    match = re.search(r"(?:due to|because of)\s+([^.;]+)", str(text or ""), flags=re.IGNORECASE)
    if match:
        reason = match.group(1).strip().rstrip(".")
        return reason[:1].upper() + reason[1:] if reason else "Reported by supplier"
    return "Reported in supplier message"


def summarize_text(text: str, max_len: int = 72) -> str:
    clean = " ".join(str(text or "").split())
    return clean if len(clean) <= max_len else clean[: max_len - 1].rstrip() + "…"


class BackendApplicationService:
    """Thread-safe coordinator holding active optimization settings and querying backend modules."""

    def __init__(
        self,
        db_path: Path = DEFAULT_DB_PATH,
        regularized_path: Path = DEFAULT_REGULARIZED_SALES_PATH,
        results_dir: Path = EXPERIMENTS_RESULTS_DIR,
        sim_results_dir: Path = SIMULATION_RESULTS_DIR,
    ) -> None:
        self.db_path = Path(db_path)
        self.regularized_path = Path(regularized_path)
        self.results_dir = Path(results_dir)
        self.sim_results_dir = Path(sim_results_dir)
        self._lock = threading.RLock()
        self._settings = OptimizationSettings(
            policy_name=DEFAULT_POLICY_NAME,  # type: ignore[arg-type]
            top_n_skus=DEFAULT_TOP_N_SKUS,
            service_level=DEFAULT_SERVICE_LEVEL,
            base_lead_time_days=DEFAULT_BASE_LEAD_TIME,
        )

    def get_settings(self) -> OptimizationSettings:
        with self._lock:
            return self._settings.model_copy()

    def update_settings(self, settings: OptimizationSettings) -> OptimizationSettings:
        with self._lock:
            self._settings = settings.model_copy()
            return self._settings

    def get_health(self) -> Dict[str, Any]:
        agent = SupplyChainAgentService(
            regularized_data_path=self.regularized_path,
            db_path=self.db_path,
            results_dir=self.results_dir,
        )
        return agent.get_database_health()

    def get_report(
        self,
        *,
        settings: Optional[OptimizationSettings] = None,
        force_refresh: bool = False,
    ) -> AgentExecutionReport:
        with self._lock:
            active = settings or self._settings
            agent = SupplyChainAgentService(
                regularized_data_path=self.regularized_path,
                db_path=self.db_path,
                results_dir=self.results_dir,
            )
            report = agent.run_workflow(
                top_n_skus=active.top_n_skus,
                policy_name=active.policy_name,
                service_level=active.service_level,
                base_lead_time_days=active.base_lead_time_days,
                force_refresh=force_refresh,
            )
            if report.status == "FAILED":
                raise RuntimeError("; ".join(report.errors) or "Backend pipeline failed.")
            return report

    def get_aggregate_demand_series(
        self,
        recommendations: List[Dict[str, Any]],
        lookback_days: int = 45,
    ) -> List[Dict[str, Any]]:
        if not recommendations:
            return []
        sku_ids = [str(r["sku_id"]) for r in recommendations]
        test_end = datetime.strptime(DEFAULT_TEST_END_DATE, "%Y-%m-%d").date()

        sales_df = load_regularized_sales(str(self.regularized_path))
        subset = sales_df[sales_df["sku_id"].isin(sku_ids) & (sales_df["sale_date"] <= test_end)]
        hist_df = (
            subset.groupby("sale_date", as_index=False)["units_sold"]
            .sum()
            .sort_values("sale_date")
            .tail(lookback_days)
        )

        points: List[Dict[str, Any]] = [
            {
                "date": row["sale_date"].isoformat(),
                "actual_units": round(float(row["units_sold"]), 2),
                "forecast_units": None,
            }
            for _, row in hist_df.iterrows()
        ]

        horizon_len = max((len(r.get("point_forecasts") or []) for r in recommendations), default=0)
        if horizon_len > 0:
            if points:
                # Bridge forecast line smoothly from the final actual point
                points[-1]["forecast_units"] = points[-1]["actual_units"]
            for step in range(horizon_len):
                total_step = sum(
                    float((r.get("point_forecasts") or [])[step])
                    for r in recommendations
                    if len(r.get("point_forecasts") or []) > step
                )
                fc_date = (test_end + pd.Timedelta(days=step + 1)).isoformat()
                points.append(
                    {
                        "date": fc_date,
                        "actual_units": None,
                        "forecast_units": round(total_step, 2),
                    }
                )
        return points

    def get_sku_sales_trend(self, sku_id: str, days: int = 30) -> List[Dict[str, Any]]:
        sales_df = load_regularized_sales(str(self.regularized_path))
        test_end = datetime.strptime(DEFAULT_TEST_END_DATE, "%Y-%m-%d").date()
        sku_df = (
            sales_df[(sales_df["sku_id"] == str(sku_id)) & (sales_df["sale_date"] <= test_end)]
            .sort_values("sale_date")
            .tail(days)
        )
        return [
            {"date": row["sale_date"].isoformat(), "units_sold": round(float(row["units_sold"]), 2)}
            for _, row in sku_df.iterrows()
        ]

    def generate_sku_forecast(
        self,
        *,
        sku_id: str,
        model_name: str = "Ridge",
        history_window_days: int = 60,
    ) -> Dict[str, Any]:
        sales_df = load_regularized_sales(str(self.regularized_path))
        sku_df = sales_df[sales_df["sku_id"] == str(sku_id)].copy().sort_values("sale_date").reset_index(drop=True)
        if sku_df.empty:
            raise KeyError(f"No historical sales found for SKU '{sku_id}'.")

        train_end = datetime.strptime(DEFAULT_TRAIN_END_DATE, "%Y-%m-%d").date()
        val_end = datetime.strptime(DEFAULT_VAL_END_DATE, "%Y-%m-%d").date()
        test_end = datetime.strptime(DEFAULT_TEST_END_DATE, "%Y-%m-%d").date()

        if model_name == "Ridge":
            forecaster = RidgeForecaster(alpha=1.0, horizon_days=7, min_history_days=28, random_state=RANDOM_SEED)
            display_name = "Smart Pattern Forecast"
            plain_exp = "Uses recent sales trends and day-of-week buying patterns to project demand over the next 7 days."
        elif model_name == "MA7":
            forecaster = MA7Forecaster(window_size=7, horizon_days=7)
            display_name = "7-Day Rolling Average"
            plain_exp = "Uses the past 7 days of average sales to project steady demand for the coming week."
        elif model_name == "Naive":
            forecaster = NaiveForecaster(horizon_days=7)
            display_name = "Last-Day Carryover"
            plain_exp = "Uses the most recent day's sales volume as the baseline expectation for the next 7 days."
        else:
            raise ValueError(f"Unsupported forecast model: {model_name}")

        eval_summary = run_chronological_evaluation_single_sku(
            sku_df=sku_df,
            forecaster=forecaster,
            train_end_date=train_end,
            val_end_date=val_end,
            test_end_date=test_end,
            horizon_days=7,
            stride_days=7,
            target_col="units_sold",
        )

        full_history = sku_df[sku_df["sale_date"] <= test_end].copy()
        forecaster.fit(full_history, target_col="units_sold")
        forecaster.set_sigma_e(eval_summary.validation_sigma_e)
        fc_res = forecaster.predict(full_history, target_col="units_sold")

        recent_hist = full_history.tail(history_window_days)
        history_points = [
            {"date": row["sale_date"].isoformat(), "units_sold": round(float(row["units_sold"]), 2)}
            for _, row in recent_hist.iterrows()
        ]

        forecast_points = []
        for step, val in enumerate(fc_res.point_forecasts, start=1):
            fc_dt = test_end + pd.Timedelta(days=step)
            forecast_points.append(
                {
                    "step": f"Day {step}",
                    "date": fc_dt.isoformat(),
                    "predicted_units": round(float(val), 2),
                    "lower_bound": max(0.0, round(float(val) - 1.96 * eval_summary.validation_sigma_e, 2)),
                    "upper_bound": round(float(val) + 1.96 * eval_summary.validation_sigma_e, 2),
                }
            )

        mae = round(float(eval_summary.overall_mae), 2)
        daily_mean = round(float(fc_res.daily_mean_demand), 2)
        if daily_mean <= 0:
            rel_label, rel_tone = "Low Volume", "neutral"
        else:
            ratio = mae / max(daily_mean, 1.0)
            if ratio <= 0.35:
                rel_label, rel_tone = "High Reliability", "success"
            elif ratio <= 0.70:
                rel_label, rel_tone = "Moderate Reliability", "warning"
            else:
                rel_label, rel_tone = "Variable Demand", "critical"

        desc_map = get_product_descriptions()
        recent_30_mean = round(float(full_history.tail(30)["units_sold"].mean()), 2)

        return {
            "sku_id": str(sku_id),
            "product_name": desc_map.get(str(sku_id), f"Product {sku_id}"),
            "horizon_days": 7,
            "history": history_points,
            "forecast": forecast_points,
            "metrics": {
                "model_name": model_name,
                "model_display_name": display_name,
                "overall_mae": mae,
                "overall_rmse": round(float(eval_summary.overall_rmse), 2),
                "validation_sigma_e": round(float(eval_summary.validation_sigma_e), 2),
                "total_7day_forecast": round(float(fc_res.total_forecast_demand), 2),
                "daily_mean_forecast": daily_mean,
                "recent_30day_mean": recent_30_mean,
                "reliability_label": rel_label,
                "reliability_tone": rel_tone,
                "plain_explanation": plain_exp,
            },
        }

    def get_sku_model_comparisons(self, sku_id: str) -> Dict[str, Any]:
        desc_map = get_product_descriptions()
        comparisons = []
        for m_name in ("Ridge", "MA7", "Naive"):
            try:
                fc = self.generate_sku_forecast(sku_id=sku_id, model_name=m_name, history_window_days=30)
                m = fc["metrics"]
                comparisons.append(
                    {
                        "model": m_name,
                        "mae": m["overall_mae"],
                        "rmse": m["overall_rmse"],
                        "sigma_e": m["validation_sigma_e"],
                        "total_7day_forecast": m["total_7day_forecast"],
                    }
                )
            except Exception:
                continue
        return {
            "sku_id": str(sku_id),
            "product_name": desc_map.get(str(sku_id), f"Product {sku_id}"),
            "comparisons": comparisons,
        }

    def get_supplier_messages(self) -> List[Dict[str, Any]]:
        desc_map = get_product_descriptions()
        msgs = get_supplier_messages(db_path=self.db_path)

        if msgs:
            df = pd.DataFrame(msgs)
            if "sku_id" in df.columns:
                df = df[~df["sku_id"].astype(str).str.startswith(_TEST_SKU_PREFIXES)].copy()
            if "id" in df.columns:
                df = df.sort_values("id", ascending=False)
            df = df.drop_duplicates(
                subset=["supplier_id", "sku_id", "message_text", "risk_status"],
                keep="first",
            ).reset_index(drop=True)
            rows = df.to_dict(orient="records")
        else:
            rep = self.get_report()
            rows = [
                {
                    "id": idx,
                    "supplier_id": r.get("supplier_id", f"SUP_{r['sku_id']}"),
                    "sku_id": r["sku_id"],
                    "sent_date": None,
                    "message_text": r["supplier_risk_evidence"],
                    "risk_status": r["supplier_risk_status"],
                    "extracted_delay_days": r.get("extracted_delay_days"),
                    "evidence_snippet": r["supplier_risk_evidence"],
                    "is_synthetic": 1 if r.get("is_synthetic_signal") else 0,
                    "confidence_score": r.get("confidence_score", 1.0),
                }
                for idx, r in enumerate(rep.recommendations, start=1)
            ]

        formatted: List[Dict[str, Any]] = []
        for idx, r in enumerate(rows, start=1):
            sku = str(r.get("sku_id") or "")
            status = str(r.get("risk_status") or "UNCLASSIFIED")
            meta = RISK_LABEL_MAP.get(status, RISK_LABEL_MAP["UNCLASSIFIED"])
            delay_raw = r.get("extracted_delay_days")
            delay_days = int(delay_raw) if pd.notna(delay_raw) and delay_raw is not None and int(delay_raw) > 0 else None
            msg_text = str(r.get("message_text") or "")
            evidence = str(r.get("evidence_snippet") or msg_text)
            is_syn = bool(r.get("is_synthetic"))
            reason = (
                extract_delay_reason(evidence)
                if status == "CONFIRMED_DELAY"
                else (summarize_text(evidence, 64) if status == "POTENTIAL_DISRUPTION" else None)
            )
            row_id = r.get("id") or idx
            msg_id = f"MSG_{row_id}_{r.get('supplier_id', 'SUP')}_{sku}"

            formatted.append(
                {
                    "message_id": msg_id,
                    "supplier_id": str(r.get("supplier_id") or f"SUP_{sku}"),
                    "sku_id": sku,
                    "product_name": desc_map.get(sku, f"Product {sku}") if sku else "General",
                    "sent_date": str(r["sent_date"]) if pd.notna(r.get("sent_date")) and r.get("sent_date") else None,
                    "message_text": msg_text,
                    "summary": summarize_text(msg_text, 68),
                    "evidence_snippet": evidence,
                    "risk_status": status,
                    "classification_label": meta["label"],
                    "reported_delay_days": delay_days,
                    "reason": reason,
                    "what_it_means": meta["meaning"],
                    "suggested_attention": meta["attention"],
                    "is_synthetic": is_syn,
                    "provenance_label": "Simulated Scenario" if is_syn else "Actual Communication",
                    "confidence_score": float(r.get("confidence_score") or 1.0),
                    "_rank": ATTENTION_RANK.get(status, 9),
                }
            )

        formatted.sort(key=lambda x: (x["_rank"], x["supplier_id"]))
        for item in formatted:
            item.pop("_rank", None)
        return formatted

    def analyze_custom_message(self, message_text: str, supplier_id: str = "SUP_MANUAL") -> Dict[str, Any]:
        sig = classify_supplier_message(
            message_text=message_text,
            supplier_id=supplier_id,
            message_date=date.today(),
            is_synthetic=False,
        )
        status = sig.status.value
        meta = RISK_LABEL_MAP.get(status, RISK_LABEL_MAP["UNCLASSIFIED"])
        delay_days = sig.reported_delay_days if (sig.reported_delay_days or 0) > 0 else None
        reason = (
            extract_delay_reason(sig.evidence_text)
            if status == "CONFIRMED_DELAY"
            else (summarize_text(sig.evidence_text, 64) if status == "POTENTIAL_DISRUPTION" else None)
        )
        return {
            "risk_status": status,
            "classification_label": meta["label"],
            "reported_delay_days": delay_days,
            "evidence_text": sig.evidence_text,
            "reason": reason,
            "what_it_means": meta["meaning"],
            "suggested_attention": meta["attention"],
            "confidence_score": float(sig.confidence_score),
        }

    def get_simulation_comparison(
        self,
        *,
        top_n_skus: Optional[int] = None,
        service_level: Optional[float] = None,
        base_lead_time_days: Optional[int] = None,
        random_seed: int = RANDOM_SEED,
        force_run: bool = False,
        save_artifacts: bool = True,
    ) -> Dict[str, Any]:
        active = self.get_settings()
        n_skus = top_n_skus or active.top_n_skus
        svc_lvl = service_level or active.service_level
        lead_time = base_lead_time_days or active.base_lead_time_days
        desc_map = get_product_descriptions()

        agg_path = self.sim_results_dir / "aggregate_metrics.json"
        sku_path = self.sim_results_dir / "sku_level_results.csv"

        if not force_run and agg_path.exists() and sku_path.exists():
            try:
                with open(agg_path, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                cfg = saved.get("simulation_config", {})
                skus_eval = saved.get("skus_evaluated", [])
                if (
                    len(skus_eval) == n_skus
                    and abs(float(cfg.get("service_level_target", 0.0)) - svc_lvl) < 1e-6
                    and int(cfg.get("base_lead_time_days", -1)) == lead_time
                ):
                    sku_df = pd.read_csv(sku_path, dtype={"sku_id": str})
                    policies = [
                        {**row, "display_name": STRATEGY_DISPLAY_NAMES.get(row["policy_name"], row["policy_name"])}
                        for row in saved.get("policy_comparison", [])
                    ]
                    sku_rows = [
                        {
                            **row,
                            "product_name": desc_map.get(str(row["sku_id"]), f"Product {row['sku_id']}"),
                        }
                        for row in sku_df.to_dict(orient="records")
                    ]
                    period = saved.get("simulation_period", {})
                    return {
                        "selected_policy": active.policy_name,
                        "start_date": str(period.get("start_date", "")),
                        "end_date": str(period.get("end_date", "")),
                        "simulation_days": int(period.get("simulation_days", 0)),
                        "skus_evaluated": skus_eval,
                        "config": cfg,
                        "policies": policies,
                        "sku_results": sku_rows,
                    }
            except Exception:
                pass

        with self._lock:
            sim_service = SimulationService(data_path=self.regularized_path, results_dir=self.sim_results_dir)
            cfg = SimulationConfig(
                base_lead_time_days=lead_time,
                service_level_target=svc_lvl,
                random_seed=random_seed,
            )
            report = sim_service.run_comparison(
                top_n_skus=n_skus,
                config=cfg,
                save_artifacts=save_artifacts,
            )
            policies = [
                {**row, "display_name": STRATEGY_DISPLAY_NAMES.get(row["policy_name"], row["policy_name"])}
                for row in report.comparison_rows
            ]
            sku_rows = []
            for p_res in report.policies.values():
                for sr in p_res.sku_results:
                    m = sr.metrics
                    sku_rows.append(
                        {
                            "sku_id": m.sku_id,
                            "product_name": desc_map.get(str(m.sku_id), f"Product {m.sku_id}"),
                            "policy_name": m.policy_name,
                            "total_demand": m.total_demand,
                            "units_fulfilled": m.units_fulfilled,
                            "units_unfulfilled": m.units_unfulfilled,
                            "stockout_days": m.stockout_days,
                            "stockout_frequency": m.stockout_frequency,
                            "fill_rate": m.fill_rate,
                            "average_inventory": m.average_inventory,
                            "total_holding_cost": m.total_holding_cost,
                            "ordering_cost": m.ordering_cost,
                            "stockout_cost": m.stockout_cost,
                            "total_inventory_cost": m.total_inventory_cost,
                            "number_of_purchase_orders": m.number_of_purchase_orders,
                            "average_replenishment_lead_time": m.average_replenishment_lead_time,
                        }
                    )
            return {
                "selected_policy": active.policy_name,
                "start_date": report.start_date,
                "end_date": report.end_date,
                "simulation_days": report.simulation_days,
                "skus_evaluated": report.skus_evaluated,
                "config": report.config,
                "policies": policies,
                "sku_results": sku_rows,
            }


# Singleton backend coordinator shared across FastAPI routers
app_service = BackendApplicationService()
