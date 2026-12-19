"""Chronological direct-horizon pooled experiments over fresh issue snapshots."""

from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import uuid
from collections.abc import Callable

import numpy as np
import pandas as pd

from bale_ml.cleaning.common import active, calendar_date
from bale_ml.contracts import ExperimentConfig, FORECAST_TARGET, SYNTHETIC_NOTICE
from bale_ml.evaluation.metrics import compare_predictions, select_validation
from bale_ml.features.engineering import FEATURE_VERSION, FAMILIES
from bale_ml.ingestion.input_bundle import InputBundle, validate_input_bundle
from bale_ml.panels.daily import OBSERVED, SCOPE_KEYS
from .models import BASELINES, TREE_METHODS, make_model, model_columns, model_input, predict_nonnegative
from .schedule import TrainingSettings, issue_schedule


@dataclass(slots=True)
class IssueView:
    day: date
    panels: dict[str, pd.DataFrame]
    features: dict[str, pd.DataFrame]
    metadata: dict[str, list[dict]]
    audit: dict


@dataclass(slots=True)
class ExperimentResult:
    summary: dict
    validation_predictions: pd.DataFrame
    test_predictions: pd.DataFrame
    metrics: pd.DataFrame
    forecasts: pd.DataFrame
    refusals: pd.DataFrame
    fit_audit: pd.DataFrame
    coverage: pd.DataFrame
    recommendations: pd.DataFrame
    models: dict


def _issue(day: date) -> datetime:
    return datetime.fromisoformat(f"{day}T23:59:59+08:00")


def _group_id(row, scope):
    return json.dumps([str(row[col]) for col in SCOPE_KEYS[scope]], separators=(",", ":"))


def _decorate(features, panel, scope, day):
    rows = features.copy()
    if rows.empty:
        return rows
    rows["group_id"] = [_group_id(r, scope) for r in rows.to_dict("records")]
    recent = panel.loc[panel.date >= day-timedelta(days=27)]
    histories = {}
    for key, group in recent.groupby(list(SCOPE_KEYS[scope]), observed=True, sort=False):
        histories[tuple(str(k) for k in key)] = {r["date"]: r for r in group.to_dict("records")}
    baseline_one, baseline_four, last_states = [], [], []
    for row in rows.to_dict("records"):
        history = histories.get(tuple(str(row[c]) for c in SCOPE_KEYS[scope]), {})
        values = []
        for n in (1, 2, 3, 4):
            prior = history.get(row["forecast_date"]-timedelta(days=7*n))
            values.append(float(prior["units"]) if prior is not None and prior["observation_status"] in OBSERVED
                and prior["cohort_id"] == row["cohort_id"] and prior["unit_label"] == row["unit_label"] else np.nan)
        baseline_one.append(values[0])
        baseline_four.append(float(np.mean(values)) if np.isfinite(values).all() else np.nan)
        last = history.get(day, {})
        state = last.get("observation_status", "missing_report")
        if state == "incomplete_group" and last.get("limitation_codes") == "closed":
            state = "closed"
        last_states.append(state)
    rows[BASELINES[0]], rows[BASELINES[1]], rows["latest_status"] = baseline_one, baseline_four, last_states
    return rows


