"""Metrics on explicit shared keys, never silently method-specific populations."""

import hashlib
import json

import numpy as np
import pandas as pd


def regression_metrics(actual, predicted) -> dict:
    y, p = np.asarray(actual, dtype=float), np.asarray(predicted, dtype=float)
    if y.shape != p.shape or y.ndim != 1 or not np.isfinite(y).all() or not np.isfinite(p).all() or (y < 0).any():
        raise ValueError("Metrics require aligned finite, nonnegative actuals and finite predictions")
    if not len(y):
        return dict(MAE=None, RMSE=None, bias=None, WAPE=None, rows=0)
    error = p-y
    return dict(MAE=float(np.abs(error).mean()), RMSE=float(np.sqrt(np.mean(error**2))),
        bias=float(error.mean()), WAPE=float(100*np.abs(error).sum()/y.sum()) if y.sum() else None, rows=len(y))


def key_digest(rows: pd.DataFrame) -> str:
    return hashlib.sha256(json.dumps(sorted(rows["scored_key"].tolist()), separators=(",", ":")).encode()).hexdigest()


def compare_predictions(predictions: pd.DataFrame) -> pd.DataFrame:
    """Assert same issue/group/date keys and truth for every candidate within scope/stage."""
    result = []
    if predictions.empty:
        return pd.DataFrame()
    for (scope, stage), data in predictions.groupby(["task_scope", "stage"], sort=True):
        reference = None
        for (method, ablation), rows in data.groupby(["method", "ablation"], sort=True):
            if rows.scored_key.duplicated().any():
                raise ValueError("Duplicate scored keys")
            truth = rows.set_index("scored_key").actual_units.sort_index()
            if reference is None:
                reference = truth
            elif not truth.equals(reference):
                raise ValueError("Candidates must use identical scored keys and actual values")
            result.append(dict(task_scope=scope, stage=stage, method=method, ablation=ablation,
                **regression_metrics(rows.actual_units, rows.predicted_units),
                groups=rows.group_id.nunique(), folds=rows.issue_time.nunique(), scored_key_sha256=key_digest(rows)))
    table = pd.DataFrame(result)
    for (_scope, _stage), group in table.groupby(["task_scope", "stage"]):
        baselines = group.loc[group.method.isin(["repeat_last_week", "mean_last_four_matching_weekdays"])]
        if not baselines.empty:
            reference = baselines.sort_values(["MAE", "method"]).iloc[0]
            table.loc[group.index, "reference_baseline_method"] = reference.method
            table.loc[group.index, "reference_baseline_MAE"] = reference.MAE
            if reference.MAE:
                table.loc[group.index, "improvement_pct_vs_reference_baseline"] = 100*(reference.MAE-group.MAE)/reference.MAE
    return table


def select_validation(metrics: pd.DataFrame) -> dict[str, dict]:
    if metrics.empty or not metrics.stage.eq("validation").all():
        raise ValueError("Selection accepts validation metrics only")
    priority = {"repeat_last_week": 0, "mean_last_four_matching_weekdays": 1, "lightgbm": 2, "xgboost": 3, "random_forest": 4}
    selected = {}
    for scope, rows in metrics.groupby("task_scope"):
        ranked = rows.copy()
        ranked["tie_priority"] = ranked.method.map(priority)
        winner = ranked.sort_values(["MAE", "tie_priority", "ablation"], kind="stable").iloc[0]
        selected[scope] = dict(method=winner.method, ablation=winner.ablation,
            validation_MAE=float(winner.MAE), selection_basis="validation_MAE_only",
            scored_key_sha256=winner.scored_key_sha256)
    return selected
