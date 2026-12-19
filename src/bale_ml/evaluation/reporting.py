"""Private computed experiment tables; trained ZIP exports are Phase 5."""

import hashlib
import json
from pathlib import Path

import pandas as pd

from .metrics import compare_predictions


def ablation_deltas(metrics: pd.DataFrame) -> pd.DataFrame:
    rows = []
    validation = metrics.loc[metrics.stage == "validation"]
    for (scope, method), group in validation.groupby(["task_scope", "method"]):
        base = group.loc[group.ablation == "A0"]
        if base.empty:
            continue
        baseline = float(base.iloc[0].MAE)
        for row in group.itertuples():
            rows.append(dict(task_scope=scope, method=method, ablation=row.ablation, MAE=row.MAE,
                delta_MAE_vs_A0=float(row.MAE-baseline), improvement_pct_vs_A0=100*(baseline-row.MAE)/baseline if baseline else None,
                rows=row.rows, scored_key_sha256=row.scored_key_sha256))
    return pd.DataFrame(rows)


def write_experiment(result, output_dir: Path | str, *, overwrite: bool = False) -> Path:
    output = Path(output_dir)
    predictions = pd.concat([result.validation_predictions, result.test_predictions], ignore_index=True)
    horizon = []
    for day, subset in predictions.groupby("horizon_day"):
        table = compare_predictions(subset)
        table["horizon_day"] = int(day)
        horizon.append(table)
    event_flags = ["is_ber_months", "is_christmas_season", "is_valentines_season", "is_halloween", "is_undas", "is_store_campaign", "is_area_event"]
    flags = predictions[event_flags]
    labels = pd.Series("unknown_calendar", index=predictions.index)
    labels.loc[flags.notna().all(axis=1)] = "regular"
    labels.loc[flags.eq(1).any(axis=1)] = "configured_event"
    seasons = []
    for name, subset in predictions.groupby(labels):
        table = compare_predictions(subset)
        table["calendar_slice"] = name
        seasons.append(table)
    frames = dict(metrics=result.metrics, validation_predictions=result.validation_predictions,
        test_predictions=result.test_predictions, forecasts=result.forecasts, refusals=result.refusals,
        fit_audit=result.fit_audit, coverage=result.coverage, recommendations=result.recommendations,
        ablations=ablation_deltas(result.metrics), horizon_metrics=pd.concat(horizon, ignore_index=True),
        seasonal_metrics=pd.concat(seasons, ignore_index=True))
    payloads = {f"{name}.csv": frame.to_csv(index=False, lineterminator="\n").encode("utf-8") for name, frame in frames.items()}
    payloads["experiment_summary.json"] = (json.dumps(result.summary, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)+"\n").encode("utf-8")
    payloads["experiment_manifest.json"] = (json.dumps(dict(bundle_type="bale_ml_private_experiment", schema_version="1.0.0",
        run_id=result.summary["run_id"], data_kind=result.summary["data_kind"], notice=result.summary["notice"], export_visibility="private_research_only",
        files={name: hashlib.sha256(content).hexdigest() for name, content in payloads.items()}), indent=2, sort_keys=True)+"\n").encode("utf-8")
    for name, content in payloads.items():
        if (output/name).exists() and (output/name).read_bytes() != content and not overwrite:
            raise FileExistsError(f"Refusing to replace different experiment files: {output/name}")
    output.mkdir(parents=True, exist_ok=True)
    for name, content in payloads.items():
        (output/name).write_bytes(content)
    return output
