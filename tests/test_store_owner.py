"""Independent ledgers check reported sales, geographic counts and seasonal math."""
from copy import deepcopy
from datetime import date
import json
from pathlib import Path

import pytest

from bale_ml.insights import store_owner_insights, summarize_history
from bale_ml.geography import buyer_boundaries
from bale_ml.evaluation.metrics import select_validation
from bale_ml.forecasting.models import TREE_METHODS
from test_preparation import ledger, prepare


def test_recorded_sales_survive_censoring_without_changing_training_targets():
    bundle, issue = ledger(days=3)
    bundle.tables["coverage.csv"][0]["reporting_status"] = "partial"
    bundle.tables["coverage.csv"][1]["availability_status"] = "stockout"
    prepared = prepare(bundle, issue)
    assert prepared.panels["store_product"].units.isna().sum() == 2
    insights = store_owner_insights(prepared)
    product = [r for r in insights["daily_sales"] if r["task_scope"] == "store_product"]
    assert [r["recorded_units"] for r in product] == [1, 2, 3]
    rank = summarize_history(product, "2024-01-01", "2024-01-03")[0]
    assert rank["recorded_units"] == 6 and rank["complete_days"] == 1 and not rank["period_complete"]
    assert "stockout" in rank["limitation_codes"]


def test_event_occurrences_overlap_and_growth_requires_comparable_complete_periods():
    bundle, issue = ledger(start=date(2024, 12, 1), days=396)
    bundle.tables["seasonal_events.csv"] = [dict(event_id=f"{kind}_{year}", event_name=name, event_type=kind,
        date_start=f"{year}-12-01", date_end=f"{year}-12-31", known_at="2020-01-01T00:00:00+08:00", geographic_scope="global", scope_id="", is_active="true", recurrence_rule="resolved_annual")
        for year in (2024, 2025) for kind, name in (("christmas", "Christmas Shopping"), ("ber_months", "Ber Months"))]
    insights = store_owner_insights(prepare(bundle, issue))
    rows = [r for r in insights["seasonal_sales"] if r["task_scope"] == "store_product"]
    first = next(r for r in rows if r["event_id"] == "christmas_2024")
    second = next(r for r in rows if r["event_id"] == "christmas_2025")
    assert first["recorded_units"] == sum(range(1, 32))
    assert second["recorded_units"] == sum(range(366, 397))
    assert second["growth_pct"] == pytest.approx(100*(second["recorded_units"]-first["recorded_units"])/first["recorded_units"])
    assert next(r for r in rows if r["event_id"] == "ber_months_2025")["recorded_units"] == second["recorded_units"]
    bundle.tables["coverage.csv"][-1]["reporting_status"] = "partial"
    changed = store_owner_insights(prepare(bundle, issue))
    assert all(r["growth_pct"] is None for r in changed["seasonal_sales"] if r["year"] == 2025)


def test_multiline_order_counts_are_distinct_and_missing_delivery_is_unknown():
    bundle, issue = ledger(days=2)
    original = bundle.tables["transactions.csv"][0]
    extra = dict(original, transaction_item_id="extra", quantity="2")
    bundle.tables["transactions.csv"].append(extra)
    bundle.tables["order_buyer_areas.csv"] = [dict(transaction_id="T0", store_id=original["store_id"], buyer_area_id=bundle.tables["areas.csv"][0]["area_id"], known_at=original["known_at"])]
    insights = store_owner_insights(prepare(bundle, issue))
    all_rows = [r for r in insights["buyer_sales"] if r["task_scope"] == "all"]
    assert sum(r["completed_orders"] for r in all_rows) == 2
    assert sum(r["recorded_units"] for r in all_rows) == 5
    assert next(r for r in all_rows if r["buyer_area_id"] is not None)["completed_orders"] == 1
    assert next(r for r in all_rows if r["buyer_area_id"] is None)["recorded_units"] == 2
    # Delivery information arriving after issuance cannot be retrospectively used.
    bundle.tables["order_buyer_areas.csv"][0]["known_at"] = "2024-01-03T00:00:00+08:00"
    assert all(r["buyer_area_id"] is None for r in store_owner_insights(prepare(bundle, issue))["buyer_sales"])


def test_geographic_profile_has_delivery_evidence_without_personal_telemetry(tmp_path):
    from bale_ml.synthetic import GenerationConfig, generate_bundle
    from bale_ml.ingestion.input_bundle import validate_input_bundle
    path = tmp_path/"geographic.zip"
    generate_bundle(GenerationConfig(profile="geographic_patterns"), path)
    bundle = validate_input_bundle(path)
    assert bundle.tables["order_buyer_areas.csv"]
    assert not bundle.tables.get("user_events.csv")


