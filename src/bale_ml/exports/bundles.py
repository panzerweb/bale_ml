"""Validated private/public export orchestration."""

from dataclasses import dataclass
from pathlib import Path
import pandas as pd

from .archive import require, write_checked
from .research import make_research_bundle, validate_research_bundle
from .website import make_website_bundle, validate_website_bundle


@dataclass(frozen=True, slots=True)
class BundleExports:
    research: Path
    website: Path | None
    website_omission_reason: str | None


def export_bundles(result, bundle, prepared, output_dir, *, history_days=90, overwrite=False):
    require(result.summary["dataset_id"] == bundle.manifest["dataset_id"] == prepared.snapshot.manifest["dataset_id"], "Mismatched export dataset")
    require(result.summary["input_files"] == bundle.manifest["files"] == prepared.snapshot.manifest["files"], "Mismatched input hashes")
    require(pd.Timestamp(result.summary["forecast_issue_time"]) == prepared.snapshot.issue_time, "Mismatched preparation issue")
    require(result.summary["data_kind"] == bundle.manifest["data_kind"] == prepared.snapshot.manifest["data_kind"], "Mismatched source kind")
    root = Path(output_dir)
    if root.exists() and any(root.iterdir()) and not overwrite:
        raise FileExistsError(f"Export directory is not empty: {root}; choose a new directory")
    research_content = make_research_bundle(result, prepared, output_dir=root, overwrite=overwrite)
    public_content = make_website_bundle(result, bundle, prepared, history_days=history_days) if bundle.manifest["data_kind"] == "synthetic" else None
    research = write_checked(root/"research_bundle.zip", research_content, overwrite=overwrite)
    validate_research_bundle(research)
    website = None
    if public_content is not None:
        website = write_checked(root/"website_demo_bundle.zip", public_content, overwrite=overwrite)
        validate_website_bundle(website)
    return BundleExports(research, website, None if website else "Non-synthetic data remains private; website export refused")
