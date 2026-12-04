"""SQLite persistence layer and schema initialization.

Implements the relational database schema defined in ARCHITECTURE.md §9
for storing normalized daily sales and catalogue metadata.
Maintains a clean boundary between CSV data ingestion and downstream analytics.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
import sqlite3
from typing import Any, Optional

import pandas as pd

from src.config import DEFAULT_ANNUAL_HOLDING_RATE, DEFAULT_DB_PATH

# SQL Schema Definitions according to ARCHITECTURE.md §9
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    contact_email TEXT,
    historical_on_time_rate REAL DEFAULT 1.0,
    reliability_tier TEXT DEFAULT 'MODERATE'
);

CREATE TABLE IF NOT EXISTS products (
    sku_id TEXT PRIMARY KEY,
    name TEXT,
    category TEXT,
    unit_cost REAL NOT NULL,
    holding_cost_daily REAL NOT NULL,
    stockout_cost_unit REAL NOT NULL,
    supplier_id TEXT,
    nominal_lead_time_days INTEGER DEFAULT 7,
    FOREIGN KEY (supplier_id) REFERENCES suppliers (supplier_id)
);

CREATE TABLE IF NOT EXISTS sales_daily (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku_id TEXT NOT NULL,
    sale_date TEXT NOT NULL,
    units_sold REAL NOT NULL,
    unit_price REAL NOT NULL,
    is_imputed_zero INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (sku_id) REFERENCES products (sku_id),
    UNIQUE(sku_id, sale_date)
);

CREATE TABLE IF NOT EXISTS inventory_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku_id TEXT NOT NULL,
    snapshot_date TEXT NOT NULL,
    on_hand_stock INTEGER NOT NULL,
    pipeline_stock INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (sku_id) REFERENCES products (sku_id),
    UNIQUE(sku_id, snapshot_date)
);

CREATE TABLE IF NOT EXISTS supplier_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_id TEXT NOT NULL,
    sku_id TEXT,
    sent_date TEXT NOT NULL,
    message_text TEXT NOT NULL,
    risk_status TEXT NOT NULL,
    extracted_delay_days INTEGER,
    evidence_snippet TEXT,
    is_synthetic INTEGER NOT NULL DEFAULT 0,
    ground_truth_delay_days INTEGER,
    confidence_score REAL DEFAULT 1.0,
    lead_time_variance REAL DEFAULT 0.0,
    variance_source TEXT DEFAULT 'NONE',
    FOREIGN KEY (supplier_id) REFERENCES suppliers (supplier_id),
    FOREIGN KEY (sku_id) REFERENCES products (sku_id)
);

CREATE TABLE IF NOT EXISTS recommendation_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku_id TEXT NOT NULL,
    log_date TEXT NOT NULL,
    policy_name TEXT NOT NULL,
    on_hand_stock INTEGER NOT NULL,
    pipeline_stock INTEGER NOT NULL,
    reorder_point REAL NOT NULL,
    recommended_quantity INTEGER NOT NULL,
    reorder_triggered INTEGER NOT NULL,
    rationale_text TEXT NOT NULL,
    FOREIGN KEY (sku_id) REFERENCES products (sku_id)
);
"""


def get_db_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Create or return a SQLite connection with foreign keys and WAL concurrency."""
    db_path = Path(db_path).resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=30.0)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 30000;")
    try:
        conn.execute("PRAGMA journal_mode = WAL;")
    except sqlite3.OperationalError:
        pass
    return conn


def init_database(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Initialize SQLite database tables from the defined schema."""
    with get_db_connection(db_path) as conn:
        conn.executescript(SCHEMA_SQL)


