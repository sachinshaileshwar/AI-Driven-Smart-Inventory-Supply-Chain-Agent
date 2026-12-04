"""Data loading, caching, and backend integration layer for the Streamlit dashboard.

Connects directly to:
- SQLite database (data/database/inventory.db)
- Preprocessed continuous daily sales (data/processed/daily_sales_regularized.csv)
- Raw product descriptions (data/raw/online_retail.csv)
- Forecasting models (Ridge, MA7, Naive)
- Supplier risk classifier and message parser
- End-to-end pipeline runner (src/pipeline.py)
"""

from __future__ import annotations

from datetime import date, datetime
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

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
from src.data.db import get_db_connection, get_supplier_messages
from src.forecasting.base import ForecastResult
from src.forecasting.baselines import MA7Forecaster, NaiveForecaster
from src.forecasting.evaluation import run_chronological_evaluation_single_sku
from src.forecasting.ml_forecaster import RidgeForecaster
from src.pipeline import run_pipeline, select_benchmark_skus
from src.supplier_risk.classifier import classify_supplier_message
from src.supplier_risk.models import SupplierRiskSignal


# ---------------------------------------------------------------------------
# 1. Product Description Lookup
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner=False)
def get_product_descriptions(
    raw_path: Path = DEFAULT_RAW_ONLINE_RETAIL_PATH,
) -> Dict[str, str]:
    """Load SKU -> Description mapping from raw transaction data."""
    if not raw_path.exists():
        return {}
    try:
        df = pd.read_csv(
            raw_path,
            encoding="ISO-8859-1",
            usecols=["StockCode", "Description"],
            low_memory=False,
        )
        df = df.dropna().drop_duplicates("StockCode")
        mapping = dict(
            zip(
                df["StockCode"].astype(str).str.strip(),
                df["Description"].astype(str).str.strip(),
            )
        )
        return mapping
    except Exception:
        return {}


def get_sku_display_name(sku_id: str, desc_map: Optional[Dict[str, str]] = None) -> str:
    """Return friendly product title for an SKU."""
    if desc_map is None:
        desc_map = get_product_descriptions()
    desc = desc_map.get(str(sku_id).strip())
    if desc:
        return f"{desc} ({sku_id})"
    return f"Product {sku_id}"


# ---------------------------------------------------------------------------
# 2. Daily Sales Data Loading
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner=False)
def load_regularized_sales(
    data_path: Path = DEFAULT_REGULARIZED_SALES_PATH,
) -> pd.DataFrame:
    """Load preprocessed regularized daily sales data."""
    if not data_path.exists():
        raise FileNotFoundError(f"Sales dataset not found: {data_path}")
    df = pd.read_csv(data_path, dtype={"sku_id": str}, low_memory=False)
    df["sale_date"] = pd.to_datetime(df["sale_date"]).dt.date
    return df


@st.cache_data(show_spinner=False)
def get_sku_sales_history(
    sku_id: str,
    data_path: Path = DEFAULT_REGULARIZED_SALES_PATH,
) -> pd.DataFrame:
    """Retrieve chronologically sorted daily records for a single SKU."""
    all_df = load_regularized_sales(data_path)
    sku_df = (
        all_df[all_df["sku_id"] == str(sku_id)]
        .copy()
        .sort_values("sale_date")
        .reset_index(drop=True)
    )
    return sku_df


# ---------------------------------------------------------------------------
# 3. Pipeline Results Loading & Caching
# ---------------------------------------------------------------------------

def load_agent_report(
    top_n_skus: int = 10,
    policy_name: str = "Policy C",
    service_level: float = 0.95,
    base_lead_time: int = 7,
    force_refresh: bool = False,
    results_dir: Path = EXPERIMENTS_RESULTS_DIR,
):
    """Run or load the centralized SupplyChainAgentService workflow report."""
    from src.agent.service import SupplyChainAgentService

    service = SupplyChainAgentService(results_dir=results_dir)
    return service.run_workflow(
        top_n_skus=top_n_skus,
        policy_name=policy_name,
        service_level=service_level,
        base_lead_time_days=base_lead_time,
        force_refresh=force_refresh,
    )


def load_pipeline_results(
    top_n_skus: int = 10,
    policy_name: str = "Policy C",
    service_level: float = 0.95,
    base_lead_time: int = 7,
    force_refresh: bool = False,
    results_dir: Path = EXPERIMENTS_RESULTS_DIR,
) -> List[dict]:
    """Retrieve structured pipeline recommendations via SupplyChainAgentService."""
    report = load_agent_report(
        top_n_skus=top_n_skus,
        policy_name=policy_name,
        service_level=service_level,
        base_lead_time=base_lead_time,
        force_refresh=force_refresh,
        results_dir=results_dir,
    )
    if report.status == "FAILED" and report.errors:
        raise RuntimeError("; ".join(report.errors))
    return report.recommendations


# ---------------------------------------------------------------------------
# 4. Interactive Live SKU Forecasting
# ---------------------------------------------------------------------------

