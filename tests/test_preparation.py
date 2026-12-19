"""Independent small-ledger tests for true zeros, knowledge snapshots and features."""

from copy import deepcopy
from datetime import date, datetime, timedelta
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import zipfile

import pandas as pd
import pytest

from bale_ml.cleaning.snapshot import clean_snapshot
from bale_ml.contracts import ExperimentConfig
from bale_ml.features.engineering import feature_dictionary
from bale_ml.ingestion.input_bundle import InputBundle, validate_input_bundle
from bale_ml.pipeline import prepare_data, write_preparation


def ledger(start=date(2024, 1, 1), days=40):
    """One store/product, quantities 1..40; no random generator logic in expected values."""
    tables = {}
    for path in Path("fixtures/input_v2").glob("*.csv"):
        import csv
        tables[path.name] = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))
    product = tables["products.csv"][0]
    store = tables["stores.csv"][0]
    for name in ("products.csv", "stores.csv", "categories.csv", "areas.csv"):
        tables[name] = tables[name][:1]
    tables["product_offerings.csv"] = [dict(store_id=store["store_id"], product_id=product["product_id"], variant_id=product["variant_id"],
        effective_from=start.isoformat(), effective_until="", status="active", known_at="2020-01-01T00:00:00+08:00")]
    store["active_from"] = start.isoformat()
    tables["transactions.csv"], tables["coverage.csv"] = [], []
    for i in range(days):
        day = start+timedelta(days=i)
        tables["transactions.csv"].append(dict(transaction_datetime=f"{day}T12:00:00+08:00", known_at=f"{day}T19:00:00+08:00",
            transaction_id=f"T{i}", transaction_item_id=f"L{i}", transaction_status="completed", store_id=store["store_id"],
            city="Panabo City", barangay="Gredu", product_id=product["product_id"], variant_id=product["variant_id"],
            category_id=product["category_id"], quantity=str(i+1), unit_label=product["unit_label"], sales_channel="pos", currency="PHP", unit_price="65"))
        tables["coverage.csv"].append(dict(store_id=store["store_id"], category_id=product["category_id"], date=str(day),
            participation_status="active", reporting_status="complete", operating_status="open", availability_status="available",
            known_at=f"{day}T23:00:00+08:00", coverage_source="independent_test_ledger"))
    end = start+timedelta(days=days-1)
    manifest = dict(schema_version="bale-ml-input-v2", dataset_id="explicit_ledger", data_kind="synthetic",
        start_date=str(start), end_date=str(end), files={name: "unused_in_memory" for name in tables})
    return InputBundle(manifest, tables, None), datetime.fromisoformat(f"{end}T23:59:59+08:00")


def prepare(bundle, issue):
    return prepare_data(ExperimentConfig(issue_time=issue), bundle)


def first_units(result, scope="store_category"):
    return result.panels[scope].iloc[0]


def assert_same_values(left, right):
    for scope in left.panels:
        pd.testing.assert_frame_equal(left.panels[scope], right.panels[scope])
        pd.testing.assert_frame_equal(left.features[scope], right.features[scope])


def test_known_ledger_totals_lags_and_calendar_windows_are_exact():
    bundle, issue = ledger()
    result = prepare(bundle, issue)
    for scope, panel in result.panels.items():
        assert panel.units.sum() == sum(range(1, 41))
        assert panel.observation_status.eq("observed").all()
        assert len(result.features[scope]) == 7
    features = result.features["store_product"]
    assert features.sales_lag_1.eq(40).all()
    assert features.sales_lag_7.eq(34).all()
    assert features.sales_lag_14.eq(27).all()
    assert features.sales_roll_mean_7.eq(37).all()
    assert features.sales_roll_mean_28.eq(26.5).all()
    assert features.history_known_days_28.eq(28).all()
    assert features.behavior_available.eq(0).all()
    assert features.views_7d.isna().all()
    assert features.forecast_date.tolist() == [issue.date()+timedelta(days=n) for n in range(1, 8)]
    assert "actual_units" not in features and "units" not in features


