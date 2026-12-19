"""Reusable input preparation; model fitting/evaluation is a separate Phase 4 step."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import pandas as pd

from bale_ml.cleaning.snapshot import CleanSnapshot, clean_snapshot
from bale_ml.contracts import ExperimentConfig, SYNTHETIC_NOTICE
from bale_ml.features.engineering import FEATURE_VERSION, build_issue_features, feature_dictionary
from bale_ml.ingestion.input_bundle import InputBundle, validate_input_bundle
from bale_ml.panels.daily import build_daily_panels


def run_experiment(config, input_bundle, *, settings=None, progress=None):
    """Training entry point; import lazily so basic preparation does not load estimators."""
    from bale_ml.forecasting.engine import run_experiment as execute
    return execute(config, input_bundle, settings=settings, progress=progress)


@dataclass(slots=True)
class PreparationResult:
    snapshot: CleanSnapshot
    panels: dict[str, pd.DataFrame]
    features: dict[str, pd.DataFrame]

    def summary(self) -> dict:
        snapshot = self.snapshot
        return dict(dataset_id=snapshot.manifest["dataset_id"], data_kind=snapshot.manifest["data_kind"],
            notice=SYNTHETIC_NOTICE if snapshot.manifest["data_kind"] == "synthetic" else "Private research source — not approved for website export",
            issue_time=snapshot.issue_time.isoformat(), feature_version=FEATURE_VERSION,
            geography_basis="store_origin", unit_policy="sellable_packages_items_not_mass",
            training_performed=False, cleaning_audit=snapshot.audit,
            panels={scope: dict(rows=len(panel), observations=int(panel.units.notna().sum()),
                states={key: int(value) for key, value in panel.observation_status.value_counts().items()}) for scope, panel in self.panels.items()},
            feature_rows={scope: len(rows) for scope, rows in self.features.items()},
            privacy="private_preparation_only_not_a_website_result_bundle")


def prepare_data(config: ExperimentConfig, input_bundle: InputBundle | Path | str, *, source_timezone: str | None = None,
                 barangay_aliases: dict[tuple[str, str], str] | None = None) -> PreparationResult:
    """Reconstruct a fresh issue snapshot. Never reuse final-cutoff features for earlier folds."""
    bundle = input_bundle if isinstance(input_bundle, InputBundle) else validate_input_bundle(input_bundle)
    snapshot = clean_snapshot(bundle, config.issue_time, source_timezone=source_timezone, barangay_aliases=barangay_aliases)
    panels = build_daily_panels(snapshot)
    features = build_issue_features(snapshot, panels, horizon_days=config.horizon_days)
    return PreparationResult(snapshot, panels, {scope.value: features[scope.value] for scope in config.scopes})


def write_preparation(result: PreparationResult, output_dir: Path | str, *, overwrite: bool = False) -> Path:
    """Write private audit/panel/feature CSVs and JSON, without creating trained bundles."""
    output = Path(output_dir)
    payloads = {}
    def encode(value):
        return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)+"\n").encode("utf-8")
    payloads["preparation_summary.json"] = encode(result.summary())
    payloads["feature_dictionary.json"] = encode(feature_dictionary())
    frames = {"accepted_transactions": result.snapshot.transactions, "quarantine_private": result.snapshot.quarantine,
        "duplicates_private": result.snapshot.duplicates, "excluded_status_private": result.snapshot.excluded,
        **{f"panel_{scope}": table for scope, table in result.panels.items()},
        **{f"features_{scope}": table for scope, table in result.features.items()}}
    for name, table in frames.items():
        payloads[f"{name}.csv"] = table.to_csv(index=False, lineterminator="\n").encode("utf-8")
    payloads["preparation_manifest.json"] = encode(dict(bundle_type="bale_ml_private_preparation", schema_version="1.0.0",
        notice=result.summary()["notice"], export_visibility="private_research_only",
        data_kind=result.snapshot.manifest["data_kind"], issue_time=result.snapshot.issue_time.isoformat(),
        feature_version=FEATURE_VERSION, files={name: hashlib.sha256(content).hexdigest() for name, content in payloads.items()}))
    # Preflight differing files before touching an existing preparation directory.
    for name, content in payloads.items():
        path = output/name
        if path.exists() and path.read_bytes() != content and not overwrite:
            raise FileExistsError(f"Refusing to replace different preparation: {path}; use --overwrite")
    output.mkdir(parents=True, exist_ok=True)
    for name, content in payloads.items():
        (output/name).write_bytes(content)
    return output
