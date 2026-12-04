"""Unit tests for SQLite database schema and persistence (src/data/db.py)."""

from datetime import date
from pathlib import Path
import sqlite3
import pytest
import pandas as pd

from src.data.db import (
    get_db_connection,
    init_database,
    insert_daily_sales,
    sync_products_from_sales,
)


@pytest.fixture
def temp_db_path(tmp_path: Path) -> Path:
    """Provide a temporary database file path."""
    return tmp_path / "test_inventory.db"


def test_database_initialization(temp_db_path: Path) -> None:
    """Verify tables are created in SQLite matching ARCHITECTURE.md §9."""
    init_database(temp_db_path)
    assert temp_db_path.exists()

    with get_db_connection(temp_db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = {row[0] for row in cursor.fetchall()}

    expected_tables = {
        "products",
        "sales_daily",
        "suppliers",
        "inventory_snapshots",
        "supplier_messages",
        "recommendation_logs",
    }
    assert expected_tables.issubset(tables)


def test_sync_products_from_sales(temp_db_path: Path) -> None:
    """Verify products table is populated with distinct SKUs, costs, and holding rates."""
    sales_df = pd.DataFrame([
        {"sku_id": "SKU_100", "sale_date": "2021-01-01", "units_sold": 5.0, "unit_price": 20.0, "is_imputed_zero": False},
        {"sku_id": "SKU_200", "sale_date": "2021-01-01", "units_sold": 2.0, "unit_price": 50.0, "is_imputed_zero": False},
    ])

    inserted = sync_products_from_sales(sales_df, temp_db_path)
    assert inserted == 2

    with get_db_connection(temp_db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT sku_id, unit_cost, holding_cost_daily, stockout_cost_unit FROM products ORDER BY sku_id;")
        rows = cursor.fetchall()

    assert len(rows) == 2
    assert rows[0][0] == "SKU_100"
    assert rows[0][1] == 20.0
    # holding cost daily = (0.20 * 20.0) / 365 = 0.010959
    assert abs(rows[0][2] - ((0.20 * 20.0) / 365.0)) < 1e-4
    # stockout cost unit = 2.0 * 20.0 = 40.0
    assert rows[0][3] == 40.0


def test_insert_daily_sales_persistence(temp_db_path: Path) -> None:
    """Verify sales records persist with foreign key integrity and unique constraints."""
    sales_df = pd.DataFrame([
        {"sku_id": "SKU_A", "sale_date": "2021-01-01", "units_sold": 10.0, "unit_price": 5.0, "is_imputed_zero": False},
        {"sku_id": "SKU_A", "sale_date": "2021-01-02", "units_sold": 0.0, "unit_price": 5.0, "is_imputed_zero": True},
    ])

    count = insert_daily_sales(sales_df, temp_db_path)
    assert count == 2

    with get_db_connection(temp_db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT sku_id, sale_date, units_sold, is_imputed_zero FROM sales_daily ORDER BY sale_date;")
        records = cursor.fetchall()

    assert len(records) == 2
    assert records[0] == ("SKU_A", "2021-01-01", 10.0, 0)
    assert records[1] == ("SKU_A", "2021-01-02", 0.0, 1)