def sync_products_from_sales(
    sales_df: pd.DataFrame,
    db_path: Path | str = DEFAULT_DB_PATH,
    default_lead_time_days: int = 7,
) -> int:
    """Ensure all unique SKUs in the sales DataFrame exist in the products table.

    Computes representative unit costs from observed sales unit_price,
    deriving daily holding costs transparently: h = (0.20 * c) / 365.
    Does not invent fake suppliers or arbitrary inventory levels.
    """
    if sales_df.empty:
        return 0

    init_database(db_path)

    # Compute median unit price as proxy unit cost
    sku_summary = (
        sales_df.groupby("sku_id")
        .agg(
            unit_cost=("unit_price", lambda s: float(s.loc[s > 0].median()) if (s > 0).any() else 1.0)
        )
        .reset_index()
    )

    sku_summary["unit_cost"] = sku_summary["unit_cost"].round(4)
    # Holding cost daily h = (holding_rate * c) / 365
    sku_summary["holding_cost_daily"] = (
        (DEFAULT_ANNUAL_HOLDING_RATE * sku_summary["unit_cost"]) / 365.0
    ).round(6)
    # Stockout penalty cost p = 2.0 * unit_cost
    sku_summary["stockout_cost_unit"] = (2.0 * sku_summary["unit_cost"]).round(4)
    sku_summary["nominal_lead_time_days"] = default_lead_time_days

    records_inserted = 0
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        for row in sku_summary.itertuples(index=False):
            cursor.execute(
                """
                INSERT INTO products (
                    sku_id, name, category, unit_cost, holding_cost_daily,
                    stockout_cost_unit, supplier_id, nominal_lead_time_days
                )
                VALUES (?, ?, ?, ?, ?, ?, NULL, ?)
                ON CONFLICT(sku_id) DO UPDATE SET
                    unit_cost = excluded.unit_cost,
                    holding_cost_daily = excluded.holding_cost_daily,
                    stockout_cost_unit = excluded.stockout_cost_unit;
                """,
                (
                    str(row.sku_id),
                    f"Product {row.sku_id}",
                    "General Merchandise",
                    float(row.unit_cost),
                    float(row.holding_cost_daily),
                    float(row.stockout_cost_unit),
                    int(row.nominal_lead_time_days),
                ),
            )
            records_inserted += 1

    return records_inserted


def insert_daily_sales(
    sales_df: pd.DataFrame,
    db_path: Path | str = DEFAULT_DB_PATH,
    chunk_size: int = 5000,
) -> int:
    """Insert daily sales records into the SQLite sales_daily table.

    Synchronizes the products table first to satisfy foreign key constraints.
    """
    if sales_df.empty:
        return 0

    init_database(db_path)
    sync_products_from_sales(sales_df, db_path)

    # Prepare DataFrame for insertion
    records = []
    for row in sales_df.itertuples():
        records.append(
            (
                str(row.sku_id),
                str(row.sale_date),
                float(row.units_sold),
                float(row.unit_price),
                int(bool(row.is_imputed_zero)),
            )
        )

    inserted_count = 0
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        for i in range(0, len(records), chunk_size):
            chunk = records[i : i + chunk_size]
            cursor.executemany(
                """
                INSERT INTO sales_daily (
                    sku_id, sale_date, units_sold, unit_price, is_imputed_zero
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(sku_id, sale_date) DO UPDATE SET
                    units_sold = excluded.units_sold,
                    unit_price = excluded.unit_price,
                    is_imputed_zero = excluded.is_imputed_zero;
                """,
                chunk,
            )
            inserted_count += len(chunk)

    return inserted_count