def test_map_uses_pinned_public_shapes_and_psgc_not_label_guessing():
    geometry = buyer_boundaries([dict(area_id="a", psgc_code="1102315009", barangay="Arbitrary source label")])
    assert len(geometry["features"]) == 40
    gredu = next(f for f in geometry["features"] if f["properties"]["area_id"] == "a")
    assert gredu["properties"]["psgc_code"] == "1102315009"
    assert gredu["geometry"]["type"] in {"Polygon", "MultiPolygon"}
    assert "NAMRIA" in geometry["attribution"]


def test_best_trained_model_policy_can_publish_model_even_when_baseline_is_better():
    import pandas as pd
    table = pd.DataFrame([dict(task_scope="store_product", stage="validation", method=m, ablation="A0", MAE=error, scored_key_sha256="same") for m, error in (("repeat_last_week", 1), ("lightgbm", 3), ("xgboost", 2), ("random_forest", 4))])
    assert select_validation(table)["store_product"]["method"] == "repeat_last_week"
    assert select_validation(table.loc[table.method.isin(TREE_METHODS)])["store_product"]["method"] == "xgboost"


def test_v1_fixture_still_loads():
    from bale_ml.exports import validate_website_bundle
    assert validate_website_bundle(Path("fixtures/exports/website_demo_bundle.zip"))["manifest"]["schema_version"] == "1.0.0"


@pytest.mark.parametrize("path,change", [
    ("insights/store_history.json", lambda v: v["daily_sales"][0].update(recorded_units=-1)),
    ("insights/store_history.json", lambda v: v["seasonal_sales"][0].update(recorded_units=999999)),
    ("insights/buyer_sales.json", lambda v: v[0].update(buyer_area_id="unknown_id")),
    ("insights/forecast_context.json", lambda v: v["rankings"][0].update(seven_day_units=999999)),
    ("insights/forecast_context.json", lambda v: v["daily_context"][0].update(event_ids=["unknown_event"])),
])
def test_v2_rejects_corrupt_reporting_with_recomputed_hashes(path, change):
    from bale_ml.exports import validate_website_bundle
    from bale_ml.exports.archive import zip_bytes, json_bytes, ExportValidationError
    checked = validate_website_bundle("fixtures/exports/store_intelligence_bundle.zip")
    changed = deepcopy(checked["data"])
    change(changed[path])
    payload = zip_bytes({p: json_bytes(v) for p, v in changed.items()}, checked["manifest"])
    with pytest.raises(ExportValidationError):
        validate_website_bundle(payload)


def test_reused_order_identity_with_different_dates_is_quarantined():
    bundle, issue = ledger(days=2)
    bundle.tables["transactions.csv"][1]["transaction_id"] = "T0"
    prepared = prepare(bundle, issue)
    assert prepared.snapshot.transactions.empty
    assert any("inconsistent_order_completion_dates" in str(r) for r in prepared.snapshot.quarantine.to_dict("records"))


def test_changed_category_assortment_prevents_misleading_yearly_growth():
    bundle, issue = ledger(start=date(2024, 12, 1), days=396)
    bundle.tables["seasonal_events.csv"] = [dict(event_id=f"christmas_{year}", event_name="Christmas Shopping", event_type="christmas", date_start=f"{year}-12-01", date_end=f"{year}-12-31", known_at="2020-01-01T00:00:00+08:00", geographic_scope="global", scope_id="", is_active="true", recurrence_rule="resolved_annual") for year in (2024, 2025)]
    product = dict(bundle.tables["products.csv"][0], product_id="NEW_PRODUCT", variant_id="NEW_VARIANT")
    bundle.tables["products.csv"].append(product)
    bundle.tables["product_offerings.csv"].append(dict(bundle.tables["product_offerings.csv"][0], product_id=product["product_id"], variant_id=product["variant_id"], effective_from="2025-01-01"))
    rows = store_owner_insights(prepare(bundle, issue))["seasonal_sales"]
    category = next(r for r in rows if r["year"] == 2025 and r["task_scope"] == "store_category")
    assert category["period_complete"] and category["growth_pct"] is None
    assert "changed_assortment" in category["limitation_codes"]


def test_v2_json_schema_matches_all_reporting_payloads():
    jsonschema = pytest.importorskip("jsonschema")
    from bale_ml.exports import validate_website_bundle
    schema = json.loads(Path("docs/schemas/website-results-v2.schema.json").read_text(encoding="utf-8"))
    checked = validate_website_bundle("fixtures/exports/store_intelligence_bundle.zip")
    jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(checked["manifest"])
    for path, definition in (("insights/store_history.json", "store_history"), ("insights/forecast_context.json", "forecast_insights"), ("insights/buyer_sales.json", "buyer_sales"), ("geographic/buyer_areas.geojson", "boundaries")):
        jsonschema.Draft202012Validator(schema["$defs"][definition], format_checker=jsonschema.FormatChecker()).validate(checked["data"][path])