def _future_reason(row, scope, view):
    stores = {s["store_id"]: s for s in view.metadata["stores.csv"]}
    products = {(p["product_id"], p["variant_id"]): p for p in view.metadata["products.csv"]}
    target = row["forecast_date"]
    if scope == "area_category":
        source = view.panels["store_category"]
        known_stores = set(source.loc[(source.area_id == row["area_id"]) & (source.category_id == row["category_id"]), "store_id"].astype(str))
        members = {sid for sid in known_stores if active(stores[sid], view.day)}
        if {sid for sid in known_stores if active(stores[sid], target)} != members:
            return "scheduled_cohort_change"
    else:
        members = {row["store_id"]}
    for sid in members:
        store = stores[sid]
        if not active(store, target):
            return "inactive_future_store"
        if store.get("closed_weekday") and str(target.weekday()) == store["closed_weekday"]:
            return "scheduled_closed"
        for fact in view.metadata["inventory_daily.csv"]:
            product = products.get((fact["product_id"], fact["variant_id"]))
            if fact["store_id"] == sid and fact["date"] == target and product and product["category_id"] == row["category_id"]:
                if scope != "store_product" or (fact["product_id"], fact["variant_id"]) == (row["product_id"], row["variant_id"]):
                    if fact["stock_units"] == 0 or fact["availability_status"] == "stockout":
                        return "known_future_stockout"
                    if fact["availability_status"] == "unknown":
                        return "known_future_availability_unknown"
        offerings = [o for o in view.metadata["product_offerings.csv"] if o["store_id"] == sid and o["status"] == "active"
            and active(o, target, "effective_from", "effective_until") and (o["product_id"], o["variant_id"]) in products
            and products[(o["product_id"], o["variant_id"])]["category_id"] == row["category_id"]
            and active(products[(o["product_id"], o["variant_id"])], target)]
        if scope == "store_product":
            offerings = [o for o in offerings if o["product_id"] == row["product_id"] and o["variant_id"] == row["variant_id"]]
        if view.metadata["product_offerings.csv"] and not offerings or scope == "store_product" and not offerings:
            return "future_offering_unavailable"
    return ""


def eligible_requests(rows: pd.DataFrame, scope: str, view: IssueView, settings: TrainingSettings) -> pd.DataFrame:
    result = rows.copy()
    reasons = []
    for row in rows.to_dict("records"):
        reason = ""
        if view.audit["global_block"]:
            reason = "unsafe_source"
        elif row["history_age_days"] != 0:
            reason = "stale_history"
        elif row["history_known_days_28"] < settings.minimum_history_days:
            reason = "insufficient_history"
        elif row["latest_status"] not in OBSERVED | {"closed"}:
            reason = "latest_"+row["latest_status"]
        elif not np.isfinite([row[method] for method in BASELINES]).all():
            reason = "insufficient_matching_weekdays"
        else:
            reason = _future_reason(row, scope, view)
        reasons.append(reason)
    result["refusal_reason"] = reasons
    return result


def attach_truth(features: pd.DataFrame, panel: pd.DataFrame, scope: str, *, known_by: date) -> pd.DataFrame:
    """Truth is from an explicitly later observation snapshot, never a feature input."""
    keys = list(SCOPE_KEYS[scope])
    labels = panel[keys+["date", "units", "cohort_id", "unit_label", "observation_status"]].copy()
    labels = labels.rename(columns={"date": "forecast_date", "units": "actual_units", "cohort_id": "truth_cohort", "unit_label": "truth_unit"})
    for key in keys:
        labels[key] = labels[key].astype(str)
    merged = features.merge(labels, on=keys+["forecast_date"], how="left", validate="many_to_one")
    valid = merged.observation_status.isin(OBSERVED) & merged.actual_units.notna()
    valid &= (merged.cohort_id == merged.truth_cohort) & (merged.unit_label == merged.truth_unit)
    valid &= merged.forecast_date <= known_by
    return merged.loc[valid].copy()


