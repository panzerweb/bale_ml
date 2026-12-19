"""Synthetic-only allowlisted JSON boundary between Python and the static website."""

from collections import Counter
from datetime import date, datetime, timedelta, timezone
import math
import re
import json

import pandas as pd

from bale_ml.contracts import FORECAST_TARGET, SYNTHETIC_NOTICE
from bale_ml.cleaning.common import active
from bale_ml.panels.daily import SCOPE_KEYS, OBSERVED
from .archive import clean_json, json_bytes, parse_json, read_archive, records, require, verify_manifest, zip_bytes

FORECAST_PATHS = {"area_category": "forecasts/area_categories.json", "store_category": "forecasts/store_categories.json", "store_product": "forecasts/store_products.json"}
REQUIRED = frozenset({"manifest.json", "experiment_summary.json", "metric_comparison.json", "backtest_chart_points.json", "data_quality_summary.json",
    "insights/geographic_trends.json", "insights/seasonal_trends.json", "insights/customer_recommendations.json",
    "demo/stores.json", "demo/customers.json", "demo/catalog.json", *FORECAST_PATHS.values()})
OPTIONAL = frozenset({"history/observations.json", "insights/seasonal_calendar.json", "feature_ablations.json", "feature_dictionary.json"})
V2_PATHS = frozenset({"insights/store_history.json", "insights/buyer_sales.json", "insights/forecast_context.json", "geographic/buyer_areas.geojson"})
FORECAST_FIELDS = ("run_id", "task_scope", "store_id", "area_id", "category_id", "product_id", "variant_id", "forecast_issue_time", "forecast_date", "horizon_day", "predicted_units", "unit_label", "method", "ablation", "model_version", "forecast_status", "coverage_status", "limitation_codes")
METRIC_FIELDS = ("run_id", "dataset_id", "task_scope", "stage", "method", "ablation", "metric_name", "value", "rows", "groups", "folds", "scored_key_sha256", "window_start", "window_end")


def _id(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,99}", value) is not None and value not in {"constructor", "prototype"}, "Unsafe/empty public identity")


def _label(value):
    require(isinstance(value, str) and 0 < len(value) <= 200 and not any(ord(c) < 32 for c in value), "Invalid display label")
    require(not re.search(r"[<>@]|https?://|\b(?:demo|fake|mock|sample|test|synthetic)\b|\d{7,}", value, re.I), "Unsafe/private/artificial display label")


def _time(value):
    result = datetime.fromisoformat(value)
    require(result.utcoffset() is not None, "Timestamp must have offset")
    return result


def _strict(record, allowed):
    require(isinstance(record, dict) and set(record) <= set(allowed), "Unexpected/private record fields")


def metric_records(result):
    rows = []
    predictions = pd.concat([result.validation_predictions, result.test_predictions], ignore_index=True)
    for metric in result.metrics.to_dict("records"):
        subset = predictions.loc[(predictions.task_scope == metric["task_scope"]) & (predictions.stage == metric["stage"])]
        for name in ("MAE", "RMSE", "bias", "WAPE"):
            rows.append(dict(run_id=result.summary["run_id"], dataset_id=result.summary["dataset_id"],
                **{key: metric[key] for key in ("task_scope", "stage", "method", "ablation", "rows", "groups", "folds", "scored_key_sha256")},
                metric_name=name, value=metric[name], window_start=str(min(subset.forecast_date))[:10], window_end=str(max(subset.forecast_date))[:10]))
    return clean_json(rows)


def _backtests(result):
    parts = pd.concat([result.validation_predictions, result.test_predictions], ignore_index=True).copy()
    parts["absolute_error"] = (parts.predicted_units-parts.actual_units).abs()
    keys = ["task_scope", "stage", "method", "ablation", "issue_time", "forecast_date", "horizon_day"]
    grouped = parts.groupby(keys, observed=True, dropna=False).agg(actual_units_sum=("actual_units", "sum"),
        predicted_units_sum=("predicted_units", "sum"), MAE=("absolute_error", "mean"), rows=("actual_units", "size"), groups=("group_id", "nunique")).reset_index()
    grouped["run_id"] = result.summary["run_id"]
    return records(grouped)