def run_live_sku_forecast(
    sku_id: str,
    model_name: str = "Ridge",
) -> Tuple[pd.DataFrame, List[dict], Dict[str, float]]:
    """Generate an on-demand forecast for a specific SKU.

    Parameters
    ----------
    sku_id : str
        Target SKU identifier.
    model_name : str
        One of 'Ridge', 'MA7', 'Naive'.

    Returns
    -------
    history_df : pd.DataFrame
        Historical actual daily sales.
    forecast_points : List[dict]
        Projected dates and predicted demand units for t+1 ... t+7.
    metrics : Dict[str, float]
        Out-of-sample MAE, RMSE, and validation residual std (sigma_e).
    """
    sku_df = get_sku_sales_history(sku_id)
    if sku_df.empty:
        raise ValueError(f"No historical sales data found for SKU: {sku_id}")

    train_end = datetime.strptime(DEFAULT_TRAIN_END_DATE, "%Y-%m-%d").date()
    val_end = datetime.strptime(DEFAULT_VAL_END_DATE, "%Y-%m-%d").date()
    test_end = datetime.strptime(DEFAULT_TEST_END_DATE, "%Y-%m-%d").date()

    # Instantiate selected forecaster
    if model_name == "Ridge":
        forecaster = RidgeForecaster(
            alpha=1.0, horizon_days=7, min_history_days=28, random_state=RANDOM_SEED
        )
    elif model_name == "MA7":
        forecaster = MA7Forecaster(window_size=7, horizon_days=7)
    elif model_name == "Naive":
        forecaster = NaiveForecaster(horizon_days=7)
    else:
        raise ValueError(f"Unknown forecasting model: {model_name}")

    # Evaluate out-of-sample metrics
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

    # Generate forward point forecast using full historical series
    full_history = sku_df[sku_df["sale_date"] <= test_end].copy()
    forecaster.fit(full_history, target_col="units_sold")
    forecaster.set_sigma_e(eval_summary.validation_sigma_e)
    forecast_res = forecaster.predict(full_history, target_col="units_sold")

    # Build point forecasts list
    forecast_points = []
    base_dt = test_end
    for step, val in enumerate(forecast_res.point_forecasts, start=1):
        fc_date = base_dt + pd.Timedelta(days=step)
        forecast_points.append(
            {
                "horizon_step": f"Day {step} (t+{step})",
                "forecast_date": fc_date,
                "predicted_units": round(val, 2),
                "lower_bound": max(0.0, round(val - 1.96 * eval_summary.validation_sigma_e, 2)),
                "upper_bound": round(val + 1.96 * eval_summary.validation_sigma_e, 2),
            }
        )

    metrics = {
        "overall_mae": round(eval_summary.overall_mae, 2),
        "overall_rmse": round(eval_summary.overall_rmse, 2),
        "validation_sigma_e": round(eval_summary.validation_sigma_e, 2),
        "total_7day_forecast": round(forecast_res.total_forecast_demand, 2),
        "daily_mean_forecast": round(forecast_res.daily_mean_demand, 2),
    }

    return full_history, forecast_points, metrics


# ---------------------------------------------------------------------------
# 5. Database Message & Recommendation Fetching
# ---------------------------------------------------------------------------

def load_persisted_supplier_messages(
    db_path: Path = DEFAULT_DB_PATH,
    exclude_test_placeholders: bool = True,
) -> pd.DataFrame:
    """Retrieve logged supplier messages from SQLite."""
    msgs = get_supplier_messages(db_path=db_path)
    if not msgs:
        return pd.DataFrame()
    df = pd.DataFrame(msgs)
    if exclude_test_placeholders and "sku_id" in df.columns:
        test_prefixes = ("SKU_HIGH", "SKU_MOD", "SKU_TEST", "SKU_INT", "SKU_A", "SKU_B", "SKU_C")
        df = df[~df["sku_id"].astype(str).str.startswith(test_prefixes)].copy()
    if df.empty:
        return df
    desc_map = get_product_descriptions()
    df["product_name"] = df["sku_id"].apply(
        lambda s: desc_map.get(str(s), f"Product {s}") if s else "All Products"
    )
    return df


def load_persisted_recommendations(
    db_path: Path = DEFAULT_DB_PATH,
) -> pd.DataFrame:
    """Retrieve recommendation logs from SQLite."""
    if not db_path.exists():
        return pd.DataFrame()
    with get_db_connection(db_path) as conn:
        try:
            df = pd.read_sql_query(
                """
                SELECT id, sku_id, log_date, policy_name, on_hand_stock,
                       pipeline_stock, reorder_point, recommended_quantity,
                       reorder_triggered, rationale_text
                FROM recommendation_logs
                ORDER BY id DESC
                """,
                conn,
            )
            desc_map = get_product_descriptions()
            df["product_name"] = df["sku_id"].apply(
                lambda s: desc_map.get(str(s), f"Product {s}")
            )
            return df
        except Exception:
            return pd.DataFrame()


# ---------------------------------------------------------------------------
# 6. Interactive Message Analysis Sandbox
# ---------------------------------------------------------------------------

