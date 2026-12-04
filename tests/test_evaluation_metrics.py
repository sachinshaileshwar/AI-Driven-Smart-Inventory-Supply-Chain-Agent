"""Unit tests for evaluation metrics and runtime benchmarking statistics.

Adheres strictly to Prompt 7 Phase 8:
- Validates confusion matrix generation against hand-calculated matrices.
- Validates classification metrics (precision, recall, f1, accuracy) against hand-verified formulas.
- Validates zero-division handling for edge cases.
- Validates runtime statistical aggregation (mean, median, Bessel-corrected sample std).
"""

from __future__ import annotations

import math
import pytest

from experiments.evaluation.metrics import (
    calculate_runtime_stats,
    compute_classification_metrics,
    compute_confusion_matrix,
)


# ---------------------------------------------------------------------------
# Confusion Matrix Tests
# ---------------------------------------------------------------------------

class TestConfusionMatrix:
    def test_confusion_matrix_known_vector(self):
        # 3 classes: A, B, C
        y_true = ["A", "A", "B", "B", "C", "C"]
        y_pred = ["A", "B", "B", "C", "C", "A"]
        labels = ["A", "B", "C"]
        # Expected:
        # True A: 1 as A, 1 as B, 0 as C -> [1, 1, 0]
        # True B: 0 as A, 1 as B, 1 as C -> [0, 1, 1]
        # True C: 1 as A, 0 as B, 1 as C -> [1, 0, 1]
        cm = compute_confusion_matrix(y_true, y_pred, labels)
        assert cm == [
            [1, 1, 0],
            [0, 1, 1],
            [1, 0, 1],
        ]

    def test_confusion_matrix_length_mismatch_raises(self):
        with pytest.raises(ValueError, match="Length mismatch"):
            compute_confusion_matrix(["A", "B"], ["A"], ["A", "B"])

    def test_confusion_matrix_unknown_true_label_raises(self):
        with pytest.raises(ValueError, match="unknown true label"):
            compute_confusion_matrix(["A", "UNKNOWN"], ["A", "B"], ["A", "B"])

    def test_confusion_matrix_unknown_pred_label_raises(self):
        with pytest.raises(ValueError, match="unknown predicted label"):
            compute_confusion_matrix(["A", "B"], ["A", "UNKNOWN"], ["A", "B"])


# ---------------------------------------------------------------------------
# Classification Metrics Tests
# ---------------------------------------------------------------------------

class TestClassificationMetrics:
    def test_perfect_predictions(self):
        y_true = ["A", "B", "C", "A", "B"]
        y_pred = ["A", "B", "C", "A", "B"]
        res = compute_classification_metrics(y_true, y_pred, labels=["A", "B", "C"])

        assert res["accuracy"] == pytest.approx(1.0)
        assert res["macro_precision"] == pytest.approx(1.0)
        assert res["macro_recall"] == pytest.approx(1.0)
        assert res["macro_f1"] == pytest.approx(1.0)
        assert res["weighted_f1"] == pytest.approx(1.0)
        for label in ["A", "B", "C"]:
            assert res["per_class"][label]["precision"] == pytest.approx(1.0)
            assert res["per_class"][label]["recall"] == pytest.approx(1.0)
            assert res["per_class"][label]["f1_score"] == pytest.approx(1.0)

    def test_hand_calculated_metrics(self):
        # Ground truth: 4 items (2 Pos, 2 Neg)
        # Pred:         1 TP, 1 FN, 1 FP, 1 TN
        y_true = ["Pos", "Pos", "Neg", "Neg"]
        y_pred = ["Pos", "Neg", "Pos", "Neg"]
        res = compute_classification_metrics(y_true, y_pred, labels=["Pos", "Neg"])

        # Accuracy = (1 + 1) / 4 = 0.50
        assert res["accuracy"] == pytest.approx(0.50)
        # Pos: TP=1, FP=1, FN=1 -> Prec=1/2=0.5, Rec=1/2=0.5, F1=0.5
        assert res["per_class"]["Pos"]["precision"] == pytest.approx(0.50)
        assert res["per_class"]["Pos"]["recall"] == pytest.approx(0.50)
        assert res["per_class"]["Pos"]["f1_score"] == pytest.approx(0.50)
        # Neg: TP=1, FP=1, FN=1 -> Prec=1/2=0.5, Rec=1/2=0.5, F1=0.5
        assert res["per_class"]["Neg"]["precision"] == pytest.approx(0.50)
        assert res["per_class"]["Neg"]["recall"] == pytest.approx(0.50)
        assert res["per_class"]["Neg"]["f1_score"] == pytest.approx(0.50)

    def test_zero_division_safety(self):
        # A never predicted -> precision for A should be 0.0, not crash
        y_true = ["A", "A", "B", "B"]
        y_pred = ["B", "B", "B", "B"]
        res = compute_classification_metrics(y_true, y_pred, labels=["A", "B"])

        assert res["per_class"]["A"]["precision"] == pytest.approx(0.0)
        assert res["per_class"]["A"]["recall"] == pytest.approx(0.0)
        assert res["per_class"]["A"]["f1_score"] == pytest.approx(0.0)
        # B: TP=2, FP=2, FN=0 -> Prec=2/4=0.5, Rec=2/2=1.0 -> F1 = 2*0.5*1.0 / 1.5 = 2/3 ≈ 0.6667
        assert res["per_class"]["B"]["precision"] == pytest.approx(0.5)
        assert res["per_class"]["B"]["recall"] == pytest.approx(1.0)
        assert res["per_class"]["B"]["f1_score"] == pytest.approx(2.0 / 3.0)

    def test_empty_lists_handled_gracefully(self):
        res = compute_classification_metrics([], [], labels=["A", "B"])
        assert res["accuracy"] == 0.0
        assert res["total_samples"] == 0


# ---------------------------------------------------------------------------
# Runtime Statistics Tests
# ---------------------------------------------------------------------------

class TestRuntimeStats:
    def test_runtime_stats_known_vector(self):
        # Timings: 0.1, 0.2, 0.3
        # Mean = 0.2
        # Median = 0.2
        # Sample variance = ((0.1-0.2)^2 + 0 + (0.3-0.2)^2) / 2 = (0.01 + 0.01)/2 = 0.01 -> std = 0.1
        timings = [0.1, 0.2, 0.3]
        stats = calculate_runtime_stats(timings)
        assert stats["mean"] == pytest.approx(0.2)
        assert stats["median"] == pytest.approx(0.2)
        assert stats["std"] == pytest.approx(0.1)
        assert stats["min"] == pytest.approx(0.1)
        assert stats["max"] == pytest.approx(0.3)
        assert stats["count"] == 3

    def test_runtime_stats_single_value(self):
        stats = calculate_runtime_stats([0.5])
        assert stats["mean"] == pytest.approx(0.5)
        assert stats["median"] == pytest.approx(0.5)
        assert stats["std"] == pytest.approx(0.0)
        assert stats["count"] == 1

    def test_runtime_stats_empty(self):
        stats = calculate_runtime_stats([])
        assert stats["mean"] == 0.0
        assert stats["median"] == 0.0
        assert stats["std"] == 0.0
        assert stats["count"] == 0

