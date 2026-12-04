"""Project skeleton and configuration integrity test suite.

Verifies that project directories, configuration constants, and path helpers
resolve properly without external dependencies, internet access, or machine learning models.
"""

from pathlib import Path
import src.config as config


def test_configuration_constants() -> None:
    """Verify core deterministic seed and default forecast horizon."""
    assert config.RANDOM_SEED == 42, "Reproducibility seed must be exactly 42"
    assert config.DEFAULT_FORECAST_HORIZON_DAYS == 7, "Default forecast horizon must be 7 days"
    assert config.DEFAULT_SERVICE_LEVEL_Z > 0.0, "Service level Z must be positive"
    assert config.DEFAULT_ANNUAL_HOLDING_RATE > 0.0, "Annual holding rate must be positive"


def test_disruption_variance_tiers() -> None:
    """Verify lead-time variance risk tiers are positive and strictly ascending."""
    assert config.DISRUPTION_TIER_LOW_VARIANCE == 1.0, "Low disruption tier must be 1.0 days^2"
    assert config.DISRUPTION_TIER_MODERATE_VARIANCE == 4.0, "Moderate tier must be 4.0 days^2"
    assert config.DISRUPTION_TIER_SEVERE_VARIANCE == 9.0, "Severe tier must be 9.0 days^2"
    assert (
        config.DISRUPTION_TIER_LOW_VARIANCE
        < config.DISRUPTION_TIER_MODERATE_VARIANCE
        < config.DISRUPTION_TIER_SEVERE_VARIANCE
    ), "Risk tiers must monotonically increase in variance"


def test_project_root_resolution() -> None:
    """Verify that PROJECT_ROOT accurately points to the project directory containing pyproject.toml."""
    assert isinstance(config.PROJECT_ROOT, Path), "PROJECT_ROOT must be a pathlib.Path"
    assert config.PROJECT_ROOT.exists(), "PROJECT_ROOT directory must exist on filesystem"
    
    # Assert signature setup files exist in PROJECT_ROOT
    pyproject_file = config.PROJECT_ROOT / "pyproject.toml"
    readme_file = config.PROJECT_ROOT / "README.md"
    assert pyproject_file.is_file(), f"Expected pyproject.toml at {pyproject_file}"
    assert readme_file.is_file(), f"Expected README.md at {readme_file}"


def test_directory_structure_exists() -> None:
    """Verify all planned data, experiment, and documentation directories exist."""
    required_directories = [
        config.DATA_RAW_DIR,
        config.DATA_PROCESSED_DIR,
        config.DATA_SYNTHETIC_DIR,
        config.DATA_DATABASE_DIR,
        config.EXPERIMENTS_CONFIGS_DIR,
        config.EXPERIMENTS_RESULTS_DIR,
        config.DOCS_DIR,
    ]
    for directory in required_directories:
        assert directory.exists(), f"Required directory {directory} does not exist"
        assert directory.is_dir(), f"Path {directory} must be a directory"


def test_path_helpers_anchored_to_root() -> None:
    """Verify path helpers are children of PROJECT_ROOT and do not rely on CWD."""
    assert config.DATA_DIR.parent == config.PROJECT_ROOT
    assert config.DATA_RAW_DIR.parent == config.DATA_DIR
    assert config.DATA_DATABASE_DIR.parent == config.DATA_DIR
    assert config.EXPERIMENTS_RESULTS_DIR.parent == config.EXPERIMENTS_DIR
    assert config.DEFAULT_DB_PATH.parent == config.DATA_DATABASE_DIR
