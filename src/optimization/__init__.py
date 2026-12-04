"""Inventory optimization and decision support layer.

Public API
----------
- Data Models:
  - ``InventoryOptimizationInput`` (alias: ``OptimizationParameters``)
  - ``SafetyStockResult``
  - ``ReorderPointResult``
  - ``EOQResult``
  - ``InventoryAlert``
  - ``ReplenishmentRecommendation`` (alias: ``InventoryRecommendation``)
  - ``service_level_to_z``

- Calculators & Service:
  - ``calculate``
  - ``compute_effective_lead_time``
  - ``compute_safety_stock``
  - ``compute_reorder_point``
  - ``compute_eoq``
  - ``compute_order_quantity``
  - ``generate_inventory_alerts``
  - ``determine_recommendation_priority``
  - ``build_recommendation``
"""

from src.optimization.models import (
    EOQResult,
    InventoryAlert,
    InventoryOptimizationInput,
    InventoryRecommendation,
    OptimizationParameters,
    ReorderPointResult,
    ReplenishmentRecommendation,
    SafetyStockResult,
    service_level_to_z,
)
from src.optimization.calculator import (
    calculate,
    compute_effective_lead_time,
    compute_eoq,
    compute_order_quantity,
    compute_reorder_point,
    compute_safety_stock,
    determine_recommendation_priority,
    generate_inventory_alerts,
)
from src.optimization.service import build_recommendation

__all__ = [
    "InventoryOptimizationInput",
    "OptimizationParameters",
    "SafetyStockResult",
    "ReorderPointResult",
    "EOQResult",
    "InventoryAlert",
    "ReplenishmentRecommendation",
    "InventoryRecommendation",
    "service_level_to_z",
    "calculate",
    "compute_effective_lead_time",
    "compute_safety_stock",
    "compute_reorder_point",
    "compute_eoq",
    "compute_order_quantity",
    "generate_inventory_alerts",
    "determine_recommendation_priority",
    "build_recommendation",
]