def test_issue_before_history_returns_empty_typed_tables_without_invented_observations():
    bundle, _ = ledger()
    result = prepare(bundle, datetime.fromisoformat("2023-12-31T23:59:59+08:00"))
    for scope in result.panels:
        assert result.panels[scope].empty
        assert result.features[scope].empty
        assert "sales_lag_7" in result.features[scope]
    assert result.summary()["training_performed"] is False


def test_exact_duplicates_use_normalized_facts_and_do_not_double_sales():
    bundle, issue = ledger()
    duplicate = deepcopy(bundle.tables["transactions.csv"][0])
    duplicate.update(quantity="1.0", city=" City of Panabo ", barangay="Brgy. Gredu", transaction_status=" COMPLETED ", sales_channel="POS")
    bundle.tables["transactions.csv"].append(duplicate)
    result = prepare(bundle, issue)
    assert result.snapshot.audit["tables"]["transactions.csv"]["duplicate_rows_removed"] == 1
    assert result.snapshot.quarantine.empty
    assert first_units(result).units == 1


def test_conflicting_versions_quarantine_both_without_order_dependence():
    bundle, issue = ledger()
    bundle.tables["transactions.csv"].append({**bundle.tables["transactions.csv"][0], "quantity": "99"})
    left = prepare(bundle, issue)
    bundle.tables["transactions.csv"].reverse()
    right = prepare(bundle, issue)
    assert_same_values(left, right)
    assert len(left.snapshot.quarantine) == 2
    assert first_units(left).observation_status == "quarantined_source"
    assert pd.isna(first_units(left).units)


@pytest.mark.parametrize("quantity", ["0", "-1", "NaN", "inf", "nonsense"])
def test_bad_quantity_cannot_manufacture_a_zero(quantity):
    bundle, issue = ledger()
    bundle.tables["transactions.csv"][0]["quantity"] = quantity
    result = prepare(bundle, issue)
    assert result.snapshot.quarantine.reason.str.contains("invalid_quantity").any()
    assert pd.isna(first_units(result).units)


@pytest.mark.parametrize("field,value,reason", [("unit_label", "kg", "unit_mismatch"), ("category_id", "wrong", "category_mismatch"),
    ("product_id", "", "unknown_product_variant"), ("transaction_id", "", "empty_identity"),
    ("barangay", "Greduu", "geography_mismatch"), ("transaction_status", "refunded", "refund_requires_reconciliation"),
    ("transaction_status", "pending_review", "unsupported_status")])
def test_invalid_source_rows_are_audited_and_block_targets(field, value, reason):
    bundle, issue = ledger()
    bundle.tables["transactions.csv"][0][field] = value
    result = prepare(bundle, issue)
    assert result.snapshot.quarantine.reason.str.contains(reason).any()
    assert pd.isna(first_units(result).units)


def test_unknown_store_requires_global_refusal_instead_of_silent_under_count():
    bundle, issue = ledger()
    bundle.tables["transactions.csv"][0]["store_id"] = "unlocatable"
    result = prepare(bundle, issue)
    assert result.snapshot.audit["global_block"]
    assert all(panel.units.isna().all() for panel in result.panels.values())


def test_only_reviewed_city_scoped_aliases_are_allowed():
    bundle, issue = ledger()
    bundle.tables["transactions.csv"][0]["barangay"] = "Greduu"
    snapshot = clean_snapshot(bundle, issue, barangay_aliases={("Panabo City", "Greduu"): "Gredu"})
    assert snapshot.quarantine.empty
    assert len(snapshot.transactions) == 40


@pytest.mark.parametrize("status", ["cancelled", "canceled", "voided"])
def test_cancelled_or_voided_lines_are_excluded_once_not_subtracted(status):
    bundle, issue = ledger()
    bundle.tables["transactions.csv"][0]["transaction_status"] = status
    result = prepare(bundle, issue)
    assert len(result.snapshot.excluded) == 1
    assert result.snapshot.quarantine.empty
    assert first_units(result).units == 0
    assert first_units(result).observation_status == "observed_zero"


@pytest.mark.parametrize("changes,expected", [({"reporting_status": "partial"}, "partial_report"),
    ({"reporting_status": "unknown"}, "unknown_report"), ({"operating_status": "closed"}, "closed"),
    ({"operating_status": "unknown"}, "operating_unknown"), ({"availability_status": "stockout"}, "stockout"),
    ({"availability_status": "unknown"}, "availability_unknown"), ({"participation_status": "not_started"}, "not_started")])