def parse_user_message(
    message_text: str,
    supplier_id: str = "SUP_SAMPLE",
) -> SupplierRiskSignal:
    """Run real NLP parser/classifier on user-submitted text."""
    return classify_supplier_message(
        message_text=message_text,
        supplier_id=supplier_id,
        message_date=date.today(),
        is_synthetic=False,
    )


# ---------------------------------------------------------------------------
# 7. Aggregated Historical & Forecast Demand Series (Overview Chart)
# ---------------------------------------------------------------------------

def get_aggregate_demand_series(
    results: List[Dict[str, Any]],
    lookback_days: int = 45,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Aggregate actual daily demand and 7-day forecast across monitored SKUs.

    Returns
    -------
    hist_df : pd.DataFrame
        Columns ['sale_date', 'units_sold'] for the last ``lookback_days`` up to
        ``DEFAULT_TEST_END_DATE``.
    fc_df : pd.DataFrame
        Columns ['forecast_date', 'predicted_units'] for t+1 ... t+7.
    """
    if not results:
        return pd.DataFrame(columns=["sale_date", "units_sold"]), pd.DataFrame(
            columns=["forecast_date", "predicted_units"]
        )

    sku_ids = [str(r["sku_id"]) for r in results]
    test_end = datetime.strptime(DEFAULT_TEST_END_DATE, "%Y-%m-%d").date()

    try:
        all_sales = load_regularized_sales()
        subset = all_sales[
            all_sales["sku_id"].isin(sku_ids) & (all_sales["sale_date"] <= test_end)
        ]
        hist_df = (
            subset.groupby("sale_date", as_index=False)["units_sold"]
            .sum()
            .sort_values("sale_date")
            .tail(lookback_days)
            .reset_index(drop=True)
        )
    except Exception:
        hist_df = pd.DataFrame(columns=["sale_date", "units_sold"])

    # Aggregate 7-day point forecasts across SKUs
    horizon_len = max((len(r.get("point_forecasts") or []) for r in results), default=0)
    fc_rows = []
    if horizon_len > 0:
        for step in range(horizon_len):
            total_step = sum(
                float((r.get("point_forecasts") or [])[step])
                for r in results
                if len(r.get("point_forecasts") or []) > step
            )
            fc_date = test_end + pd.Timedelta(days=step + 1)
            fc_rows.append({"forecast_date": fc_date, "predicted_units": round(total_step, 2)})

    fc_df = pd.DataFrame(fc_rows) if fc_rows else pd.DataFrame(columns=["forecast_date", "predicted_units"])
    return hist_df, fc_df


# ---------------------------------------------------------------------------
# 8. Three-Policy Inventory Simulation Comparison
# ---------------------------------------------------------------------------

def load_simulation_comparison(
    top_n_skus: int = 5,
    selected_policy: str = "Policy C",
    service_level: float = 0.95,
    base_lead_time: int = 7,
    save_artifacts: bool = False,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Load saved 3-policy simulation results or run SimulationService on demand."""
    from src.agent.service import SupplyChainAgentService
    from src.simulation.service import SIMULATION_RESULTS_DIR

    agg_path = SIMULATION_RESULTS_DIR / "aggregate_metrics.json"
    sku_path = SIMULATION_RESULTS_DIR / "sku_level_results.csv"

    if not force_refresh and agg_path.exists() and sku_path.exists():
        try:
            with open(agg_path, "r", encoding="utf-8") as f:
                saved = json.load(f)
            cfg = saved.get("simulation_config", {})
            skus_eval = saved.get("skus_evaluated", [])
            if (
                len(skus_eval) == top_n_skus
                and abs(float(cfg.get("service_level_target", 0.0)) - service_level) < 1e-6
                and int(cfg.get("base_lead_time_days", -1)) == base_lead_time
            ):
                sku_df = pd.read_csv(sku_path, dtype={"sku_id": str})
                sim_data = {
                    "created_at": saved.get("created_at"),
                    "simulation_period": saved.get("simulation_period", {}),
                    "skus_evaluated": skus_eval,
                    "config": cfg,
                    "reproducibility": saved.get("reproducibility", {}),
                    "policy_comparison": saved.get("policy_comparison", []),
                    "sku_level_performance": sku_df.to_dict(orient="records"),
                    "artifact_paths": {
                        "aggregate_metrics_json": str(agg_path),
                        "sku_level_results_csv": str(sku_path),
                    },
                }
                sim_data["selected_policy"] = selected_policy
                selected_rows = [
                    r for r in sim_data["policy_comparison"]
                    if r.get("policy_name") == selected_policy
                ]
                sim_data["selected_policy_metrics"] = selected_rows[0] if selected_rows else None
                return sim_data
        except Exception:
            pass

    service = SupplyChainAgentService()
    sim_data = service.run_simulation_comparison(
        top_n_skus=top_n_skus,
        service_level=service_level,
        base_lead_time_days=base_lead_time,
        save_artifacts=save_artifacts,
    )
    sim_data["selected_policy"] = selected_policy
    selected_rows = [
        r for r in sim_data.get("policy_comparison", [])
        if r.get("policy_name") == selected_policy
    ]
    sim_data["selected_policy_metrics"] = selected_rows[0] if selected_rows else None
    return sim_data