def _geography(prepared):
    panel = prepared.panels["area_category"]
    if panel.empty:
        return []
    end = panel.date.max()
    rows = []
    for (area, category), group in panel.groupby(["area_id", "category_id"], observed=True, sort=True):
        recent = group.loc[group.date > end-timedelta(days=7)]
        prior = group.loc[(group.date <= end-timedelta(days=7)) & (group.date > end-timedelta(days=14))]
        valid_recent = len(recent) == 7 and recent.units.notna().all()
        valid_prior = len(prior) == 7 and prior.units.notna().all()
        last = float(recent.units.sum()) if valid_recent else None
        previous = float(prior.units.sum()) if valid_prior else None
        rows.append(dict(area_id=area, category_id=category, geography_basis="store_origin", as_of=str(end),
            recent_units=last, prior_units=previous, change_pct=100*(last-previous)/previous if last is not None and previous else None,
            observed_days_7=int(recent.units.notna().sum()), expected_days=7, participating_stores=int(group.expected_members.iloc[-1]),
            status="complete" if valid_recent and valid_prior else "insufficient_coverage"))
    return rows


def _seasons(prepared, result):
    # Historical descriptive aggregates for configured global events only. Scope-
    # specific events are exported as calendar facts, never relabeled citywide effects.
    panel = prepared.panels["area_category"]
    events = [e for e in prepared.snapshot.tables["seasonal_events.csv"] if e["is_active"] == "true" and e["geographic_scope"] == "global"]
    parts = []
    for category, group in panel.groupby("category_id", observed=True):
        for event_type in sorted({e["event_type"] for e in events} | {"regular"}):
            periods = [(date.fromisoformat(e["date_start"]), date.fromisoformat(e["date_end"])) for e in events if event_type == "regular" or e["event_type"] == event_type]
            mask = group.date.map(lambda day: any(start <= day <= end for start, end in periods))
            chosen = group.loc[~mask if event_type == "regular" else mask]
            if chosen.empty:
                continue
            valid = chosen.units.dropna()
            parts.append(dict(category_id=category, event_type=event_type, task_scope="area_category", geography_basis="store_origin",
                rows=len(chosen), observed_rows=len(valid), dates=chosen.date.nunique(), mean_units=float(valid.mean()) if len(valid) else None,
                total_units=float(valid.sum()) if len(valid) else None, interpretation="descriptive_configured_period_not_causal_uplift"))
    return clean_json(dict(historical_sales=parts, limitations=["Global configured periods only; events overlap and can count the same observation in multiple event groups.",
        "Means across participating area/category observations are descriptive and not causal uplift.",
        "Training-origin sampling may omit holiday target weeks; see training_calendar_coverage."], training_calendar_coverage=result.summary.get("training_calendar_coverage")))