def test_reporting_and_censoring_states_never_become_zero(changes, expected):
    bundle, issue = ledger()
    bundle.tables["transactions.csv"].pop(0)
    bundle.tables["coverage.csv"][0].update(changes)
    result = prepare(bundle, issue)
    assert first_units(result).observation_status == expected
    assert pd.isna(first_units(result).units)
    assert first_units(result, "area_category").observation_status == "incomplete_group"


def test_missing_report_with_known_sales_preserves_audit_subtotal_only():
    bundle, issue = ledger()
    bundle.tables["coverage.csv"].pop(0)
    result = prepare(bundle, issue)
    row = first_units(result)
    assert row.recorded_units == 1 and row.observation_status == "missing_report"
    assert pd.isna(row.units)


def test_complete_no_sale_is_the_only_zero_case():
    bundle, issue = ledger()
    bundle.tables["transactions.csv"].pop(0)
    result = prepare(bundle, issue)
    for scope in result.panels:
        assert first_units(result, scope).units == 0
        assert first_units(result, scope).observation_status == "observed_zero"


def test_not_offered_periods_are_not_zero_and_missing_offering_table_refuses_product_zeros():
    bundle, issue = ledger()
    bundle.tables["product_offerings.csv"][0]["effective_from"] = "2024-01-10"
    bundle.tables["transactions.csv"] = bundle.tables["transactions.csv"][9:]
    result = prepare(bundle, issue)
    assert first_units(result, "store_product").observation_status == "not_offered"
    assert pd.isna(first_units(result, "store_product").units)
    bundle.tables.pop("product_offerings.csv")
    bundle.manifest["files"].pop("product_offerings.csv")
    result = prepare(bundle, issue)
    assert result.panels["store_product"].observation_status.eq("offering_unknown").all()
    assert result.panels["store_product"].units.isna().all()
    assert first_units(result).units == 0  # Complete category reporting remains evidence.


def test_late_transactions_and_coverage_are_invisible_at_earlier_issue():
    bundle, issue = ledger()
    earlier = datetime.fromisoformat("2024-01-20T23:59:59+08:00")
    before = prepare(bundle, earlier)
    bundle.tables["transactions.csv"][0]["known_at"] = issue.isoformat()
    bundle.tables["coverage.csv"][1]["known_at"] = issue.isoformat()
    after = prepare(bundle, earlier)
    assert after.snapshot.audit["tables"]["transactions.csv"]["deferred_future_knowledge"] >= 1
    assert after.snapshot.transactions.date.min() > date(2024, 1, 1)
    assert pd.isna(after.panels["store_category"].iloc[1].units)
    # A complete reporting claim without the missing late sale is trusted as given;
    # a truthful producer must delay completeness too. This limitation is documented.
    assert after.panels["store_category"].iloc[0].units == 0


def test_future_changes_in_every_input_family_cannot_change_earlier_panels_or_features():
    bundle, issue = ledger()
    baseline = prepare(bundle, issue)
    future = "2024-03-01T00:00:00+08:00"
    bundle.tables["transactions.csv"].append({**bundle.tables["transactions.csv"][0], "known_at": future, "quantity": "99999"})
    bundle.tables["coverage.csv"].append({**bundle.tables["coverage.csv"][0], "known_at": future, "reporting_status": "partial"})
    bundle.tables["product_offerings.csv"].append({**bundle.tables["product_offerings.csv"][0], "known_at": future, "status": "inactive"})
    bundle.tables["stores.csv"].append({**bundle.tables["stores.csv"][0], "known_at": future, "store_area_id": "unknown"})
    bundle.tables["products.csv"].append({**bundle.tables["products.csv"][0], "known_at": future, "category_id": "unknown"})
    bundle.tables["seasonal_events.csv"].append({**bundle.tables["seasonal_events.csv"][0], "known_at": future, "event_type": "halloween"})
    bundle.tables["inventory_daily.csv"] = [dict(store_id="unknown", known_at=future)]
    bundle.tables["promotions.csv"] = [dict(known_at=future)]
    bundle.tables["user_events.csv"] = [dict(known_at=future)]
    bundle.tables["order_buyer_areas.csv"] = [dict(known_at=future)]
    assert_same_values(baseline, prepare(bundle, issue))