def _source_provenance():
    package = Path(__file__).parents[1]
    digest = hashlib.sha256()
    for path in sorted(package.rglob("*.py")):
        digest.update(path.relative_to(package).as_posix().encode()+b"\0"+path.read_bytes())
    root = package.parents[1]
    result = dict(source_revision=None, branch=None, working_tree_dirty=None, package_code_sha256=digest.hexdigest())
    if not (root/".git").exists():
        source_manifest = root/"source_manifest.json"
        if source_manifest.exists():
            packaged = json.loads(source_manifest.read_text(encoding="utf-8")).get("provenance", {})
            if packaged.get("package_code_sha256") == result["package_code_sha256"]:
                for key in ("source_revision", "branch", "working_tree_dirty"):
                    result[key] = packaged.get(key)
                result["source_transport"] = "verified_source_archive"
        return result
    for command, key in ((["rev-parse", "HEAD"], "source_revision"), (["branch", "--show-current"], "branch"), (["status", "--porcelain"], "working_tree_dirty")):
        try:
            run = subprocess.run(["git", "-c", f"safe.directory={root.as_posix()}", *command], cwd=root, capture_output=True, text=True, timeout=10)
            if run.returncode == 0:
                result[key] = bool(run.stdout.strip()) if key == "working_tree_dirty" else run.stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            pass
    return result


