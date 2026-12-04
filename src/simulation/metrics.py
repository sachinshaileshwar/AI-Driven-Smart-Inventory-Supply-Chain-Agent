"""Performance metric calculations for inventory simulation (ARCHITECTURE.md §16.2)."""

from __future__ import annotations

from datetime import date
from typing import List

from src.simulation.models import (
    DailySimulationRecord,
    PolicySimulationResult,
    PurchaseOrder,
    SKUSimulationMetrics,
    SKUSimulationResult,
)


def compute_sku_metrics(
    sku_id: str,
    policy_name: str,
    daily_records: List[DailySimulationRecord],
    purchase_orders: List[PurchaseOrder],
) -> SKUSimulationMetrics:
    """Compute all 12 simulation performance metrics for a single SKU."""
    n_days = len(daily_records)
    if n_days == 0:
        raise ValueError(f"Cannot compute metrics for empty simulation trace (SKU '{sku_id}').")

    total_demand = sum(r.daily_demand for r in daily_records)
    units_fulfilled = sum(r.demand_fulfilled for r in daily_records)
    units_unfulfilled = sum(r.demand_unfulfilled for r in daily_records)
    stockout_days = sum(1 for r in daily_records if r.demand_unfulfilled > 0.0)
    stockout_frequency = stockout_days / n_days
    fill_rate = 1.0 if total_demand <= 0.0 else max(0.0, 1.0 - (units_unfulfilled / total_demand))

    average_inventory = sum(r.closing_inventory for r in daily_records) / n_days
    total_holding_cost = sum(r.holding_cost for r in daily_records)
    average_daily_holding_cost = total_holding_cost / n_days
    ordering_cost = sum(r.ordering_cost for r in daily_records)
    stockout_cost = sum(r.stockout_cost for r in daily_records)
    total_inventory_cost = total_holding_cost + ordering_cost + stockout_cost

    num_pos = len(purchase_orders)
    avg_lead_time = (
        sum(po.actual_lead_time_days for po in purchase_orders) / num_pos
        if num_pos > 0
        else 0.0
    )

    return SKUSimulationMetrics(
        sku_id=sku_id,
        policy_name=policy_name,
        simulation_days=n_days,
        total_demand=round(total_demand, 4),
        units_fulfilled=round(units_fulfilled, 4),
        units_unfulfilled=round(units_unfulfilled, 4),
        stockout_days=stockout_days,
        stockout_frequency=round(stockout_frequency, 6),
        stockout_units=round(units_unfulfilled, 4),
        fill_rate=round(fill_rate, 6),
        average_inventory=round(average_inventory, 4),
        total_holding_cost=round(total_holding_cost, 4),
        average_daily_holding_cost=round(average_daily_holding_cost, 4),
        ordering_cost=round(ordering_cost, 4),
        stockout_cost=round(stockout_cost, 4),
        total_inventory_cost=round(total_inventory_cost, 4),
        number_of_purchase_orders=num_pos,
        average_replenishment_lead_time=round(avg_lead_time, 4),
    )


def compute_policy_metrics(
    policy_name: str,
    sku_results: List[SKUSimulationResult],
    start_date: date,
    end_date: date,
) -> PolicySimulationResult:
    """Aggregate SKU-level simulation metrics into a policy-level summary."""
    if not sku_results:
        raise ValueError(f"Cannot aggregate empty sku_results for policy '{policy_name}'.")

    sku_count = len(sku_results)
    sim_days = sku_results[0].metrics.simulation_days
    total_sku_days = sum(sr.metrics.simulation_days for sr in sku_results)

    total_demand = sum(sr.metrics.total_demand for sr in sku_results)
    units_fulfilled = sum(sr.metrics.units_fulfilled for sr in sku_results)
    units_unfulfilled = sum(sr.metrics.units_unfulfilled for sr in sku_results)
    stockout_days = sum(sr.metrics.stockout_days for sr in sku_results)
    stockout_frequency = stockout_days / total_sku_days if total_sku_days > 0 else 0.0
    fill_rate = 1.0 if total_demand <= 0.0 else max(0.0, 1.0 - (units_unfulfilled / total_demand))

    average_inventory = sum(sr.metrics.average_inventory for sr in sku_results)
    total_holding_cost = sum(sr.metrics.total_holding_cost for sr in sku_results)
    average_daily_holding_cost = total_holding_cost / sim_days if sim_days > 0 else 0.0
    ordering_cost = sum(sr.metrics.ordering_cost for sr in sku_results)
    stockout_cost = sum(sr.metrics.stockout_cost for sr in sku_results)
    total_inventory_cost = total_holding_cost + ordering_cost + stockout_cost

    all_pos = [po for sr in sku_results for po in sr.purchase_orders]
    num_pos = len(all_pos)
    avg_lead_time = (
        sum(po.actual_lead_time_days for po in all_pos) / num_pos
        if num_pos > 0
        else 0.0
    )

    return PolicySimulationResult(
        policy_name=policy_name,
        start_date=start_date,
        end_date=end_date,
        simulation_days=sim_days,
        sku_count=sku_count,
        total_demand=round(total_demand, 4),
        units_fulfilled=round(units_fulfilled, 4),
        units_unfulfilled=round(units_unfulfilled, 4),
        stockout_days=stockout_days,
        stockout_frequency=round(stockout_frequency, 6),
        stockout_units=round(units_unfulfilled, 4),
        fill_rate=round(fill_rate, 6),
        average_inventory=round(average_inventory, 4),
        total_holding_cost=round(total_holding_cost, 4),
        average_daily_holding_cost=round(average_daily_holding_cost, 4),
        ordering_cost=round(ordering_cost, 4),
        stockout_cost=round(stockout_cost, 4),
        total_inventory_cost=round(total_inventory_cost, 4),
        number_of_purchase_orders=num_pos,
        average_replenishment_lead_time=round(avg_lead_time, 4),
        sku_results=sku_results,
    )