def test_later_conflict_only_blocks_after_it_becomes_known():
    bundle, issue = ledger()
    conflict = {**bundle.tables["transactions.csv"][0], "known_at": "2024-01-25T12:00:00+08:00", "quantity": "100"}
    bundle.tables["transactions.csv"].append(conflict)
    earlier = prepare(bundle, datetime.fromisoformat("2024-01-20T23:59:59+08:00"))
    later = prepare(bundle, issue)
    assert first_units(earlier).units == 1
    assert pd.isna(first_units(later).units)


def test_naive_timestamp_needs_explicit_source_timezone_and_partial_day_is_excluded():
    bundle, issue = ledger()
    bundle.tables["transactions.csv"][0]["known_at"] = "2024-01-01T19:00:00"
    assert clean_snapshot(bundle, issue).quarantine.reason.str.contains("invalid_known_at").any()
    assert clean_snapshot(bundle, issue, source_timezone="Asia/Manila").quarantine.empty
    result = prepare(bundle, issue.replace(hour=12))
    assert result.panels["store_category"].date.max() == issue.date()-timedelta(days=1)


def test_stockout_inventory_and_late_inventory_are_handled_as_of_issue():
    bundle, issue = ledger()
    original = prepare(bundle, issue)
    first = bundle.tables["transactions.csv"][0]
    inventory = dict(store_id=first["store_id"], product_id=first["product_id"], variant_id=first["variant_id"],
        date="2024-01-01", availability_status="stockout", stock_units="0", known_at="2024-03-01T00:00:00+08:00")
    bundle.tables["inventory_daily.csv"] = [inventory]
    assert_same_values(original, prepare(bundle, issue))
    inventory["known_at"] = "2024-01-01T07:00:00+08:00"
    current = prepare(bundle, issue)
    assert first_units(current).observation_status == "stockout"
    assert first_units(current).recorded_units == 1
    assert pd.isna(first_units(current, "store_product").units)


def test_conflicting_inventory_blocks_its_category_day_without_global_refusal():
    bundle, issue = ledger()
    first = bundle.tables["transactions.csv"][0]
    inventory = dict(store_id=first["store_id"], product_id=first["product_id"], variant_id=first["variant_id"],
        date="2024-01-01", availability_status="stockout", stock_units="0", known_at="2024-01-01T07:00:00+08:00")
    bundle.tables["inventory_daily.csv"] = [inventory, {**inventory, "stock_units": "5", "availability_status": "available"}]
    result = prepare(bundle, issue)
    assert not result.snapshot.audit["global_block"]
    assert pd.isna(first_units(result).units)
    assert result.panels["store_category"].iloc[1].units == 2


def test_conflicting_coverage_and_ambiguous_offerings_do_not_select_a_favorable_version():
    bundle, issue = ledger()
    bundle.tables["coverage.csv"].append({**bundle.tables["coverage.csv"][0], "reporting_status": "partial"})
    result = prepare(bundle, issue)
    assert pd.isna(first_units(result).units)
    bundle, issue = ledger()
    bundle.tables["product_offerings.csv"].append({**bundle.tables["product_offerings.csv"][0], "effective_from": "2024-01-10", "status": "inactive"})
    result = prepare(bundle, issue)
    assert result.snapshot.quarantine.reason.str.contains("ambiguous_offering_period").any()
    assert result.panels["store_product"].units.isna().all()


def add_behavior(bundle):
    bundle.tables["user_events.csv"] = []
    for sale in bundle.tables["transactions.csv"]:
        for kind, hour in (("view", "10"), ("cart", "11"), ("purchase", "12")):
            bundle.tables["user_events.csv"].append(dict(event_id=f"{sale['transaction_id']}_{kind}",
                event_datetime=sale["transaction_datetime"][:11]+hour+":00:00+08:00", known_at=sale["known_at"],
                customer_id_hash="OPAQUE_CUSTOMER", store_id=sale["store_id"], product_id=sale["product_id"],
                variant_id=sale["variant_id"], event_type=kind, transaction_item_id=sale["transaction_item_id"] if kind == "purchase" else ""))


