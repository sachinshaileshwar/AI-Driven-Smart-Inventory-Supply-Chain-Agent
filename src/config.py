"""Shared configuration, path resolution, and default operational parameters.

All paths are resolved relative to this file's location so that path resolution
is independent of the shell's current working directory.
No data is downloaded or created upon importing this module.
"""

from pathlib import Path
from typing import Final

# -----------------------------------------------------------------------------
# Reproducibility & Forecast Horizon Defaults
# -----------------------------------------------------------------------------
RANDOM_SEED: Final[int] = 42
DEFAULT_FORECAST_HORIZON_DAYS: Final[int] = 7

# -----------------------------------------------------------------------------
# Filesystem Path Resolution
# -----------------------------------------------------------------------------
# Resolve project root as the parent directory of 'src'
PROJECT_ROOT: Final[Path] = Path(__file__).resolve().parent.parent

# Data directories
DATA_DIR: Final[Path] = PROJECT_ROOT / "data"
DATA_RAW_DIR: Final[Path] = DATA_DIR / "raw"
DATA_PROCESSED_DIR: Final[Path] = DATA_DIR / "processed"
DATA_SYNTHETIC_DIR: Final[Path] = DATA_DIR / "synthetic"
DATA_DATABASE_DIR: Final[Path] = DATA_DIR / "database"

# Database file location
DEFAULT_DB_PATH: Final[Path] = DATA_DATABASE_DIR / "inventory.db"

# Canonical processed data paths
DEFAULT_PROCESSED_SALES_PATH: Final[Path] = DATA_PROCESSED_DIR / "daily_sales.csv"
DEFAULT_REGULARIZED_SALES_PATH: Final[Path] = DATA_PROCESSED_DIR / "daily_sales_regularized.csv"
DEFAULT_DATA_QUALITY_REPORT_PATH: Final[Path] = DATA_PROCESSED_DIR / "data_quality_report.json"
DEFAULT_RAW_ONLINE_RETAIL_PATH: Final[Path] = DATA_RAW_DIR / "online_retail.csv"

# Chronological Train / Validation / Test Split Boundaries (see ARCHITECTURE.md §11)
DEFAULT_TRAIN_END_DATE: Final[str] = "2011-09-30"
DEFAULT_VAL_END_DATE: Final[str] = "2011-10-31"
DEFAULT_TEST_END_DATE: Final[str] = "2011-12-09"

# Canonical internal daily sales schema
CANONICAL_SALES_COLUMNS: Final[tuple[str, ...]] = (
    "sku_id",
    "sale_date",
    "units_sold",
    "unit_price",
    "is_imputed_zero",
)

# Experiments and Documentation directories
EXPERIMENTS_DIR: Final[Path] = PROJECT_ROOT / "experiments"
EXPERIMENTS_CONFIGS_DIR: Final[Path] = EXPERIMENTS_DIR / "configs"
EXPERIMENTS_RESULTS_DIR: Final[Path] = EXPERIMENTS_DIR / "results"
DOCS_DIR: Final[Path] = PROJECT_ROOT / "docs"

# -----------------------------------------------------------------------------
# Supply Chain Economic & Safety Stock Defaults (see ARCHITECTURE.md §14.1)
# -----------------------------------------------------------------------------
# Target cycle service level factor (Z = 1.645 corresponds to 95% service level)
DEFAULT_SERVICE_LEVEL_Z: Final[float] = 1.645

# Annual inventory holding cost fraction (e.g., 20% of unit purchase cost per year)
DEFAULT_ANNUAL_HOLDING_RATE: Final[float] = 0.20

# Fixed administrative ordering setup cost per replenishment order ($/order)
DEFAULT_ORDER_FIXED_COST: Final[float] = 50.0

# Multiplier for unit stockout penalty cost relative to unit cost (p = multiplier * unit_cost)
DEFAULT_STOCKOUT_PENALTY_MULTIPLIER: Final[float] = 2.0

# -----------------------------------------------------------------------------
# Lead-Time Variance Risk Tiers (units: days^2) for Potential Disruptions (ARCHITECTURE.md §13.4)
# Used when historical supplier shipment logs are unavailable (N < 5)
# -----------------------------------------------------------------------------
DISRUPTION_TIER_LOW_VARIANCE: Final[float] = 1.0       # σ_L = 1.0 day
DISRUPTION_TIER_MODERATE_VARIANCE: Final[float] = 4.0  # σ_L = 2.0 days (Default experimental baseline)
DISRUPTION_TIER_SEVERE_VARIANCE: Final[float] = 9.0    # σ_L = 3.0 days