def run_experiment(config: ExperimentConfig, input_bundle: InputBundle | Path | str, *, settings: TrainingSettings | None = None,
                   progress: Callable[[str], None] | None = None) -> ExperimentResult:
    """Select with validation only, report final test once, then refit for publication."""
    from bale_ml.pipeline import prepare_data

    settings = settings or TrainingSettings()
    provenance = _source_provenance()
    bundle = input_bundle if isinstance(input_bundle, InputBundle) else validate_input_bundle(input_bundle)
    local_issue = pd.Timestamp(config.issue_time).tz_convert("Asia/Manila")
    cutoff = local_issue.date()
    if (local_issue.hour, local_issue.minute, local_issue.second) != (23, 59, 59) or cutoff > calendar_date(bundle.manifest["end_date"]):
        raise ValueError("Evaluated runs require an end-of-day issue within the source period")
    schedule = issue_schedule(calendar_date(bundle.manifest["start_date"]), cutoff, settings)
    scopes = [scope.value for scope in config.scopes]
    cache, fit_records, coverage_records, all_refusals = {}, [], [], []
    emit = progress or (lambda message: None)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"_"+uuid.uuid4().hex[:8]

    def view(day):
        if day not in cache:
            emit(f"Preparing issue {day}")
            result = prepare_data(ExperimentConfig(issue_time=_issue(day), seed=config.seed), bundle)
            panels = result.panels
            # Keep compact data, not millions of copied raw sale dictionaries per fold.
            for panel in panels.values():
                for column in ("store_id", "area_id", "category_id", "product_id", "variant_id", "observation_status", "unit_label", "cohort_id"):
                    panel[column] = panel[column].astype("category")
            features = {scope: _decorate(result.features[scope], panels[scope], scope, day) for scope in scopes}
            metadata = {name: result.snapshot.tables[name] for name in ("stores.csv", "products.csv", "product_offerings.csv", "inventory_daily.csv", "areas.csv", "categories.csv")}
            cache[day] = IssueView(day, panels, features, metadata, result.snapshot.audit)
        return cache[day]

    origins = schedule["training_origins"]
    # Source/preparation snapshots for training origins contain no final-test facts.
    for day in origins+schedule["validation_issues"]:
        view(day)
    ablations = {}
    for scope in scopes:
        available = all(not view(day).features[scope].empty and view(day).features[scope].behavior_available.any() for day in schedule["validation_issues"])
        ablations[scope] = ["A0", "A1", "A2"]+(["A3"] if available and any(view(day).features[scope].behavior_available.any() for day in origins) else [])

    def training_rows(fit_day, scope):
        label_view = view(fit_day)
        dates = sorted(set(origins+[d for d in schedule["validation_issues"]+[schedule["test_issue"]] if d+timedelta(days=7) <= fit_day]))
        parts = []
        for day in dates:
            if day+timedelta(days=7) > fit_day:
                continue
            source = view(day)
            requests = eligible_requests(source.features[scope], scope, source, settings)
            requests = requests.loc[requests.refusal_reason == ""]
            if not requests.empty:
                labeled = attach_truth(requests, label_view.panels[scope], scope, known_by=fit_day)
                if not labeled.empty:
                    for column in (name for columns in FAMILIES.values() for name in columns):
                        labeled[column] = pd.to_numeric(labeled[column], errors="coerce").astype(float)
                    parts.append(labeled)
        rows = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
        if rows.empty or len(rows) < 14:
            raise ValueError(f"Insufficient observed training examples for {scope} at {fit_day}")
        if rows.forecast_date.max() > fit_day or any(pd.Timestamp(t).tz_convert("Asia/Manila").date() >= fit_day for t in rows.issue_time):
            raise AssertionError("Training chronology violation")
        return rows

    def requests_for(day, scope, train):
        current = view(day)
        requests = eligible_requests(current.features[scope], scope, current, settings)
        seen = train.groupby(["group_id", "cohort_id", "unit_label"], observed=True).issue_time.nunique()
        supported = {key for key, count in seen.items() if count >= 2}
        for index, row in requests.iterrows():
            if not row.refusal_reason and (row.group_id, row.cohort_id, row.unit_label) not in supported:
                requests.loc[index, "refusal_reason"] = "cold_start_or_changed_cohort"
        refused = requests.loc[requests.refusal_reason != ""].copy()
        if not refused.empty:
            refused["evaluation_issue"] = str(day)
            all_refusals.append(refused)
        return requests.loc[requests.refusal_reason == ""].copy(), len(requests)

    def fit_predict(method, ablation, scope, train, requests, day, stage):
        if method in BASELINES:
            return requests[method].to_numpy(dtype=float), None
        model = make_model(method, scope, ablation, seed=config.seed, trees=settings.trees, threads=settings.threads)
        model.fit(model_input(train, scope, ablation), train.actual_units.to_numpy(dtype=float))
        fit_records.append(dict(stage=stage, task_scope=scope, method=method, ablation=ablation,
            issue_time=_issue(day).isoformat(), rows=len(train), training_origins=train.issue_time.nunique(),
            maximum_label_date=str(train.forecast_date.max()), minimum_origin=str(min(train.issue_time)),
            maximum_origin=str(max(train.issue_time)), knowledge_cutoff=_issue(day).isoformat(),
            columns=model_columns(scope, ablation)[0]+model_columns(scope, ablation)[1]))
        return predict_nonnegative(model, requests, scope, ablation), model

    def score(day, scope, candidates, stage):
        train = training_rows(day, scope)
        requests, total = requests_for(day, scope, train)
        truth_day = day+timedelta(days=7)
        scored = attach_truth(requests, view(truth_day).panels[scope], scope, known_by=truth_day)
        if scored.empty:
            raise ValueError(f"No common eligible scored rows for {scope} at {day}")
        scored["scored_key"] = [json.dumps([scope, str(day), row["group_id"], str(row["forecast_date"]), row["cohort_id"]], separators=(",", ":")) for row in scored.to_dict("records")]
        coverage_records.append(dict(stage=stage, task_scope=scope, issue_time=_issue(day).isoformat(),
            requested_rows=total, eligible_prediction_rows=len(requests), scored_rows=len(scored),
            scored_groups=scored.group_id.nunique(), truth_as_of=_issue(truth_day).isoformat()))
        parts = []
        for method, ablation in candidates:
            emit(f"{stage} {day} {scope} {method} {ablation} ({len(train)} training rows)")
            predicted, _ = fit_predict(method, ablation, scope, train, scored, day, stage)
            part = scored.copy()
            part["predicted_units"], part["method"], part["ablation"], part["stage"] = predicted, method, ablation, stage
            parts.append(part)
        return pd.concat(parts, ignore_index=True)

    validation_parts = []
    for day in schedule["validation_issues"]:
        for scope in scopes:
            candidates = [(b, "baseline") for b in BASELINES]+[(m, a) for m in TREE_METHODS for a in ablations[scope]]
            validation_parts.append(score(day, scope, candidates, "validation"))
    validation_predictions = pd.concat(validation_parts, ignore_index=True)
    validation_metrics = compare_predictions(validation_predictions)
    selected = select_validation(validation_metrics.loc[validation_metrics.method.isin(TREE_METHODS)])
    best_baselines = select_validation(validation_metrics.loc[validation_metrics.method.isin(BASELINES)])
    # Freeze choices BEFORE evaluating any final-test outcomes. No fallback uses test MAE.
    selection_json = json.dumps(selected, sort_keys=True)
    selection_digest = hashlib.sha256(selection_json.encode()).hexdigest()
    test_parts = []
    for scope in scopes:
        candidates = list(dict.fromkeys([(selected[scope]["method"], selected[scope]["ablation"]), (best_baselines[scope]["method"], "baseline")]))
        test_parts.append(score(schedule["test_issue"], scope, candidates, "test"))
    test_predictions = pd.concat(test_parts, ignore_index=True)
    if json.dumps(selected, sort_keys=True) != selection_json:
        raise AssertionError("Final test changed a frozen validation choice")
    metrics = pd.concat([validation_metrics, compare_predictions(test_predictions)], ignore_index=True)
    final_view, forecasts, final_models, training_calendar_coverage = view(cutoff), [], {}, {}
    for scope in scopes:
        train = training_rows(cutoff, scope)
        training_calendar_coverage[scope] = {column: dict(known_rows=int(train[column].notna().sum()), positive_rows=int(train[column].eq(1).sum()))
            for column in FAMILIES["seasons"] if column.startswith("is_")}
        requests, total = requests_for(cutoff, scope, train)
        choice = selected[scope]
        if requests.empty:
            predicted, fitted = np.array([]), None
        else:
            predicted, fitted = fit_predict(choice["method"], choice["ablation"], scope, train, requests, cutoff, "publication_refit")
        final_models[scope] = fitted
        emitted = requests.copy()
        emitted["predicted_units"] = predicted
        emitted["forecast_status"] = "publishable"
        refused = eligible_requests(final_view.features[scope], scope, final_view, settings)
        published_keys = set(zip(requests.group_id, requests.forecast_date))
        refused = refused.loc[[ (r.group_id, r.forecast_date) not in published_keys for r in refused.itertuples() ]].copy()
        refused["predicted_units"], refused["forecast_status"] = np.nan, "withheld"
        refused.loc[refused.refusal_reason == "", "refusal_reason"] = "cold_start_or_changed_cohort"
        emitted = pd.concat([emitted, refused], ignore_index=True)
        emitted["method"], emitted["ablation"], emitted["run_id"] = choice["method"], choice["ablation"], run_id
        emitted["forecast_issue_time"] = _issue(cutoff).isoformat()
        emitted["model_version"] = f"{run_id}_{scope}_{choice['method']}_{choice['ablation']}"
        emitted["coverage_status"] = np.where(emitted.forecast_status == "publishable", "historically_supported", "unsupported")
        emitted["limitation_codes"] = "independently_estimated_totals;future_availability_assumed_unchanged"
        forecasts.append(emitted)
    forecast_frame = pd.concat(forecasts, ignore_index=True)
    published = forecast_frame.loc[forecast_frame.forecast_status == "publishable", "predicted_units"]
    if not np.isfinite(published).all() or (published < 0).any():
        raise AssertionError("Invalid published forecasts")
    recommendations = _recommendations(bundle, final_view, forecast_frame)
    summary = dict(run_id=run_id, dataset_id=bundle.manifest["dataset_id"], data_kind=bundle.manifest["data_kind"],
        notice=SYNTHETIC_NOTICE if bundle.manifest["data_kind"] == "synthetic" else "Private research — not approved for website export",
        forecast_target=FORECAST_TARGET, feature_version=FEATURE_VERSION, generated_at_utc=datetime.now(timezone.utc).isoformat(),
        forecast_issue_time=_issue(cutoff).isoformat(), horizon_days=7, geography_basis="store_origin",
        approach="pooled_direct_horizon_trained_models_validation_MAE", settings=asdict(settings),
        random_seed=config.seed, source_start_date=bundle.manifest["start_date"], source_end_date=bundle.manifest["end_date"],
        training_calendar_coverage=training_calendar_coverage,
        schedule={key: [str(d) for d in value] if isinstance(value, list) else str(value) for key, value in schedule.items()},
        selected_models=selected, best_validation_baselines=best_baselines, selection_sha256=selection_digest, test_used_for_selection=False,
        ablations=ablations, skipped_ablations={scope: [] if "A3" in ablations[scope] else ["A3: no valid behavior in training/validation snapshots"] for scope in scopes},
        training_performed=True, published_rows=len(published), withheld_rows=int(forecast_frame.forecast_status.eq("withheld").sum()),
        provenance=provenance, input_files=bundle.manifest["files"],
        input_generator_version=bundle.manifest.get("generator_version"),
        dependency_versions={name: version(name) for name in ("numpy", "pandas", "scikit-learn", "lightgbm", "xgboost")},
        data_quality_summary=final_view.audit,
        limitations=["Synthetic performance is conditional on generation assumptions, not validated actual Panabo demand." if bundle.manifest["data_kind"] == "synthetic" else "Private recorded-sales evaluation does not validate latent unmet demand.",
            "Targets are recorded completed sales; future availability/participation is assumed unchanged unless explicit schedules forbid it.",
            "Candidate comparison uses common fully supported weekday keys; refused groups/dates are outside reported accuracy.",
            "Category/product/area totals are independently estimated and not reconciled.",
            "Negative numerical model outputs are clamped to zero; no prediction intervals are calibrated.",
            "No hyperparameter search: all tree candidates use the same predeclared tree budget; the algorithms still differ in complexity.",
            "Recommendations are a rule-based synthetic ranking, not per-customer numerical forecasts.",
            *final_view.audit["limitations"]])
    return ExperimentResult(summary, validation_predictions, test_predictions, metrics, forecast_frame,
        pd.concat(all_refusals, ignore_index=True) if all_refusals else pd.DataFrame(), pd.DataFrame(fit_records),
        pd.DataFrame(coverage_records), recommendations, final_models)


