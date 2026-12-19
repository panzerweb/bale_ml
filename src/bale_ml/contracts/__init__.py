"""Version identifiers and validated experiment settings."""

from .config import ExperimentConfig, TaskScope

INPUT_SCHEMA_VERSION = "bale-ml-input-v2"
WEBSITE_SCHEMA_VERSION = "1.0.0"
FORECAST_TARGET = "completed_sale_units_v2"
SYNTHETIC_NOTICE = "Synthetic / Simulated Data — Not Actual Store Sales"

__all__ = [
    "ExperimentConfig", "TaskScope", "INPUT_SCHEMA_VERSION",
    "WEBSITE_SCHEMA_VERSION", "FORECAST_TARGET", "SYNTHETIC_NOTICE",
]
