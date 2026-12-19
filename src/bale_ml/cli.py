"""Synthetic inputs, issue-time preparation and chronological forecasting experiments."""

import argparse
from importlib.metadata import PackageNotFoundError, version
import json
import platform
import sys
from datetime import date
from datetime import datetime
from pathlib import Path
from collections.abc import Sequence

from bale_ml import __version__
from bale_ml.contracts import (
    FORECAST_TARGET, INPUT_SCHEMA_VERSION, SYNTHETIC_NOTICE, WEBSITE_SCHEMA_VERSION,
)


def environment_info() -> dict[str, object]:
    dependencies: dict[str, str | None] = {}
    for name in ("numpy", "pandas", "scikit-learn", "lightgbm", "xgboost", "matplotlib"):
        try:
            dependencies[name] = version(name)
        except PackageNotFoundError:
            dependencies[name] = None
    return {
        "package_version": __version__, "python_version": platform.python_version(),
        "implementation_phase": 5, "training_available": True, "result_exports_available": True,
        "input_schema_version": INPUT_SCHEMA_VERSION,
        "website_schema_version": WEBSITE_SCHEMA_VERSION,
        "forecast_target": FORECAST_TARGET, "data_kind": "synthetic",
        "notice": SYNTHETIC_NOTICE, "dependencies": dependencies,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("info", help="Print environment and contract information as JSON")
    from bale_ml.contracts.input import GENERATION_PROFILES
    generate = commands.add_parser("generate", help="Generate a deterministic synthetic input ZIP")
    generate.add_argument("--profile", choices=GENERATION_PROFILES, default="ordinary_commerce")
    generate.add_argument("--seed", type=int, default=42)
    generate.add_argument("--size", choices=("tiny", "standard", "extended"), default="tiny")
    generate.add_argument("--start-date", type=date.fromisoformat)
    generate.add_argument("--end-date", type=date.fromisoformat, default=date(2026, 11, 30))
    generate.add_argument("--output", type=Path, required=True)
    generate.add_argument("--overwrite", action="store_true", help="Replace differing output content explicitly")
    verify = commands.add_parser("verify-input", help="Check an input ZIP without extraction or training")
    verify.add_argument("input", type=Path)
    verify.add_argument("--generated", action="store_true", help="Also check this generator's semantic integrity and mutation counts")
    prepare = commands.add_parser("prepare", help="Clean, construct daily panels and issue-time features; no training")
    prepare.add_argument("input", type=Path)
    prepare.add_argument("--issue-time", type=datetime.fromisoformat, required=True)
    prepare.add_argument("--source-timezone", choices=("Asia/Manila", "UTC"), help="Only when source documentation explains naive timestamps")
    prepare.add_argument("--output", type=Path, required=True)
    prepare.add_argument("--overwrite", action="store_true")
    train = commands.add_parser("train", help="Evaluate baselines/models chronologically and forecast seven dates")
    train.add_argument("input", type=Path)
    train.add_argument("--issue-time", type=datetime.fromisoformat, required=True)
    train.add_argument("--output", type=Path, required=True)
    train.add_argument("--trees", type=int, default=64)
    train.add_argument("--threads", type=int, default=2)
    train.add_argument("--max-training-origins", type=int, default=12)
    train.add_argument("--validation-folds", type=int, default=2)
    train.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            from dataclasses import asdict
            from bale_ml.synthetic import GenerationConfig, generate_bundle
            config = GenerationConfig(profile=args.profile, seed=args.seed, size=args.size,
                start_date=args.start_date, end_date=args.end_date)
            result = asdict(generate_bundle(config, args.output, overwrite=args.overwrite))
        elif args.command == "train":
            from bale_ml.contracts import ExperimentConfig
            from bale_ml.forecasting.schedule import TrainingSettings
            from bale_ml.pipeline import run_experiment
            from bale_ml.evaluation.reporting import write_experiment
            fitted = run_experiment(ExperimentConfig(issue_time=args.issue_time), args.input,
                settings=TrainingSettings(trees=args.trees, threads=args.threads, max_training_origins=args.max_training_origins, validation_folds=args.validation_folds),
                progress=lambda message: print(message, file=sys.stderr, flush=True))
            write_experiment(fitted, args.output, overwrite=args.overwrite)
            result = fitted.summary
        elif args.command == "prepare":
            from bale_ml.contracts import ExperimentConfig
            from bale_ml.pipeline import prepare_data, write_preparation
            prepared = prepare_data(ExperimentConfig(issue_time=args.issue_time), args.input, source_timezone=args.source_timezone)
            write_preparation(prepared, args.output, overwrite=args.overwrite)
            result = prepared.summary()
        elif args.command == "verify-input":
            from bale_ml.ingestion.input_bundle import validate_input_bundle
            bundle = validate_input_bundle(args.input, check_generated_integrity=args.generated)
            result = dict(valid_envelope=True, generated_integrity_checked=args.generated,
                dataset_id=bundle.manifest["dataset_id"], data_kind=bundle.manifest["data_kind"],
                row_counts={name: len(rows) for name, rows in bundle.tables.items()},
                raw_rows_still_require_cleaning=True, training_performed=False)
        else:
            result = environment_info()
    except (ValueError, OSError) as error:
        parser.error(str(error))
    # ASCII JSON escapes preserve labels/provenance across Windows console encodings.
    print(json.dumps(result, indent=2, ensure_ascii=True, default=str))
    return 0