def _recommendations(bundle, view, forecasts):
    if bundle.manifest["data_kind"] != "synthetic":
        return pd.DataFrame()
    profiles = bundle.tables.get("customers_demo.csv", [])
    stores = {r["store_id"]: r for r in view.metadata["stores.csv"]}
    source = forecasts.loc[(forecasts.task_scope == "store_product") & (forecasts.forecast_status == "publishable")]
    if source.empty:
        return pd.DataFrame()
    ranked_products = source.groupby(["store_id", "product_id", "variant_id", "category_id"], dropna=False, observed=True).predicted_units.sum().reset_index()
    rows = []
    for profile in profiles:
        candidates = []
        for product in ranked_products.to_dict("records"):
            reasons = ["participating_store_forecast_context"]
            preference = product["category_id"] == profile["preferred_category_id"]
            nearby = stores[product["store_id"]]["store_area_id"] == profile["area_id"]
            if preference:
                reasons.append("preferred_category")
            if nearby:
                reasons.append("nearby_store_origin")
            score = int(preference)*2+int(nearby)+float(product["predicted_units"])/(1+float(product["predicted_units"]))*.25
            candidates.append(dict(customer_id=profile["customer_id"], store_id=product["store_id"], product_id=product["product_id"],
                variant_id=product["variant_id"], reason_codes=";".join(reasons), availability_status="unknown",
                source="rule_based_synthetic_preferences", ranking_score=score))
        for rank, row in enumerate(sorted(candidates, key=lambda r: (-r["ranking_score"], r["store_id"], r["product_id"]))[:10], 1):
            rows.append({**row, "rank": rank})
    return pd.DataFrame(rows)
