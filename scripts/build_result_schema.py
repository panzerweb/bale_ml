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

if __name__ == "__main__":
    destination = Path(__file__).resolve().parents[1]/"docs/schemas/website-results-v1.schema.json"
    destination.write_text(json.dumps(build(), indent=2)+"\n", encoding="utf-8")
