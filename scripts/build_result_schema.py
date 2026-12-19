"""Emit the public JSON Schema record contract; semantic/FK checks stay in validators."""
import json
from pathlib import Path
from bale_ml.exports.website import FORECAST_FIELDS, METRIC_FIELDS

def build():
    identity = {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9_.:-]{0,99}$"}
    text = {"type": "string", "minLength": 1}
    day = {"type": "string", "format": "date"}
    instant = {"type": "string", "format": "date-time"}
    scope = {"enum": ["area_category", "store_category", "store_product"]}
    fp = {field: text for field in FORECAST_FIELDS}
    for field in ("run_id", "area_id", "category_id"):
        fp[field] = identity
    for field in ("store_id", "product_id", "variant_id"):
        fp[field] = {"anyOf": [identity, {"type": "null"}]}
    fp.update(task_scope=scope, forecast_issue_time=instant, forecast_date=day,
        horizon_day={"type": "integer", "minimum": 1, "maximum": 7},
        predicted_units={"type": ["number", "null"], "minimum": 0},
        forecast_status={"enum": ["publishable", "withheld"]}, limitation_codes={"type": "array", "items": text})
    forecast = dict(type="object", additionalProperties=False, required=list(FORECAST_FIELDS), properties=fp,
        allOf=[{"if": {"properties": {"forecast_status": {"const": "publishable"}}},
            "then": {"properties": {"predicted_units": {"type": "number", "minimum": 0}}},
            "else": {"properties": {"predicted_units": {"type": "null"}, "limitation_codes": {"minItems": 1}}}}])
    mp = {field: text for field in METRIC_FIELDS}
    mp.update(run_id=identity, dataset_id=identity, task_scope=scope, stage={"enum": ["validation", "test"]},
        metric_name={"enum": ["MAE", "RMSE", "bias", "WAPE"]}, value={"type": ["number", "null"]},
        scored_key_sha256={"type": "string", "pattern": "^[a-f0-9]{64}$"}, window_start=day, window_end=day)
    for name in ("rows", "groups", "folds"):
        mp[name] = {"type": "integer", "minimum": 1}
    metric = dict(type="object", additionalProperties=False, required=list(METRIC_FIELDS), properties=mp)
    props = dict(schema_version={"const": "1.0.0"}, bundle_type={"const": "bale_ml_website_results"},
        run_id=identity, dataset_id=identity, data_kind={"const": "synthetic"},
        export_visibility={"const": "synthetic_demo_only"}, notice=text, generated_at_utc=instant,
        timezone={"const": "Asia/Manila"}, forecast_target=text, forecast_issue_date=day,
        horizon_days={"const": 7}, geography_basis={"const": "store_origin"},
        source_revision={"type": ["string", "null"]}, source_working_tree_dirty={"type": ["boolean", "null"]},
        package_code_sha256={"type": ["string", "null"], "pattern": "^[a-f0-9]{64}$"}, feature_version=text,
        files={"type": "array", "items": {"type": "object", "additionalProperties": False,
            "required": ["path", "sha256", "size_bytes"], "properties": {"path": text,
                "sha256": {"type": "string", "pattern": "^[a-f0-9]{64}$"}, "size_bytes": {"type": "integer", "minimum": 0}}}})
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "urn:bale-ml:website-results:1.0.0",
        "title": "Synthetic website result manifest; forecast and metric record definitions",
        "description": "Archive membership/checksums, FKs, shared populations, privacy and date arithmetic additionally require the Python/TypeScript validators.",
        "type": "object", "additionalProperties": False, "properties": props, "required": list(props),
        "$defs": {"forecast": forecast, "metric": metric}}