def ensure_supplier_exists(
    supplier_id: str,
    name: Optional[str] = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> None:
    """Ensure a supplier record exists in SQLite to satisfy foreign key constraints."""
    init_database(db_path)
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO suppliers (supplier_id, name, historical_on_time_rate, reliability_tier)
            VALUES (?, ?, 1.0, 'MODERATE')
            ON CONFLICT(supplier_id) DO NOTHING;
            """,
            (str(supplier_id), name or f"Supplier {supplier_id}"),
        )


def insert_supplier_message(
    supplier_id: str,
    sent_date: str | date,
    message_text: str,
    risk_status: str,
    extracted_delay_days: Optional[int] = None,
    evidence_snippet: Optional[str] = None,
    is_synthetic: bool = False,
    ground_truth_delay_days: Optional[int] = None,
    confidence_score: float = 1.0,
    lead_time_variance: float = 0.0,
    variance_source: str = "NONE",
    sku_id: Optional[str] = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    """Persist a supplier message, parsed risk status, and synthetic provenance.

    Parameters
    ----------
    supplier_id : str
        Supplier identifier.
    sent_date : str | date
        Date message was sent or received.
    message_text : str
        Original raw text of the message.
    risk_status : str
        Parsed classification ("CONFIRMED_DELAY", "POTENTIAL_DISRUPTION", or "NORMAL_STATUS").
    extracted_delay_days : Optional[int]
        Extracted confirmed delay in days, or None/0.
    evidence_snippet : Optional[str]
        Exact sentence supporting classification.
    is_synthetic : bool
        Flag indicating if record was generated for controlled simulation.
    ground_truth_delay_days : Optional[int]
        Latent true delay duration (for synthetic simulation evaluation only).
    confidence_score : float
        Rule match confidence score in [0.0, 1.0].
    lead_time_variance : float
        Lead-time variance in days^2.
    variance_source : str
        Source tag ("EMPIRICAL_HISTORICAL", "CONFIGURED_EXPERIMENTAL_TIER", or "NONE").
    sku_id : Optional[str]
        Associated product SKU, if available.
    db_path : Path | str
        Path to SQLite database file.

    Returns
    -------
    int
        The inserted row primary key ID.
    """
    init_database(db_path)
    ensure_supplier_exists(supplier_id, db_path=db_path)

    sent_date_str = sent_date.isoformat() if isinstance(sent_date, date) else str(sent_date)

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        existing = cursor.execute(
            """
            SELECT id FROM supplier_messages
            WHERE supplier_id = ?
              AND COALESCE(sku_id, '') = COALESCE(?, '')
              AND sent_date = ?
              AND message_text = ?
              AND risk_status = ?
            LIMIT 1
            """,
            (supplier_id, sku_id, sent_date_str, message_text, risk_status),
        ).fetchone()
        if existing is not None:
            return int(existing[0])

        cursor.execute(
            """
            INSERT INTO supplier_messages (
                supplier_id, sku_id, sent_date, message_text, risk_status,
                extracted_delay_days, evidence_snippet, is_synthetic,
                ground_truth_delay_days, confidence_score, lead_time_variance, variance_source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                str(supplier_id),
                str(sku_id) if sku_id else None,
                sent_date_str,
                str(message_text),
                str(risk_status),
                extracted_delay_days,
                evidence_snippet,
                int(bool(is_synthetic)),
                ground_truth_delay_days,
                float(confidence_score),
                float(lead_time_variance),
                str(variance_source),
            ),
        )
        return int(cursor.lastrowid)


def get_supplier_messages(
    supplier_id: Optional[str] = None,
    sent_date: Optional[str | date] = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """Retrieve persisted supplier messages filtered by supplier and/or date."""
    init_database(db_path)
    query = """
        SELECT id, supplier_id, sku_id, sent_date, message_text, risk_status,
               extracted_delay_days, evidence_snippet, is_synthetic,
               ground_truth_delay_days, confidence_score, lead_time_variance, variance_source
        FROM supplier_messages
        WHERE 1=1
    """
    params: list[Any] = []
    if supplier_id is not None:
        query += " AND supplier_id = ?"
        params.append(str(supplier_id))
    if sent_date is not None:
        date_str = sent_date.isoformat() if isinstance(sent_date, date) else str(sent_date)
        query += " AND sent_date = ?"
        params.append(date_str)

    query += " ORDER BY sent_date ASC, id ASC;"

    with get_db_connection(db_path) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]