def test_behavior_is_historical_aggregate_and_purchases_never_add_target_units():
    bundle, issue = ledger()
    baseline = prepare(bundle, issue)
    add_behavior(bundle)
    result = prepare(bundle, issue)
    for scope in result.panels:
        pd.testing.assert_frame_equal(baseline.panels[scope], result.panels[scope])
        features = result.features[scope]
        assert features.views_7d.eq(7).all() and features.carts_7d.eq(7).all()
        assert features.purchases_28d.eq(28).all()
        assert features.cart_to_purchase_28d.eq(1).all()
        assert features.repeat_purchase_rate_28d.eq(1).all()
        assert not any("customer_id" in column for column in features.columns)


def test_scope_events_overlap_and_unknown_future_promotion_does_not_enter_features():
    bundle, issue = ledger(start=date(2024, 11, 5))  # Last observed day Dec 14.
    bundle.tables["promotions.csv"] = [dict(promotion_id="P", store_id="STR_0001", category_id="CAT_01", date_start="2024-12-15", date_end="2024-12-20", discount_pct="20", known_at="2024-12-16T00:00:00+08:00")]
    result = prepare(bundle, issue)
    features = result.features["store_product"]
    assert features.is_ber_months.eq(1).all() and features.is_christmas_season.eq(1).all()
    assert features.known_discount_pct.isna().all()
    bundle.tables["promotions.csv"][0]["known_at"] = "2024-12-01T00:00:00+08:00"
    result = prepare(bundle, issue)
    assert result.features["store_product"].iloc[0].known_discount_pct == 20


def test_missing_window_values_remain_null_not_zero_filled():
    bundle, issue = ledger()
    bundle.tables["coverage.csv"].pop()
    result = prepare(bundle, issue)
    features = result.features["store_category"]
    assert features.sales_lag_1.isna().all()
    assert features.sales_roll_mean_7.isna().all()
    assert features.history_known_days_7.eq(6).all()
    assert features.sales_lag_7.eq(34).all()


def test_area_missing_member_is_not_a_smaller_fabricated_total_and_cohort_is_fixed():
    bundle, issue = ledger()
    other = {**bundle.tables["stores.csv"][0], "store_id": "S2", "store_name": "Pandan Family Grocery", "active_from": "2024-01-20"}
    bundle.tables["stores.csv"].append(other)
    bundle.tables["product_offerings.csv"].append({**bundle.tables["product_offerings.csv"][0], "store_id": "S2", "effective_from": "2024-01-20"})
    # The second participating store has no reporting evidence; the area must refuse.
    result = prepare(bundle, issue)
    area = result.panels["area_category"]
    assert area.units.isna().all() and area.expected_members.eq(2).all()
    assert area.cohort_id.nunique() == 1


def test_private_writer_records_actual_hashes_and_cannot_be_mistaken_for_website_bundle(tmp_path):
    bundle, issue = ledger()
    result = prepare(bundle, issue)
    write_preparation(result, tmp_path)
    metadata = json.loads((tmp_path/"preparation_manifest.json").read_text(encoding="utf-8"))
    assert metadata["bundle_type"] == "bale_ml_private_preparation"
    for name, digest in metadata["files"].items():
        assert hashlib.sha256((tmp_path/name).read_bytes()).hexdigest() == digest
    assert not list(tmp_path.glob("*.zip"))
    write_preparation(result, tmp_path)
    with pytest.raises(FileExistsError):
        write_preparation(prepare(bundle, issue-timedelta(days=2)), tmp_path)
    assert {r["family"] for r in feature_dictionary()} >= {"historical", "seasons", "geography", "behavior"}