def build_v2():
    schema = build()
    schema["$id"] = "urn:bale-ml:website-results:2.0.0"
    schema["title"] = "Synthetic website results v2; store-owner reporting records"
    schema["properties"]["schema_version"] = {"const": "2.0.0"}
    identity = {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9_.:-]{0,99}$"}
    nullable_id = {"anyOf": [identity, {"type": "null"}]}
    number = {"type": "number", "minimum": 0}
    count = {"type": "integer", "minimum": 0}
    text = {"type": "string"}
    day = {"type": "string", "format": "date"}
    strings = {"type": "array", "items": text}
    def obj(properties):
        return dict(type="object", additionalProperties=False, required=list(properties), properties=properties)
    def array(record):
        return dict(type="array", items=record)
    item = dict(store_id=identity, task_scope={"enum": ["store_product", "store_category"]}, category_id=identity, product_id=nullable_id, variant_id=nullable_id)
    from bale_ml.exports.store_validation import STATES
    daily = obj(item | dict(date=day, recorded_units=number, observation_status={"enum": sorted(STATES)}, unit_label=text))
    seasonal = obj(item | dict(recorded_units=number, unit_label=text, period_start=day, period_end=day,
        expected_days={"type": "integer", "minimum": 1}, available_days=count, complete_days=count,
        period_complete={"type": "boolean"}, limitation_codes=strings, event_id=identity, event_type=text,
        event_name=text, year={"type": "integer"}, growth_pct={"type": ["number", "null"]}, comparison_event_id=nullable_id))
    buyer = obj(item | dict(task_scope={"enum": ["all", "store_product", "store_category"]}, category_id=nullable_id,
        date=day, recorded_units={"type": "number", "exclusiveMinimum": 0}, buyer_area_id=nullable_id,
        completed_orders={"type": "integer", "minimum": 1}))
    context = obj(item | dict(task_scope={"enum": ["area_category", "store_product", "store_category"]}, store_id=nullable_id,
        area_id=identity, forecast_date=day, seasonal_features_used={"type": "boolean"}, event_ids=array(identity)))
    ranking = obj(item | dict(seven_day_units={"type": ["number", "null"], "minimum": 0}, unit_label=text,
        published_days={"type": "integer", "minimum": 0, "maximum": 7}, rank={"type": ["integer", "null"], "minimum": 1}))
    schema["$defs"].update(daily_sale=daily, seasonal_sale=seasonal, buyer_sale=buyer, forecast_context=context, forecast_ranking=ranking,
        store_history=obj(dict(source_start_date=day, source_end_date=day, daily_sales=array(daily), seasonal_sales=array(seasonal),
            selection_policy={"const": "trained_models_validation_MAE"}, limitations=strings)),
        forecast_insights=obj(dict(daily_context=array(context), rankings=array(ranking))))
    point = dict(type="array", prefixItems=[{"type": "number", "minimum": 120, "maximum": 130}, {"type": "number", "minimum": 4, "maximum": 22}], items=False, minItems=2, maxItems=2)
    ring = array(point) | {"minItems": 4}
    polygon = array(ring) | {"minItems": 1}
    geometry = {"oneOf": [obj(dict(type={"const": "Polygon"}, coordinates=polygon)), obj(dict(type={"const": "MultiPolygon"}, coordinates=array(polygon) | {"minItems": 1}))]}
    from bale_ml.geography import SOURCE, SHA256, ATTRIBUTION
    schema["$defs"]["buyer_sales"] = array(buyer)
    schema["$defs"]["boundaries"] = obj(dict(type={"const": "FeatureCollection"}, source_url={"const": SOURCE}, source_sha256={"const": SHA256},
        attribution={"const": ATTRIBUTION}, crs_name={"const": "EPSG:4326"}, features=array(obj(dict(type={"const": "Feature"},
            properties=obj(dict(psgc_code={"type": "string", "pattern": "^1102315[0-9]{3}$"}, barangay=text, area_id=nullable_id)), geometry=geometry))) | {"minItems": 40, "maxItems": 40}))
    return schema


if __name__ == "__main__":
    destination = Path(__file__).resolve().parents[1]/"docs/schemas/website-results-v1.schema.json"
    destination.write_text(json.dumps(build(), indent=2)+"\n", encoding="utf-8")
    destination.with_name("website-results-v2.schema.json").write_text(json.dumps(build_v2(), indent=2)+"\n", encoding="utf-8")
