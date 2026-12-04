"""Integration tests for research evaluation suite runners and reproducibility.

Adheres strictly to Prompt 7 Phase 8:
- Verifies synthetic message evaluation and delay extraction accuracy.
- Verifies challenge corpus evaluation and linguistic rule performance.
- Verifies procurement evaluation across Policies A, B, and C.
- Verifies strict separation between latent ground truth and visible parser input.
- Verifies reproducibility across identical random seeds.
"""

from __future__ import annotations

from datetime import date
import pytest

from experiments.evaluation.eval_performance import run_performance_benchmarking
from experiments.evaluation.eval_procurement import run_procurement_evaluation
from experiments.evaluation.eval_supplier_risk import (
    INDEPENDENT_CHALLENGE_CORPUS,
    evaluate_supplier_risk_extraction,
)
from src.supplier_risk.models import SyntheticMessageRecord
from src.supplier_risk.parser import SupplierMessageParser
from src.supplier_risk.synthetic_generator import SyntheticSupplierMessageGenerator


class TestSupplierRiskEvaluation:
    def test_synthetic_evaluation_accuracy_high(self):
        res = evaluate_supplier_risk_extraction(synthetic_sample_size=60, seed=42)
        synth_metrics = res["synthetic_evaluation"]["metrics"]
        # Rule-based parser should have near-perfect accuracy on synthetic templates
        assert synth_metrics["accuracy"] >= 0.95
        assert res["synthetic_evaluation"]["delay_extraction_accuracy"] >= 0.95
        assert res["synthetic_evaluation"]["delay_extraction_mae"] <= 0.1

    def test_challenge_corpus_accuracy(self):
        res = evaluate_supplier_risk_extraction(synthetic_sample_size=30, seed=42)
        chal_metrics = res["challenge_evaluation"]["metrics"]
        # Challenge corpus contains difficult negations and edge cases; should achieve >= 0.85
        assert chal_metrics["accuracy"] >= 0.85
        assert res["challenge_evaluation"]["delay_extraction_accuracy"] >= 0.95

    def test_no_synthetic_ground_truth_passed_to_parser(self):
        """Verify parser strictly processes raw text without accessing latent simulation fields."""
        gen = SyntheticSupplierMessageGenerator(seed=42)
        record = gen.generate_message(
            supplier_id="SUP_01",
            sent_date=date(2021, 6, 1),
        )
        assert hasattr(record, "ground_truth_status")
        assert hasattr(record, "ground_truth_delay_days")

        parser = SupplierMessageParser()
        # Parse only the text string
        parsed = parser.parse(record.message_text)
        assert not hasattr(parsed, "ground_truth_status")
        assert not hasattr(parsed, "ground_truth_delay_days")


class TestProcurementEvaluation:
    def test_procurement_evaluation_runs_and_passes_correctness(self):
        res = run_procurement_evaluation(benchmark_skus_count=2)
        assert res["status"] == "COMPLETED"
        assert res["correctness_validation"]["all_tests_passed"] is True
        assert res["correctness_validation"]["reorder_trigger_correctness_rate"] == 1.0
        assert res["correctness_validation"]["order_quantity_consistency_rate"] == 1.0

    def test_policy_c_expands_safety_stock_under_disruption(self):
        res = run_procurement_evaluation(benchmark_skus_count=2)
        details = res["detailed_evaluations"]

        # For any SKU, Policy C safety stock under POTENTIAL_DISRUPTION should be > Policy B
        pol_b_disrupt = [
            d["safety_stock"]
            for d in details
            if d["policy"] == "Policy B" and d["scenario"] == "POTENTIAL_DISRUPTION"
        ]
        pol_c_disrupt = [
            d["safety_stock"]
            for d in details
            if d["policy"] == "Policy C" and d["scenario"] == "POTENTIAL_DISRUPTION"
        ]
        assert len(pol_b_disrupt) > 0
        assert len(pol_c_disrupt) > 0
        for b_ss, c_ss in zip(pol_b_disrupt, pol_c_disrupt):
            assert c_ss > b_ss


class TestPerformanceBenchmarking:
    def test_performance_benchmarks_positive_and_finite(self):
        res = run_performance_benchmarking(num_runs=2)
        comps = res["components"]
        for name, stats in comps.items():
            assert stats["count"] == 2
            assert stats["mean"] > 0.0
            assert stats["median"] > 0.0
            assert stats["min"] > 0.0
            assert stats["max"] >= stats["min"]


class TestEvaluationReproducibility:
    def test_identical_seeds_produce_identical_results(self):
        res1 = evaluate_supplier_risk_extraction(synthetic_sample_size=30, seed=123)
        res2 = evaluate_supplier_risk_extraction(synthetic_sample_size=30, seed=123)

        assert (
            res1["synthetic_evaluation"]["metrics"]["accuracy"]
            == res2["synthetic_evaluation"]["metrics"]["accuracy"]
        )
        assert (
            res1["synthetic_evaluation"]["metrics"]["macro_f1"]
            == res2["synthetic_evaluation"]["metrics"]["macro_f1"]
        )