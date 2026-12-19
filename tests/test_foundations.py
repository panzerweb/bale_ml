"""Installation and configuration guards needed before chronological modeling."""

from datetime import datetime
import json

import pytest

from bale_ml.cli import main
from bale_ml.contracts import ExperimentConfig, TaskScope


def test_installed_cli_reports_truthful_capabilities(capsys):
    assert main(["info"]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["training_available"] is True
    assert info["implementation_phase"] == 5
    assert info["result_exports_available"] is True
    assert info["input_schema_version"] == "bale-ml-input-v2"
    assert info["data_kind"] == "synthetic"
    assert info["dependencies"]["numpy"] is not None


def test_config_preserves_explicit_cutoff_and_all_scopes():
    cutoff = datetime.fromisoformat("2026-11-30T23:59:59+08:00")
    config = ExperimentConfig(issue_time=cutoff)
    assert config.issue_time == cutoff
    assert config.scopes == tuple(TaskScope)
    assert config.horizon_days == 7


@pytest.mark.parametrize("overrides", [
    {"issue_time": datetime(2026, 11, 30)},
    {"horizon_days": 14}, {"horizon_days": True}, {"seed": -1}, {"seed": True},
    {"timezone": "UTC"}, {"scopes": ()},
    {"scopes": (TaskScope.AREA_CATEGORY, TaskScope.AREA_CATEGORY)},
    {"scopes": ("unknown",)},
])
def test_config_refuses_ambiguous_or_unsupported_settings(overrides):
    settings = {"issue_time": datetime.fromisoformat("2026-11-30T23:59:59+08:00")}
    settings.update(overrides)
    with pytest.raises(ValueError):
        ExperimentConfig(**settings)
