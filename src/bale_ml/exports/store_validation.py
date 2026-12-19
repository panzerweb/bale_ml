"""Cross-file SO reporting invariants, shared by public export and readback."""
from collections import defaultdict
from datetime import date, timedelta
import math

from bale_ml.panels.daily import OBSERVED
from bale_ml.insights import seasonal_history
from bale_ml.geography import ATTRIBUTION, SOURCE, SHA256
from .archive import require

DAILY_FIELDS = {"store_id", "task_scope", "category_id", "product_id", "variant_id", "date", "recorded_units", "observation_status", "unit_label"}
BUYER_FIELDS = {"store_id", "task_scope", "category_id", "product_id", "variant_id", "date", "recorded_units", "buyer_area_id", "completed_orders"}
CONTEXT_FIELDS = {"task_scope", "store_id", "area_id", "category_id", "product_id", "variant_id", "forecast_date", "seasonal_features_used", "event_ids"}
STATES = {"observed", "observed_zero", "quarantined_source", "not_started", "ended", "missing_report", "closed", "operating_unknown", "stockout", "partial_report", "unknown_report", "availability_unknown", "not_offered", "offering_unknown"}


def validate_store_reporting(data, manifest, stores, products, categories, areas, summary):
    def strict(row, fields):
        require(isinstance(row, dict) and set(row) == fields, "Invalid store reporting fields")
    def number(value):
        require(type(value) in {int, float} and math.isfinite(value) and value >= 0, "Invalid recorded quantity")
    def identity(row, allow_all=False):
        require((row["store_id"],) in stores, "Unknown reporting store")
        scope = row["task_scope"]
        require(scope in ({"all", "store_product", "store_category"} if allow_all else {"store_product", "store_category"}), "Invalid reporting scope")
        if scope == "all":
            require(all(row[k] is None for k in ("category_id", "product_id", "variant_id")), "All-store scope carries item identity")
        else:
            require((row["category_id"],) in categories, "Unknown reporting category")
            if scope == "store_product":
                p = products.get((row["product_id"], row["variant_id"]))
                require(p and p["category_id"] == row["category_id"], "Mismatched reporting product")
                if "unit_label" in row:
                    require(p["unit_label"] == row["unit_label"], "Mismatched reporting unit")
            else:
                require(row["product_id"] is None and row["variant_id"] is None, "Category reporting carries product identity")
                if "unit_label" in row:
                    require(row["unit_label"] == "sellable_item_units", "Invalid category unit")
        day = date.fromisoformat(row["date"])
        require(summary["source_start_date"] <= str(day) <= summary["source_end_date"], "Reporting date outside source")
        number(row["recorded_units"])
    def unique(rows, fields):
        keys = [tuple(r[k] for k in fields) for r in rows]
        require(len(keys) == len(set(keys)), "Duplicate store reporting identity")
    history = data["insights/store_history.json"]
    strict(history, {"source_start_date", "source_end_date", "daily_sales", "seasonal_sales", "selection_policy", "limitations"})
    require(history["source_start_date"] == summary["source_start_date"] and history["source_end_date"] == summary["source_end_date"], "Reporting period mismatch")
    require(history["selection_policy"] == "trained_models_validation_MAE" and isinstance(history["limitations"], list), "Invalid reporting policy")
    daily = history["daily_sales"]
    unique(daily, ("store_id", "task_scope", "category_id", "product_id", "variant_id", "date"))
    totals = defaultdict(lambda: [0., 0.])
    groups = defaultdict(list)
    for row in daily:
        strict(row, DAILY_FIELDS)
        identity(row)
        require(row["observation_status"] in STATES, "Invalid reporting observation status")
        require(row["observation_status"] != "observed_zero" or row["recorded_units"] == 0, "Observed zero has recorded sales")
        totals[row["store_id"], row["category_id"], row["date"]][row["task_scope"] == "store_product"] += row["recorded_units"]
        groups[row["store_id"], row["task_scope"], row["category_id"], row["product_id"], row["variant_id"]].append(row["date"])
    require(all(math.isclose(a, b, abs_tol=1e-8) for a, b in totals.values()), "Historical category/product recorded totals differ")
    expected = (date.fromisoformat(history["source_end_date"])-date.fromisoformat(history["source_start_date"])).days+1
    require(all(len(days) == expected for days in groups.values()), "Truncated daily reporting series")
    expected_seasons = seasonal_history(daily, data.get("insights/seasonal_calendar.json", []),
        [dict(store_id=s["store_id"], store_area_id=s["area_id"]) for s in stores.values()])
    require(history["seasonal_sales"] == expected_seasons, "Seasonal summaries differ from daily recorded history")
    buyer = data["insights/buyer_sales.json"]
    unique(buyer, ("store_id", "date", "task_scope", "category_id", "product_id", "variant_id", "buyer_area_id"))
    buyer_totals = defaultdict(lambda: [0., 0., 0.])
    recorded = defaultdict(float)
    for row in buyer:
        strict(row, BUYER_FIELDS)
        identity(row, True)
        require(row["buyer_area_id"] is None or (row["buyer_area_id"],) in areas, "Unknown buyer area")
        require(type(row["completed_orders"]) is int and row["completed_orders"] > 0 and row["recorded_units"] > 0, "Invalid distinct completed-order count")
        buyer_totals[row["store_id"], row["date"], row["buyer_area_id"]][{"all": 0, "store_category": 1, "store_product": 2}[row["task_scope"]]] += row["recorded_units"]
        if row["task_scope"] != "all":
            recorded[row["store_id"], row["date"], row["task_scope"], row["category_id"], row["product_id"], row["variant_id"]] += row["recorded_units"]
    require(all(math.isclose(a, b, abs_tol=1e-8) and math.isclose(b, c, abs_tol=1e-8) for a, b, c in buyer_totals.values()), "Buyer geographic scopes do not reconcile")
    for row in daily:
        key = row["store_id"], row["date"], row["task_scope"], row["category_id"], row["product_id"], row["variant_id"]
        require(math.isclose(recorded.pop(key, 0), row["recorded_units"], abs_tol=1e-8), "Known/unknown buyer sales differ from recorded history")
    require(not recorded, "Buyer sales lack historical series")
    forecast_data = data["insights/forecast_context.json"]
    strict(forecast_data, {"daily_context", "rankings"})
    context = forecast_data["daily_context"]
    unique(context, ("task_scope", "store_id", "area_id", "category_id", "product_id", "variant_id", "forecast_date"))
    forecasts = [r for p in ("forecasts/area_categories.json", "forecasts/store_categories.json", "forecasts/store_products.json") for r in data[p]]
    require(len(context) == len(forecasts), "Incomplete forecast calendar context")
    ctx = {tuple(r[k] for k in ("task_scope", "store_id", "area_id", "category_id", "product_id", "variant_id", "forecast_date")): r for r in context}
    for r in forecasts:
        row = ctx.get(tuple(r[k] for k in ("task_scope", "store_id", "area_id", "category_id", "product_id", "variant_id", "forecast_date")))
        require(row is not None, "Missing forecast context")
        strict(row, CONTEXT_FIELDS)
        choice = summary["selected_models"][r["task_scope"]]
        require(choice["method"] in {"lightgbm", "xgboost", "random_forest"} and r["method"] == choice["method"] and r["ablation"] == choice["ablation"], "V2 publication requires selected trained model")
        require(type(row["seasonal_features_used"]) is bool and row["seasonal_features_used"] == (choice["ablation"] in {"A1", "A2", "A3"}), "Seasonal feature-use mismatch")
        expected_events = [e["event_id"] for e in data["insights/seasonal_calendar.json"] if e["is_active"] == "true" and e["date_start"] <= r["forecast_date"] <= e["date_end"] and (e["geographic_scope"] == "global" or e["geographic_scope"] == "store" and e["scope_id"] == r["store_id"] or e["geographic_scope"] == "area" and e["scope_id"] == r["area_id"])]
        require(row["event_ids"] == expected_events, "Forecast event membership mismatch")
    for scope, choice in summary["selected_models"].items():
        eligible = [r for r in data["metric_comparison.json"] if r["task_scope"] == scope and r["stage"] == "validation" and r["metric_name"] == "MAE" and r["method"] in {"lightgbm", "xgboost", "random_forest"}]
        require(eligible and choice["validation_MAE"] == min(r["value"] for r in eligible), "Published ML selection is not best validation candidate")
    forecast_groups = defaultdict(list)
    for row in forecasts:
        if row["task_scope"] != "area_category":
            forecast_groups[tuple(row[k] for k in ("store_id", "task_scope", "category_id", "product_id", "variant_id"))].append(row)
    rankings = forecast_data["rankings"]
    unique(rankings, ("store_id", "task_scope", "category_id", "product_id", "variant_id"))
    require(len(rankings) == len(forecast_groups), "Incomplete forecast rankings")
    ranked = defaultdict(list)
    for row in rankings:
        strict(row, {"store_id", "task_scope", "category_id", "product_id", "variant_id", "unit_label", "published_days", "seven_day_units", "rank"})
        items = forecast_groups.get(tuple(row[k] for k in ("store_id", "task_scope", "category_id", "product_id", "variant_id")), [])
        require(items and row["unit_label"] == items[0]["unit_label"], "Unknown ranking item/unit")
        count = sum(r["forecast_status"] == "publishable" for r in items)
        require(row["published_days"] == count, "Ranking publication count mismatch")
        if count == 7:
            require(row["seven_day_units"] is not None and math.isclose(row["seven_day_units"], sum(r["predicted_units"] for r in items), abs_tol=1e-8), "Ranking seven-day total mismatch")
            ranked[row["store_id"], row["task_scope"]].append(row)
        else:
            require(row["seven_day_units"] is None and row["rank"] is None, "Withheld ranking must remain unavailable")
    for rows in ranked.values():
        for rank, row in enumerate(sorted(rows, key=lambda r: (-r["seven_day_units"], r["category_id"], r["variant_id"] or "")), 1):
            require(row["rank"] == rank, "Ranking order mismatch")
    geometry = data["geographic/buyer_areas.geojson"]
    strict(geometry, {"type", "source_url", "source_sha256", "attribution", "crs_name", "features"})
    require(geometry["type"] == "FeatureCollection" and geometry["source_url"] == SOURCE and geometry["source_sha256"] == SHA256 and geometry["attribution"] == ATTRIBUTION and geometry["crs_name"] == "EPSG:4326", "Unverified boundary provenance")
    from bale_ml.geography import buyer_boundaries
    canonical = buyer_boundaries([])["features"]
    require(len(geometry["features"]) == len(canonical), "Missing boundary shapes")
    mapped = set()
    for feature, original in zip(geometry["features"], canonical):
        strict(feature, {"type", "properties", "geometry"})
        strict(feature["properties"], {"psgc_code", "barangay", "area_id"})
        p = feature["properties"]
        require(feature["type"] == "Feature" and feature["geometry"] == original["geometry"] and all(p[k] == original["properties"][k] for k in ("psgc_code", "barangay")), "Boundary geometry/source mismatch")
        if p["area_id"] is not None:
            require((p["area_id"],) in areas and p["area_id"] not in mapped and areas[(p["area_id"],)].get("psgc_code") == p["psgc_code"], "Invalid boundary area mapping")
            mapped.add(p["area_id"])
