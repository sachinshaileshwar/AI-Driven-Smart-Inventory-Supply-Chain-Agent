"""Evaluation metrics for research performance analysis.

Includes:
- Multiclass classification metrics (accuracy, precision, recall, F1, confusion matrix)
- Numerical error metrics (MAE, RMSE, exact match rate)
- Runtime performance statistics (mean, median, sample std, min, max)

Designed without external dependencies (pure numpy/Python) for maximum portability,
deterministic behavior, and transparent verification.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple
import numpy as np


def compute_confusion_matrix(
    y_true: Sequence[str],
    y_pred: Sequence[str],
    labels: Sequence[str],
) -> List[List[int]]:
    """Compute confusion matrix for arbitrary string labels.

    Row index represents actual ground truth class.
    Column index represents predicted class.

    Parameters
    ----------
    y_true : Sequence[str]
        Ground truth class labels.
    y_pred : Sequence[str]
        Predicted class labels.
    labels : Sequence[str]
        List of target label names in row/column order.

    Returns
    -------
    List[List[int]]
        Square matrix of counts [len(labels) x len(labels)].
    """
    if len(y_true) != len(y_pred):
        raise ValueError(
            f"Length mismatch: y_true has {len(y_true)} elements, y_pred has {len(y_pred)}."
        )

    label_to_idx = {label: i for i, label in enumerate(labels)}
    num_labels = len(labels)
    matrix = [[0] * num_labels for _ in range(num_labels)]

    for true_val, pred_val in zip(y_true, y_pred):
        if true_val not in label_to_idx:
            raise ValueError(f"Encountered unknown true label: '{true_val}' not in {labels}")
        if pred_val not in label_to_idx:
            raise ValueError(f"Encountered unknown predicted label: '{pred_val}' not in {labels}")

        r = label_to_idx[true_val]
        c = label_to_idx[pred_val]
        matrix[r][c] += 1

    return matrix


def compute_classification_metrics(
    y_true: Sequence[str],
    y_pred: Sequence[str],
    labels: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Compute comprehensive multiclass classification metrics.

    Parameters
    ----------
    y_true : Sequence[str]
        Ground-truth labels.
    y_pred : Sequence[str]
        Predicted labels.
    labels : Optional[Sequence[str]]
        Explicit ordered list of classes. If None, derived from unique sorted union.

    Returns
    -------
    Dict[str, Any]
        Dictionary containing:
        - accuracy: float
        - per_class: Dict[str, Dict[str, float]] with precision, recall, f1, support
        - macro_precision: float
        - macro_recall: float
        - macro_f1: float
        - weighted_f1: float
        - confusion_matrix: List[List[int]]
        - labels: List[str]
        - total_samples: int
    """
    if len(y_true) != len(y_pred):
        raise ValueError(
            f"Length mismatch: y_true ({len(y_true)}) vs y_pred ({len(y_pred)})."
        )

    n_samples = len(y_true)
    if n_samples == 0:
        return {
            "accuracy": 0.0,
            "macro_precision": 0.0,
            "macro_recall": 0.0,
            "macro_f1": 0.0,
            "weighted_f1": 0.0,
            "per_class": {},
            "confusion_matrix": [],
            "labels": list(labels) if labels is not None else [],
            "total_samples": 0,
        }

    if labels is None:
        target_labels = sorted(list(set(y_true).union(set(y_pred))))
    else:
        target_labels = list(labels)

    cm = compute_confusion_matrix(y_true, y_pred, target_labels)
    num_classes = len(target_labels)

    # Per-class metrics
    per_class: Dict[str, Dict[str, float]] = {}
    macro_precisions: List[float] = []
    macro_recalls: List[float] = []
    macro_f1s: List[float] = []
    weighted_f1_sum = 0.0
    correct_total = 0

    for i, label in enumerate(target_labels):
        tp = cm[i][i]
        fn = sum(cm[i][j] for j in range(num_classes) if j != i)
        fp = sum(cm[j][i] for j in range(num_classes) if j != i)
        tn = sum(
            cm[r][c]
            for r in range(num_classes)
            for c in range(num_classes)
            if r != i and c != i
        )
        support = tp + fn
        correct_total += tp

        prec = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        rec = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        f1 = float(2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0

        per_class[label] = {
            "precision": prec,
            "recall": rec,
            "f1_score": f1,
            "support": int(support),
            "tp": int(tp),
            "fp": int(fp),
            "fn": int(fn),
            "tn": int(tn),
        }
        macro_precisions.append(prec)
        macro_recalls.append(rec)
        macro_f1s.append(f1)
        weighted_f1_sum += f1 * support

    accuracy = float(correct_total / n_samples)
    macro_prec = float(np.mean(macro_precisions)) if macro_precisions else 0.0
    macro_rec = float(np.mean(macro_recalls)) if macro_recalls else 0.0
    macro_f1 = float(np.mean(macro_f1s)) if macro_f1s else 0.0
    weighted_f1 = float(weighted_f1_sum / n_samples) if n_samples > 0 else 0.0

    return {
        "accuracy": accuracy,
        "macro_precision": macro_prec,
        "macro_recall": macro_rec,
        "macro_f1": macro_f1,
        "weighted_f1": weighted_f1,
        "per_class": per_class,
        "confusion_matrix": cm,
        "labels": target_labels,
        "total_samples": n_samples,
    }


def calculate_runtime_stats(timings: Sequence[float]) -> Dict[str, float]:
    """Calculate mean, median, sample standard deviation, min, and max for latency timings.

    Parameters
    ----------
    timings : Sequence[float]
        Series of measured durations in seconds.

    Returns
    -------
    Dict[str, float]
        Statistics dictionary: mean, median, std, min, max, count.
    """
    if not timings:
        return {
            "mean": 0.0,
            "median": 0.0,
            "std": 0.0,
            "min": 0.0,
            "max": 0.0,
            "count": 0,
        }

    arr = np.asarray(timings, dtype=np.float64)
    n = len(arr)
    mean_val = float(np.mean(arr))
    median_val = float(np.median(arr))
    min_val = float(np.min(arr))
    max_val = float(np.max(arr))
    # Sample standard deviation (N-1 degrees of freedom)
    std_val = float(np.std(arr, ddof=1)) if n > 1 else 0.0

    return {
        "mean": mean_val,
        "median": median_val,
        "std": std_val,
        "min": min_val,
        "max": max_val,
        "count": n,
    }

