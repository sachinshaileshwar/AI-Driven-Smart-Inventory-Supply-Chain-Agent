"""Research evaluation framework and comparative performance analysis package.

Adheres strictly to Prompt 7:
- metrics: Classification metrics, confusion matrix, and runtime statistical summaries.
- eval_forecasting: Chronological demand forecasting evaluation across models and horizons.
- eval_supplier_risk: Evaluates rule-based NLP extraction, delay extraction accuracy, and risk detection.
- eval_procurement: Comparative evaluation across Policies A, B, and C.
- eval_performance: Subsystem runtime benchmarking and repeated execution timing.
- runner: Unified evaluation orchestrator and artifact export.
"""

from experiments.evaluation.metrics import (
    calculate_runtime_stats,
    compute_classification_metrics,
    compute_confusion_matrix,
)
from experiments.evaluation.eval_forecasting import run_forecasting_evaluation
from experiments.evaluation.eval_supplier_risk import evaluate_supplier_risk_extraction
from experiments.evaluation.eval_procurement import run_procurement_evaluation
from experiments.evaluation.eval_performance import run_performance_benchmarking
from experiments.evaluation.runner import run_full_evaluation_suite

__all__ = [
    "calculate_runtime_stats",
    "compute_classification_metrics",
    "compute_confusion_matrix",
    "run_forecasting_evaluation",
    "evaluate_supplier_risk_extraction",
    "run_procurement_evaluation",
    "run_performance_benchmarking",
    "run_full_evaluation_suite",
]