def website_payloads(result, bundle, prepared, *, history_days=90):
    require(bundle.manifest["data_kind"] == result.summary["data_kind"] == "synthetic", "Website export requires synthetic-only source/result")
    require(type(history_days) is int and 1 <= history_days <= 90, "Website history limit is 1–90 days")
    t = prepared.snapshot.tables
    stores = [dict(store_id=r["store_id"], store_name=r["store_name"], area_id=r["store_area_id"],
        active_from=r["active_from"], active_status="active" if active(r, prepared.snapshot.issue_time.tz_convert("Asia/Manila").date()) else "inactive") for r in t["stores.csv"]]
    customers = [{key: row[key] for key in ("customer_id", "display_name", "area_id", "preferred_category_id")} for row in bundle.tables.get("customers_demo.csv", [])]
    catalog = dict(areas=[{key: r[key] for key in ("area_id", "city", "barangay")} | {"psgc_code": r.get("psgc_code") or None} for r in t["areas.csv"]],
        categories=[{key: r[key] for key in ("category_id", "category_name")} for r in t["categories.csv"]],
        products=[{key: r[key] for key in ("product_id", "variant_id", "category_id", "product_name", "variant_name", "unit_label")} for r in t["products.csv"]],
        offerings=[{key: r[key] for key in ("store_id", "product_id", "variant_id", "effective_from", "effective_until", "status")} for r in t["product_offerings.csv"]])
    summary_fields = ("run_id", "dataset_id", "data_kind", "notice", "forecast_target", "feature_version", "generated_at_utc", "forecast_issue_time", "horizon_days", "geography_basis", "approach", "settings", "schedule", "selected_models", "best_validation_baselines", "test_used_for_selection", "selection_sha256", "ablations", "skipped_ablations", "published_rows", "withheld_rows", "limitations", "dependency_versions", "random_seed", "training_calendar_coverage")
    summary = {key: result.summary[key] for key in summary_fields if key in result.summary}
    summary.update(source_start_date=bundle.manifest["start_date"], source_end_date=bundle.manifest["end_date"], history_days_exported=history_days,
        stores=len(stores), areas=len(catalog["areas"]), products=len(catalog["products"]), category_count=len(catalog["categories"]), totals_policy="independently_estimated")
    forecasts = result.forecasts.copy()
    forecasts["limitation_codes"] = [list(filter(None, str(value).split(";"))) for value in forecasts.limitation_codes]
    for index, row in forecasts.iterrows():
        if row.forecast_status == "withheld":
            forecasts.at[index, "limitation_codes"] = row.limitation_codes+[str(row.refusal_reason)]
    forecasts["horizon_day"] = forecasts.horizon_day.astype(int)
    payloads = {"experiment_summary.json": json_bytes(summary), "metric_comparison.json": json_bytes(metric_records(result)),
        "backtest_chart_points.json": json_bytes(_backtests(result)), "data_quality_summary.json": json_bytes(prepared.snapshot.audit),
        "demo/stores.json": json_bytes(stores), "demo/customers.json": json_bytes(customers), "demo/catalog.json": json_bytes(catalog),
        "insights/geographic_trends.json": json_bytes(_geography(prepared)), "insights/seasonal_trends.json": json_bytes(_seasons(prepared, result))}
    for scope, name in FORECAST_PATHS.items():
        payloads[name] = json_bytes(records(forecasts.loc[forecasts.task_scope == scope], list(FORECAST_FIELDS)))
    rec_fields = ["customer_id", "store_id", "product_id", "variant_id", "rank", "reason_codes", "availability_status", "source"]
    recs = records(result.recommendations, rec_fields) if not result.recommendations.empty else []
    for row in recs:
        row["reason_codes"] = row["reason_codes"].split(";")
    payloads["insights/customer_recommendations.json"] = json_bytes(recs)
    history = []
    for scope, panel in prepared.panels.items():
        if not panel.empty:
            selected = panel.loc[panel.date > panel.date.max()-timedelta(days=history_days)]
            for row in records(selected, ["store_id", "area_id", "category_id", "product_id", "variant_id", "date", "units", "observation_status", "unit_label", "cohort_id", "expected_members", "observed_members"]):
                row["task_scope"], row["actual_units"] = scope, row.pop("units")
                history.append(row)
    payloads["history/observations.json"] = json_bytes(history)
    calendar_fields = ("event_id", "event_name", "event_type", "date_start", "date_end", "geographic_scope", "scope_id", "known_at", "is_active")
    payloads["insights/seasonal_calendar.json"] = json_bytes([{key: row.get(key) for key in calendar_fields} for row in t["seasonal_events.csv"]])
    from bale_ml.evaluation.reporting import ablation_deltas
    from bale_ml.features.engineering import feature_dictionary
    payloads["feature_ablations.json"] = json_bytes(records(ablation_deltas(result.metrics)))
    payloads["feature_dictionary.json"] = json_bytes(feature_dictionary())
    from bale_ml.insights import store_owner_insights
    from bale_ml.geography import buyer_boundaries
    insights = store_owner_insights(prepared, result)
    # Compact full-period aggregates preserve archive budgets; no raw identities.
    def compact(value):
        return json.dumps(clean_json(value), ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    payloads["insights/store_history.json"] = compact({k: insights[k] for k in ("source_start_date", "source_end_date", "daily_sales", "seasonal_sales", "selection_policy", "limitations")})
    payloads["insights/buyer_sales.json"] = compact(insights["buyer_sales"])
    payloads["insights/forecast_context.json"] = compact(dict(daily_context=insights["forecast_context"], rankings=insights["forecast_rankings"]))
    payloads["geographic/buyer_areas.geojson"] = compact(buyer_boundaries(t["areas.csv"]))
    return payloads


def make_website_bundle(result, bundle, prepared, *, history_days=90):
    provenance = result.summary.get("provenance", {})
    manifest = dict(schema_version="2.0.0", bundle_type="bale_ml_website_results", run_id=result.summary["run_id"], dataset_id=result.summary["dataset_id"],
        data_kind="synthetic", notice=SYNTHETIC_NOTICE, export_visibility="synthetic_demo_only", generated_at_utc=datetime.now(timezone.utc).isoformat(),
        timezone="Asia/Manila", forecast_target=FORECAST_TARGET, forecast_issue_date=str(prepared.snapshot.issue_time.tz_convert("Asia/Manila").date()),
        horizon_days=7, geography_basis="store_origin", source_revision=provenance.get("source_revision"),
        source_working_tree_dirty=provenance.get("working_tree_dirty"), package_code_sha256=provenance.get("package_code_sha256"),
        feature_version=result.summary["feature_version"])
    content = zip_bytes(website_payloads(result, bundle, prepared, history_days=history_days), manifest)
    validate_website_bundle(content)
    return content


def _validate_website_bundle(source):
    payloads = read_archive(source, allowed=lambda name: name in REQUIRED | OPTIONAL | V2_PATHS, max_files=len(REQUIRED | OPTIONAL | V2_PATHS), max_total=256*1024**2)
    manifest = verify_manifest(payloads, "bale_ml_website_results", versions=("1.0.0", "2.0.0"))
    require(V2_PATHS | OPTIONAL <= set(payloads) if manifest["schema_version"] == "2.0.0" else not V2_PATHS.intersection(payloads), "Version-specific reporting payloads missing/unexpected")
    require(REQUIRED <= set(payloads), "Missing required website payloads")
    require(manifest.get("data_kind") == "synthetic" and manifest.get("notice") == SYNTHETIC_NOTICE and manifest.get("export_visibility") == "synthetic_demo_only", "Website provenance/privacy mismatch")
    require(manifest.get("timezone") == "Asia/Manila" and manifest.get("horizon_days") == 7 and manifest.get("geography_basis") == "store_origin" and manifest.get("forecast_target") == FORECAST_TARGET, "Unsupported forecast semantics")
    _time(manifest["generated_at_utc"])
    issue = date.fromisoformat(manifest["forecast_issue_date"])
    data = {name: parse_json(value) for name, value in payloads.items() if name != "manifest.json"}
    summary = data["experiment_summary.json"]
    _strict(summary, ("run_id", "dataset_id", "data_kind", "notice", "forecast_target", "feature_version", "generated_at_utc", "forecast_issue_time", "horizon_days", "geography_basis", "approach", "settings", "schedule", "selected_models", "best_validation_baselines", "test_used_for_selection", "selection_sha256", "ablations", "skipped_ablations", "published_rows", "withheld_rows", "limitations", "dependency_versions", "random_seed", "training_calendar_coverage", "source_start_date", "source_end_date", "history_days_exported", "stores", "areas", "products", "category_count", "totals_policy"))
    require(summary.get("run_id") == manifest["run_id"] and summary.get("dataset_id") == manifest["dataset_id"] and summary.get("data_kind") == "synthetic", "Summary identity mismatch")
    require(summary.get("notice") == SYNTHETIC_NOTICE and summary.get("test_used_for_selection") is False, "Invalid summary disclosure/selection")
    issue_instant = _time(summary["forecast_issue_time"])
    require(issue_instant.astimezone(timezone(timedelta(hours=8))).date() == issue, "Summary issue mismatch")
    quality = data["data_quality_summary.json"]
    _strict(quality, ("behavior_available", "blocked_observations", "global_block", "limitations", "source_timezone_for_naive", "static_metadata_tables", "tables"))
    from bale_ml.contracts.input import TABLE_COLUMNS
    require(set(quality["tables"]) <= set(TABLE_COLUMNS), "Unknown quality table")
    for counts in quality["tables"].values():
        _strict(counts, ("accepted_rows", "duplicate_rows_removed", "excluded_rows", "input_rows", "quarantined_rows", "visible_rows", "not_processed_rows"))
        require(all(type(v) is int and v >= 0 for v in counts.values()), "Invalid quality count")
    catalog = data["demo/catalog.json"]
    _strict(catalog, ("areas", "categories", "products", "offerings"))
    def identity_map(rows, fields, allowed, names=()):
        require(isinstance(rows, list), "Dictionary must be an array")
        output = {}
        for row in rows:
            _strict(row, allowed)
            key = tuple(row[field] for field in fields)
            for value in key:
                _id(value)
            require(key not in output, "Duplicate dictionary identity")
            for field in names:
                _label(row[field])
            output[key] = row
        return output
    areas = identity_map(catalog["areas"], ("area_id",), ("area_id", "city", "barangay", "psgc_code"), ("city", "barangay"))
    categories = identity_map(catalog["categories"], ("category_id",), ("category_id", "category_name"), ("category_name",))
    products = identity_map(catalog["products"], ("product_id", "variant_id"), ("product_id", "variant_id", "category_id", "product_name", "variant_name", "unit_label"), ("product_name", "variant_name", "unit_label"))
    stores = identity_map(data["demo/stores.json"], ("store_id",), ("store_id", "store_name", "area_id", "active_from", "active_status"), ("store_name",))
    customers = identity_map(data["demo/customers.json"], ("customer_id",), ("customer_id", "display_name", "area_id", "preferred_category_id"), ("display_name",))
    require(all((r["area_id"],) in areas for r in [*stores.values(), *customers.values()]), "Unknown persona area")
    require(all((r["category_id"],) in categories for r in products.values()), "Unknown catalog category")
    require(all((r["preferred_category_id"],) in categories for r in customers.values()), "Unknown preference category")
    offering_keys = set()
    for row in catalog["offerings"]:
        _strict(row, ("store_id", "product_id", "variant_id", "effective_from", "effective_until", "status"))
        require((row["store_id"],) in stores and (row["product_id"], row["variant_id"]) in products, "Invalid offering references")
        require(row["status"] in {"active", "inactive", "discontinued"} and date.fromisoformat(row["effective_from"]) <= date.fromisoformat(row["effective_until"] or "9999-12-31"), "Invalid offering period/status")
        offering_keys.add((row["store_id"], row["product_id"], row["variant_id"]))
    forecast_groups = Counter()
    seen = set()
    for scope, path in FORECAST_PATHS.items():
        for row in data[path]:
            _strict(row, FORECAST_FIELDS)
            require(row["run_id"] == manifest["run_id"] and row["task_scope"] == scope, "Forecast run/scope mismatch")
            require((row["area_id"],) in areas and (row["category_id"],) in categories, "Unknown forecast area/category")
            if scope != "area_category":
                require((row["store_id"],) in stores and stores[(row["store_id"],)]["area_id"] == row["area_id"], "Unknown/mismatched forecast store")
            else:
                require(row["store_id"] is None, "Area forecast must not carry store identity")
            if scope == "store_product":
                item = products.get((row["product_id"], row["variant_id"]))
                require(item is not None and item["category_id"] == row["category_id"] and item["unit_label"] == row["unit_label"], "Unknown/mismatched forecast variant/unit")
            else:
                require(row["product_id"] is None and row["variant_id"] is None, "Category forecast cannot carry product identity")
            day = date.fromisoformat(row["forecast_date"])
            require(type(row["horizon_day"]) is int and 1 <= row["horizon_day"] <= 7 and day == issue+timedelta(days=row["horizon_day"]), "Forecast date/horizon mismatch")
            require(_time(row["forecast_issue_time"]) == issue_instant, "Forecast issue mismatch")
            require(row["forecast_status"] in {"publishable", "withheld"} and isinstance(row["limitation_codes"], list), "Invalid forecast status/codes")
            value = row["predicted_units"]
            require(value is None if row["forecast_status"] == "withheld" else type(value) in {int, float} and math.isfinite(value) and value >= 0, "Invalid forecast status/value")
            require(row["forecast_status"] != "withheld" or bool(row["limitation_codes"]), "Withheld prediction requires reason")
            key = scope, *(row[c] for c in SCOPE_KEYS[scope]), row["forecast_date"]
            require(key not in seen, "Duplicate forecast key")
            seen.add(key)
            forecast_groups[key[:-1]] += 1
    require(all(count == 7 for count in forecast_groups.values()), "Incomplete seven-day forecast group")
    for row in data["metric_comparison.json"]:
        _strict(row, METRIC_FIELDS)
        require(row["run_id"] == manifest["run_id"] and row["dataset_id"] == manifest["dataset_id"] and row["task_scope"] in FORECAST_PATHS, "Metric identity mismatch")
        require(row["stage"] in {"validation", "test"} and row["metric_name"] in {"MAE", "RMSE", "bias", "WAPE"}, "Invalid metric stage/name")
        require(all(type(row[k]) is int and row[k] > 0 for k in ("rows", "groups", "folds")), "Invalid metric sample counts")
        require(row["value"] is None and row["metric_name"] == "WAPE" or type(row["value"]) in {int, float} and math.isfinite(row["value"]), "Invalid metric value")
        require(row["metric_name"] == "bias" or row["value"] is None or row["value"] >= 0, "Invalid negative error metric")
        require(date.fromisoformat(row["window_start"]) <= date.fromisoformat(row["window_end"]) <= issue, "Invalid metric window")
    ranks = set()
    for row in data["insights/customer_recommendations.json"]:
        _strict(row, ("customer_id", "store_id", "product_id", "variant_id", "rank", "reason_codes", "availability_status", "source"))
        require((row["customer_id"],) in customers and (row["store_id"], row["product_id"], row["variant_id"]) in offering_keys, "Unknown recommendation reference")
        require(row["source"] == "rule_based_synthetic_preferences" and isinstance(row["reason_codes"], list) and row["reason_codes"], "Recommendation source/explanation missing")
        require(row["availability_status"] in {"unknown", "available", "stockout"} and type(row["rank"]) is int and row["rank"] > 0, "Invalid rank/availability")
        require((row["customer_id"], row["rank"]) not in ranks, "Duplicate recommendation rank")
        ranks.add((row["customer_id"], row["rank"]))
    metric_populations = {}
    metric_keys = set()
    for row in data["metric_comparison.json"]:
        population = row["task_scope"], row["stage"]
        value = row["rows"], row["groups"], row["folds"], row["scored_key_sha256"]
        require(population not in metric_populations or metric_populations[population] == value, "Metric comparison populations differ")
        metric_populations[population] = value
        key = population+tuple(row[k] for k in ("method", "ablation", "metric_name"))
        require(key not in metric_keys, "Duplicate metric record")
        metric_keys.add(key)
    for row in data["backtest_chart_points.json"]:
        _strict(row, ("task_scope", "stage", "method", "ablation", "issue_time", "forecast_date", "horizon_day", "actual_units_sum", "predicted_units_sum", "MAE", "rows", "groups", "run_id"))
        require(row["run_id"] == manifest["run_id"] and row["task_scope"] in FORECAST_PATHS and row["stage"] in {"validation", "test"}, "Backtest identity mismatch")
        require(all(type(row[k]) in {int, float} and math.isfinite(row[k]) and row[k] >= 0 for k in ("actual_units_sum", "predicted_units_sum", "MAE")), "Invalid backtest values")
        require(date.fromisoformat(row["forecast_date"]) == _time(row["issue_time"]).astimezone(timezone(timedelta(hours=8))).date()+timedelta(days=row["horizon_day"]) and 1 <= row["horizon_day"] <= 7, "Backtest horizon mismatch")
    for row in data["insights/geographic_trends.json"]:
        _strict(row, ("area_id", "category_id", "geography_basis", "as_of", "recent_units", "prior_units", "change_pct", "observed_days_7", "expected_days", "participating_stores", "status"))
        require((row["area_id"],) in areas and (row["category_id"],) in categories and row["geography_basis"] == "store_origin", "Invalid geographic aggregate")
        require(0 <= row["observed_days_7"] <= row["expected_days"] == 7 and row["participating_stores"] > 0, "Invalid geographic coverage")
    if "history/observations.json" in data:
        keys = set()
        for row in data["history/observations.json"]:
            _strict(row, ("task_scope", "store_id", "area_id", "category_id", "product_id", "variant_id", "date", "actual_units", "observation_status", "unit_label", "cohort_id", "expected_members", "observed_members"))
            scope = row["task_scope"]
            require(scope in FORECAST_PATHS and (row["area_id"],) in areas and (row["category_id"],) in categories and date.fromisoformat(row["date"]) <= issue, "Invalid historical aggregate")
            require(scope == "area_category" or (row["store_id"],) in stores, "Unknown historical store")
            require(scope != "store_product" or (row["product_id"], row["variant_id"]) in products, "Unknown historical product")
            numerical = row["observation_status"] in OBSERVED
            require(type(row["actual_units"]) in {int, float} and math.isfinite(row["actual_units"]) and row["actual_units"] >= 0 if numerical else row["actual_units"] is None, "Invalid historical observation/status")
            require(0 <= row["observed_members"] <= row["expected_members"] and row["expected_members"] > 0, "Invalid historical coverage")
            key = scope, *(row[c] for c in SCOPE_KEYS[scope]), row["date"]
            require(key not in keys, "Duplicate historical key")
            keys.add(key)
    seasons = data["insights/seasonal_trends.json"]
    _strict(seasons, ("historical_sales", "limitations", "training_calendar_coverage"))
    for row in seasons["historical_sales"]:
        _strict(row, ("category_id", "event_type", "task_scope", "geography_basis", "rows", "observed_rows", "dates", "mean_units", "total_units", "interpretation"))
        require((row["category_id"],) in categories and row["task_scope"] == "area_category" and row["geography_basis"] == "store_origin", "Invalid seasonal aggregate scope")
        require(0 <= row["observed_rows"] <= row["rows"] and 0 < row["dates"] <= row["rows"], "Invalid seasonal counts")
        require(all(v is None or type(v) in {int, float} and math.isfinite(v) and v >= 0 for v in (row["mean_units"], row["total_units"])), "Invalid seasonal values")
    for row in data.get("insights/seasonal_calendar.json", []):
        _strict(row, ("event_id", "event_name", "event_type", "date_start", "date_end", "geographic_scope", "scope_id", "known_at", "is_active"))
        require(date.fromisoformat(row["date_start"]) <= date.fromisoformat(row["date_end"]), "Invalid calendar period")
        require(_time(row["known_at"]).date() <= issue and row["geographic_scope"] in {"global", "area", "store"}, "Invalid calendar knowledge/scope")
        require(row["geographic_scope"] != "area" or (row["scope_id"],) in areas, "Unknown calendar area")
        require(row["geographic_scope"] != "store" or (row["scope_id"],) in stores, "Unknown calendar store")
    if manifest["schema_version"] == "2.0.0":
        from .store_validation import validate_store_reporting
        validate_store_reporting(data, manifest, stores, products, categories, areas, summary)
    # Reject raw histories/PII fields even when injected into otherwise permitted files.
    forbidden = {"transaction_id", "transaction_item_id", "customer_id_hash", "event_datetime", "raw_json", "email", "phone", "address", "street_address", "password"}
    def privacy(value):
        if isinstance(value, dict):
            require(not forbidden.intersection(value), "Private fields in website payload")
            for item in value.values():
                privacy(item)
        elif isinstance(value, list):
            for item in value:
                privacy(item)
        elif isinstance(value, str):
            require(not re.search(r"<\s*[a-zA-Z!/]|javascript:|data:text/html", value, re.I), "Executable/HTML content in website JSON")
    for value in data.values():
        privacy(value)
    return dict(manifest=manifest, data=data)


def validate_website_bundle(source):
    from .archive import ExportValidationError
    try:
        return _validate_website_bundle(source)
    except ExportValidationError:
        raise
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise ExportValidationError(f"Invalid website records: {error}") from error