def test_all_four_generated_profiles_prepare_without_reading_private_oracle(tmp_path, monkeypatch):
    from bale_ml.synthetic import GenerationConfig, generate_bundle
    paths = {}
    for profile in ("ordinary_commerce", "reporting_challenges", "geographic_patterns", "seasonal_behavior"):
        paths[profile] = tmp_path/f"{profile}.zip"
        generate_bundle(GenerationConfig(profile=profile), paths[profile])
    original_read = Path.read_bytes
    def guard_read(path):
        assert "private_truth" not in str(path), "Preparation must not read the generator oracle"
        return original_read(path)
    monkeypatch.setattr(Path, "read_bytes", guard_read)
    for profile, path in paths.items():
        result = prepare_data(ExperimentConfig(issue_time=datetime.fromisoformat("2026-11-30T23:59:59+08:00")), path)
        assert not result.snapshot.audit["global_block"]
        assert all(not panel.empty for panel in result.panels.values())
        assert result.summary()["training_performed"] is False
        if profile == "reporting_challenges":
            assert result.snapshot.audit["tables"]["transactions.csv"]["duplicate_rows_removed"] == 4
            assert len(result.snapshot.quarantine) == 20


def test_generator_report_cannot_supply_cleaning_results_or_features():
    bundle, issue = ledger()
    baseline = prepare(bundle, issue)
    bundle.report = {"mutation_counts": {"exact_duplicates": 100000}, "private_ground_truth": [99999]}
    assert_same_values(baseline, prepare(bundle, issue))


def test_known_at_boundary_and_late_completeness_claims():
    bundle, issue = ledger()
    bundle.tables["transactions.csv"][0]["known_at"] = issue.isoformat()
    bundle.tables["coverage.csv"][0]["known_at"] = issue.isoformat()
    assert first_units(prepare(bundle, issue)).units == 1
    earlier = prepare(bundle, issue-timedelta(seconds=1))
    assert first_units(earlier).observation_status == "missing_report"
    assert pd.isna(first_units(earlier).units)


def test_separate_buyer_geography_cannot_move_store_origin_observations():
    bundle, issue = ledger()
    before = prepare(bundle, issue)
    bundle.tables["areas.csv"].append({**bundle.tables["areas.csv"][0], "area_id": "OTHER_AREA", "barangay": "New Pandan"})
    sale = bundle.tables["transactions.csv"][0]
    bundle.tables["order_buyer_areas.csv"] = [dict(transaction_id=sale["transaction_id"], store_id=sale["store_id"], buyer_area_id="OTHER_AREA", known_at=sale["known_at"])]
    result = prepare(bundle, issue)
    assert_same_values(before, result)
    assert result.snapshot.tables["order_buyer_areas.csv"][0]["buyer_area_id"] == "OTHER_AREA"
    assert result.panels["area_category"].area_id.eq("AREA_0001").all()


def test_behavior_zero_denominators_and_duplicate_purchase_links():
    bundle, issue = ledger()
    add_behavior(bundle)
    bundle.tables["user_events.csv"] = [r for r in bundle.tables["user_events.csv"] if r["event_type"] != "cart"]
    purchase = next(r for r in bundle.tables["user_events.csv"] if r["event_type"] == "purchase")
    bundle.tables["user_events.csv"].append({**purchase, "event_id": "duplicate_link"})
    result = prepare(bundle, issue)
    assert result.features["store_product"].cart_to_purchase_28d.isna().all()
    assert result.snapshot.quarantine.reason.str.contains("duplicate_purchase_link").sum() == 2
    assert result.panels["store_product"].units.sum() == sum(range(1, 41))


def test_prepare_cli_requires_aware_issue_time_and_writes_no_model(tmp_path):
    from bale_ml.synthetic import GenerationConfig, generate_bundle
    path = tmp_path/"input.zip"
    generate_bundle(GenerationConfig(start_date=date(2024, 1, 1), end_date=date(2024, 1, 3)), path)
    output = tmp_path/"private"
    command = [sys.executable, "scripts/prepare_dataset.py", str(path), "--issue-time", "2024-01-03T23:59:59+08:00", "--output", str(output)]
    process = subprocess.run(command, capture_output=True, text=True, check=True)
    summary = json.loads(process.stdout)
    assert summary["training_performed"] is False
    assert (output/"feature_dictionary.json").exists()
    assert not list(output.glob("*.joblib"))
    command[command.index("--issue-time")+1] = "2024-01-03T23:59:59"
    process = subprocess.run(command, capture_output=True, text=True)
    assert process.returncode != 0 and "timezone-aware" in process.stderr
