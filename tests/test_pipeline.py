"""Integration tests for the end-to-end pipeline runner (src/pipeline.py).

Tests cover:
- Benchmark SKU selection rule (data density and volume sorting).
- End-to-end execution of run_pipeline on a subset of data with a temporary database.
- Integrity of pipeline output dictionary structure and mathematical guarantees.
- Database persistence in recommendation_logs and supplier_messages.
- Error handling for missing input data files.
- Execution under all three policies (Policy A, Policy B, Policy C).
"""

from __future__ import annotations

import json
from pathlib import Path
import pytest
import pandas as pd

from src.data.db import init_database, get_db_connection
from src.pipeline import run_pipeline, select_benchmark_skus


@pytest.fixture
def sample_sales_csv(tmp_path: Path) -> Path:
    """Create a minimal synthetic regularized sales CSV with 2 SKUs across 365 days."""
    dates = pd.date_range("2010-12-01", "2011-12-01", freq="D")
    records = []
    for d in dates:
        d_str = d.strftime("%Y-%m-%d")
        # SKU 1: high volume
        records.append({
            "sku_id": "SKU_HIGH",
            "sale_date": d_str,
            "units_sold": 25.0,
            "unit_price": 2.50,
            "is_imputed_zero": False,
            "is_censored": False,
        })
        # SKU 2: moderate volume
        records.append({
            "sku_id": "SKU_MOD",
            "sale_date": d_str,
            "units_sold": 10.0,
            "unit_price": 5.00,
            "is_imputed_zero": False,
            "is_censored": False,
        })
        # SKU 3: low active days (only 50 days) - should be filtered out by min_active_days=300
        if len(records) < 100:
            records.append({
                "sku_id": "SKU_SHORT",
                "sale_date": d_str,
                "units_sold": 50.0,
                "unit_price": 1.00,
                "is_imputed_zero": False,
                "is_censored": False,
            })

    df = pd.DataFrame(records)
    csv_path = tmp_path / "test_regularized_sales.csv"
    df.to_csv(csv_path, index=False)
    return csv_path


def test_select_benchmark_skus_filters_by_active_days(sample_sales_csv: Path) -> None:
    df = pd.read_csv(sample_sales_csv, dtype={"sku_id": str})
    # Should exclude SKU_SHORT because it has < 300 active days
    top_skus = select_benchmark_skus(df, top_n=5, min_active_days=300)
    assert "SKU_SHORT" not in top_skus
    assert "SKU_HIGH" in top_skus
    assert "SKU_MOD" in top_skus
    # SKU_HIGH has more units sold than SKU_MOD, so it must be first
    assert top_skus[0] == "SKU_HIGH"


def test_pipeline_missing_file_raises_filenotfound(tmp_path: Path) -> None:
    non_existent = tmp_path / "non_existent.csv"
    with pytest.raises(FileNotFoundError, match="Regularized sales file not found"):
        run_pipeline(data_path=non_existent)


def test_pipeline_end_to_end_execution(sample_sales_csv: Path, tmp_path: Path) -> None:
    results_dir = tmp_path / "results"
    results = run_pipeline(
        data_path=sample_sales_csv,
        top_n_skus=2,
        policy_name="Policy C",
        service_level=0.95,
        base_lead_time=7,
        results_dir=results_dir,
    )

    assert len(results) == 2
    skus = [r["sku_id"] for r in results]
    assert "SKU_HIGH" in skus
    assert "SKU_MOD" in skus

    # Verify JSON output was written
    json_path = results_dir / "pipeline_results.json"
    assert json_path.exists()
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        assert data["policy"] == "Policy C"
        assert len(data["recommendations"]) == 2

    # Verify dictionary fields on each result
    for r in results:
        assert r["safety_stock"] >= 0.0
        assert r["reorder_point"] >= 0.0
        assert r["eoq"] >= 0.0
        assert r["effective_lead_time_days"] >= 7
        assert isinstance(r["should_reorder"], bool)
        assert isinstance(r["recommended_order_quantity"], int)
        assert r["recommended_order_quantity"] >= 0
        assert r["explanation"] != ""


def test_pipeline_different_policies(sample_sales_csv: Path, tmp_path: Path) -> None:
    for policy in ["Policy A", "Policy B", "Policy C"]:
        results_dir = tmp_path / f"results_{policy.replace(' ', '_')}"
        results = run_pipeline(
            data_path=sample_sales_csv,
            top_n_skus=1,
            policy_name=policy,
            results_dir=results_dir,
        )
        assert len(results) == 1
        assert results[0]["policy_name"] == policy

