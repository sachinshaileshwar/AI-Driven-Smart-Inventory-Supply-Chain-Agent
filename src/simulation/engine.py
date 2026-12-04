"""Chronological 5-phase inventory simulation engine (ARCHITECTURE.md §16.1).

Canonical Daily Event Sequence (for each day t):
  Phase 1 (Morning, 08:00):   Shipment Arrivals (POs with actual_delivery_date == t)
  Phase 2 (Mid-Day, 12:00):   Demand Realization & Fulfillment (Lost-Sales Paradigm)
  Phase 3 (Afternoon, 16:00): Information Ingestion & Forecasting (strictly <= t)
  Phase 4 (End-of-Day, 18:00): Inventory Position & Replenishment Decision
  Phase 5 (Night, 23:59):     Cost Accounting & State Ledger
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Dict, List, Optional, Sequence

import pandas as pd

from src.forecasting.base import BaseForecaster, ForecastResult
from src.forecasting.baselines import MA7Forecaster
from src.simulation.metrics import compute_sku_metrics
from src.simulation.models import (
    DailySimulationRecord,
    PurchaseOrder,
    SimulationConfig,
    SKUSimulationResult,
    SupplierScheduleEvent,
)
from src.simulation.policies import evaluate_policy_decision
from src.supplier_risk.classifier import classify_supplier_message
from src.supplier_risk.synthetic_generator import SyntheticSupplierMessageGenerator


def build_supplier_schedule(
    *,
    sku_id: str,
    supplier_id: str,
    sim_dates: Sequence[date],
    seed: int,
    p_event: float = 0.25,
    p_explicit: float = 0.55,
) -> Dict[date, SupplierScheduleEvent]:
    """Generate a deterministic daily supplier risk & delay schedule.

    Uses ``SyntheticSupplierMessageGenerator`` and ``classify_supplier_message``
    with strict separation between visible parsed signals and latent realized delays.
    """
    generator = SyntheticSupplierMessageGenerator(
        seed=seed,
        p_event=p_event,
        p_explicit=p_explicit,
    )
    schedule: Dict[date, SupplierScheduleEvent] = {}
    for d in sim_dates:
        rec = generator.generate_message(
            supplier_id=supplier_id,
            sent_date=d,
            sku_id=sku_id,
        )
        signal = classify_supplier_message(
            message_text=rec.message_text,
            supplier_id=supplier_id,
            message_id=rec.message_id,
            message_date=d,
            is_synthetic=True,
        )
        realized_delay = int(rec.ground_truth_delay_days or 0)
        schedule[d] = SupplierScheduleEvent(
            event_date=d,
            visible_signal=signal,
            realized_delay_days=max(0, realized_delay),
        )
    return schedule


def generate_leak_free_forecasts(
    *,
    sku_id: str,
    full_sku_df: pd.DataFrame,
    sim_dates: Sequence[date],
    forecaster: Optional[BaseForecaster] = None,
    sigma_e: float = 0.0,
    horizon_days: int = 7,
) -> Dict[date, ForecastResult]:
    """Generate chronological forecasts using strictly observations <= decision date t.

    Precomputing these once per SKU allows Policy B and Policy C to share
    identical leak-free forecast vectors on every simulation day.
    """
    if full_sku_df.empty:
        return {}

    df = full_sku_df.sort_values("sale_date").reset_index(drop=True)
    model = forecaster or MA7Forecaster(window_size=7, horizon_days=horizon_days)
    forecasts: Dict[date, ForecastResult] = {}

    for d in sim_dates:
        # Strict temporal cutoff: future dates > d are inaccessible
        history_up_to_d = df[df["sale_date"] <= d]
        if len(history_up_to_d) < 2:
            continue
        try:
            model.fit(history_up_to_d, target_col="units_sold")
            if sigma_e > 0.0:
                model.set_sigma_e(sigma_e)
            fc = model.predict(history_up_to_d, target_col="units_sold")
            forecasts[d] = fc
        except Exception:
            # Fallback to trailing 7-day mean strictly <= d
            tail_vals = history_up_to_d["units_sold"].tail(7).astype(float).tolist()
            mean_val = sum(tail_vals) / len(tail_vals) if tail_vals else 0.0
            forecasts[d] = ForecastResult(
                sku_id=sku_id,
                forecast_date=d,
                horizon_days=horizon_days,
                point_forecasts=[max(0.0, mean_val)] * horizon_days,
                total_forecast_demand=max(0.0, mean_val) * horizon_days,
                daily_mean_demand=max(0.0, mean_val),
                forecast_std_error=max(0.0, sigma_e),
                model_name=getattr(model, "model_name", "FallbackMean"),
            )
    return forecasts


def run_sku_simulation(
    *,
    sku_id: str,
    policy_name: str,
    full_sku_df: pd.DataFrame,
    sim_start_date: date,
    sim_end_date: date,
    initial_inventory: float,
    unit_cost: float,
    config: SimulationConfig,
    supplier_id: Optional[str] = None,
    supplier_schedule: Optional[Dict[date, SupplierScheduleEvent]] = None,
    precomputed_forecasts: Optional[Dict[date, ForecastResult]] = None,
    forecaster: Optional[BaseForecaster] = None,
    sigma_e: float = 0.0,
) -> SKUSimulationResult:
    """Run a chronological daily simulation for one SKU under a single policy.

    Raises ValueError if simulation window has no demand observations or
    if initial_inventory / unit_cost are invalid.
    """
    if initial_inventory < 0.0:
        raise ValueError(f"initial_inventory must be >= 0, got {initial_inventory}")
    if unit_cost <= 0.0:
        raise ValueError(f"unit_cost must be > 0, got {unit_cost}")

    sup_id = supplier_id or f"SUP_{sku_id}"
    df = full_sku_df.copy().sort_values("sale_date").reset_index(drop=True)
    sim_df = df[(df["sale_date"] >= sim_start_date) & (df["sale_date"] <= sim_end_date)].copy()
    if sim_df.empty:
        raise ValueError(
            f"No demand observations for SKU '{sku_id}' in [{sim_start_date}, {sim_end_date}]."
        )

    sim_dates = sim_df["sale_date"].tolist()
    demands_by_date = dict(zip(sim_df["sale_date"], sim_df["units_sold"].astype(float)))

    if supplier_schedule is None:
        supplier_schedule = build_supplier_schedule(
            sku_id=sku_id,
            supplier_id=sup_id,
            sim_dates=sim_dates,
            seed=config.random_seed,
        )

    if precomputed_forecasts is None and policy_name in ("Policy B", "Policy C"):
        precomputed_forecasts = generate_leak_free_forecasts(
            sku_id=sku_id,
            full_sku_df=df,
            sim_dates=sim_dates,
            forecaster=forecaster,
            sigma_e=sigma_e,
            horizon_days=config.forecast_horizon_days,
        )

    # Pre-simulation historical demands for Policy A static baseline
    pre_sim_demands = df[df["sale_date"] < sim_start_date]["units_sold"].astype(float).tolist()

    h_daily = (unit_cost * config.annual_holding_rate) / 365.0
    p_unit = unit_cost * config.stockout_penalty_multiplier

    opening_inventory = float(initial_inventory)
    pipeline_inventory = 0.0
    open_orders: List[PurchaseOrder] = []
    all_orders: List[PurchaseOrder] = []
    daily_records: List[DailySimulationRecord] = []
    po_counter = 0

    for day_idx, sim_date in enumerate(sim_dates, start=1):
        # ── Phase 1: Morning (08:00) — Shipment Arrivals ─────────────────────
        arriving_units = 0.0
        still_open: List[PurchaseOrder] = []
        for po in open_orders:
            if not po.arrived and po.actual_delivery_date <= sim_date:
                arriving_units += float(po.quantity)
                po.arrived = True
                pipeline_inventory = max(0.0, pipeline_inventory - float(po.quantity))
            else:
                still_open.append(po)
        open_orders = still_open

        available_inventory = opening_inventory + arriving_units

        # ── Phase 2: Mid-Day (12:00) — Demand Realization & Fulfillment ──────
        d_t = max(0.0, float(demands_by_date[sim_date]))
        fulfilled = min(available_inventory, d_t)
        unfulfilled = max(0.0, d_t - available_inventory)
        closing_inventory = available_inventory - fulfilled

        # ── Phase 3: Afternoon (16:00) — Information Ingestion & Forecasting ─
        event = supplier_schedule.get(sim_date)
        visible_signal = event.visible_signal if event is not None else None
        realized_delay = event.realized_delay_days if event is not None else 0

        if policy_name == "Policy A":
            # Static baseline uses only pre-simulation history (no rolling forecast)
            hist_for_decision = pre_sim_demands if pre_sim_demands else [d_t]
            fc_for_decision = None
        else:
            # Strict temporal cutoff: only observations <= sim_date
            hist_for_decision = df[df["sale_date"] <= sim_date]["units_sold"].astype(float).tolist()
            fc_for_decision = (precomputed_forecasts or {}).get(sim_date)

        # ── Phase 4: End-of-Day (18:00) — Inventory Position & Replenishment ─
        rec = evaluate_policy_decision(
            policy_name=policy_name,
            sku_id=sku_id,
            supplier_id=sup_id,
            decision_date=sim_date,
            historical_demands=hist_for_decision,
            forecast_result=fc_for_decision,
            supplier_signal=visible_signal,
            on_hand_inventory=closing_inventory,
            pipeline_inventory=pipeline_inventory,
            unit_cost=unit_cost,
            config=config,
        )

        order_placed = bool(rec.should_reorder and rec.recommended_order_quantity > 0)
        order_qty = int(rec.recommended_order_quantity) if order_placed else 0
        order_date_val: Optional[date] = None
        expected_deliv_val: Optional[date] = None
        actual_deliv_val: Optional[date] = None

        if order_placed:
            po_counter += 1
            expected_lt = int(rec.effective_lead_time_days)
            actual_lt = int(config.base_lead_time_days + realized_delay)
            order_date_val = sim_date
            expected_deliv_val = sim_date + timedelta(days=expected_lt)
            actual_deliv_val = sim_date + timedelta(days=actual_lt)

            po = PurchaseOrder(
                po_id=f"PO_{policy_name.replace(' ', '')}_{sku_id}_{po_counter:04d}",
                sku_id=sku_id,
                policy_name=policy_name,
                order_date=order_date_val,
                quantity=order_qty,
                expected_delivery_date=expected_deliv_val,
                actual_delivery_date=actual_deliv_val,
                nominal_lead_time_days=config.base_lead_time_days,
                expected_lead_time_days=expected_lt,
                actual_lead_time_days=actual_lt,
                realized_delay_days=realized_delay,
                arrived=False,
            )
            open_orders.append(po)
            all_orders.append(po)
            pipeline_inventory += float(order_qty)

        # ── Phase 5: Night (23:59) — Cost Accounting & Ledger ────────────────
        holding_cost = closing_inventory * h_daily
        ordering_cost = config.order_fixed_cost if order_placed else 0.0
        stockout_cost = unfulfilled * p_unit
        total_daily_cost = holding_cost + ordering_cost + stockout_cost

        daily_records.append(
            DailySimulationRecord(
                sim_date=sim_date,
                day_index=day_idx,
                sku_id=sku_id,
                policy_name=policy_name,
                opening_inventory=round(opening_inventory, 4),
                arriving_units=round(arriving_units, 4),
                available_inventory=round(available_inventory, 4),
                daily_demand=round(d_t, 4),
                demand_fulfilled=round(fulfilled, 4),
                demand_unfulfilled=round(unfulfilled, 4),
                closing_inventory=round(closing_inventory, 4),
                pipeline_inventory=round(pipeline_inventory, 4),
                inventory_position=round(closing_inventory + pipeline_inventory, 4),
                reorder_point=round(rec.reorder_point, 4),
                safety_stock=round(rec.safety_stock, 4),
                eoq=round(rec.eoq, 4),
                order_placed=order_placed,
                order_quantity=order_qty,
                order_placement_date=order_date_val,
                expected_delivery_date=expected_deliv_val,
                actual_delivery_date=actual_deliv_val,
                supplier_risk_status=visible_signal.status.value if visible_signal else "NORMAL_STATUS",
                reported_delay_days=visible_signal.reported_delay_days if visible_signal else 0,
                realized_delay_days=realized_delay,
                effective_lead_time_days=int(rec.effective_lead_time_days),
                holding_cost=round(holding_cost, 4),
                ordering_cost=round(ordering_cost, 4),
                stockout_cost=round(stockout_cost, 4),
                total_daily_cost=round(total_daily_cost, 4),
            )
        )

        # Carry ending stock into next day's opening inventory
        opening_inventory = closing_inventory

    metrics = compute_sku_metrics(
        sku_id=sku_id,
        policy_name=policy_name,
        daily_records=daily_records,
        purchase_orders=all_orders,
    )

    return SKUSimulationResult(
        sku_id=sku_id,
        policy_name=policy_name,
        initial_inventory=float(initial_inventory),
        unit_cost=float(unit_cost),
        daily_records=daily_records,
        purchase_orders=all_orders,
        metrics=metrics,
    )
