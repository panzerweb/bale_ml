"""Generator acceptance tests: reproducibility, source truth, temporal/FK integrity."""

from collections import Counter
from contextlib import nullcontext
from datetime import date, datetime, timedelta
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path
import zipfile

import pytest

from bale_ml.contracts.input import GENERATION_PROFILES
from bale_ml.ingestion.input_bundle import InputBundleError, transaction_anomalies, validate_input_bundle
from bale_ml.synthetic import GenerationConfig, generate_bundle


@pytest.fixture(scope="module")
def scenarios(tmp_path_factory):
    root = tmp_path_factory.mktemp("scenarios")
    return {profile: generate_bundle(GenerationConfig(profile=profile), root/f"{profile}.zip") for profile in GENERATION_PROFILES}


def load(result):
    return validate_input_bundle(result.output, check_generated_integrity=True)


@pytest.mark.parametrize("profile", GENERATION_PROFILES)
def test_replay_has_identical_rows_manifests_and_zip_bytes(profile, scenarios, tmp_path):
    original = scenarios[profile]
    replay = generate_bundle(GenerationConfig(profile=profile), tmp_path/"replay.zip")
    assert replay.output.read_bytes() == original.output.read_bytes()
    assert replay.sha256 == hashlib.sha256(original.output.read_bytes()).hexdigest()
    bundle = load(replay)
    assert bundle.manifest["notice"].endswith("Not Actual Store Sales")
    assert bundle.report["row_counts"] == replay.row_counts
    receipt = json.loads(replay.receipt.read_text(encoding="utf-8"))
    assert datetime.fromisoformat(receipt["generated_at_utc"]).utcoffset() is not None
    assert receipt["archive_sha256"] == replay.sha256
    assert "generated_at_utc" not in bundle.manifest  # Real wall clock is external, not fabricated.


def test_seed_changes_sales_not_catalog(scenarios, tmp_path):
    first = load(scenarios["ordinary_commerce"])
    second = load(generate_bundle(GenerationConfig(seed=43), tmp_path/"seed43.zip"))
    assert first.tables["transactions.csv"] != second.tables["transactions.csv"]
    for name in ("stores.csv", "areas.csv", "products.csv", "product_offerings.csv"):
        assert first.tables[name] == second.tables[name]


def test_profiles_share_ids_but_disclose_overlap_and_differ(scenarios):
    bundles = [load(scenarios[p]) for p in GENERATION_PROFILES]
    for bundle in bundles[1:]:
        for name in ("stores.csv", "areas.csv", "products.csv", "categories.csv", "product_offerings.csv"):
            assert bundle.tables[name] == bundles[0].tables[name]
        assert bundle.tables["transactions.csv"] != bundles[0].tables["transactions.csv"]
    assert all(b.report["latent_process"] == "shared_poisson_slots_v1" for b in bundles)
    assert "user_events.csv" not in bundles[0].tables


def test_clean_source_foreign_keys_units_and_explicit_zero_evidence(scenarios):
    bundle = load(scenarios["ordinary_commerce"])
    t = bundle.tables
    offerings = {(r["store_id"], r["product_id"], r["variant_id"]): r for r in t["product_offerings.csv"]}
    sold = {(r["store_id"], r["category_id"], r["transaction_datetime"][:10]) for r in t["transactions.csv"]}
    assert not any(transaction_anomalies(t["transactions.csv"]).values())
    assert all(float(r["quantity"]) > 0 and r["currency"] == "PHP" for r in t["transactions.csv"])
    for row in t["transactions.csv"]:
        offer = offerings[row["store_id"], row["product_id"], row["variant_id"]]
        assert offer["effective_from"] <= row["transaction_datetime"][:10] <= offer["effective_until"]
        assert datetime.fromisoformat(row["known_at"]) >= datetime.fromisoformat(row["transaction_datetime"])
    closed = [r for r in t["coverage.csv"] if r["operating_status"] == "closed"]
    assert closed
    assert all((r["store_id"], r["category_id"], r["date"]) not in sold for r in closed)
    zeros = [r for r in t["coverage.csv"] if r["operating_status"] == "open" and r["reporting_status"] == "complete" and r["availability_status"] == "available" and (r["store_id"], r["category_id"], r["date"]) not in sold]
    assert zeros  # These are candidates for true-zero panels, not missing reports.


def test_dirty_counts_match_private_oracle_and_no_oracle_is_uploaded(scenarios):
    result = scenarios["reporting_challenges"]
    bundle = load(result)
    declared = bundle.report["mutation_counts"]
    actual = transaction_anomalies(bundle.tables["transactions.csv"])
    ledger = json.loads((result.private_truth/"mutation_ledger.json").read_text(encoding="utf-8"))
    assert Counter(r["mutation"] for r in ledger["mutations"]) == {k: v for k, v in declared.items() if k != "shuffled_rows"}
    assert all(v >= 4 for k, v in declared.items() if k != "shuffled_rows")
    assert all(actual[k] == v for k, v in declared.items() if k != "shuffled_rows")
    assert {r["quantity"] for r in bundle.tables["transactions.csv"]} >= {"-2", "0", "NaN", "inf"}
    states = bundle.report["observation_counts"]
    assert all(states[k] > 0 for k in ("missing", "partial", "unknown", "stockout", "late_coverage", "unreported_sale_lines"))
    assert bundle.tables["inventory_daily.csv"]
    assert all(r["stock_units"] == "0" for r in bundle.tables["inventory_daily.csv"])
    with zipfile.ZipFile(result.output) as archive:
        assert not any("truth" in n or "ledger" in n or "receipt" in n for n in archive.namelist())


def test_seasonal_purchase_links_and_separate_buyer_areas(scenarios):
    t = load(scenarios["seasonal_behavior"]).tables
    sales = {r["transaction_item_id"]: r for r in t["transactions.csv"]}
    purchases = [r for r in t["user_events.csv"] if r["event_type"] == "purchase"]
    assert 0 < len(purchases) < sum(r["sales_channel"] == "online" for r in sales.values())
    assert len({r["transaction_item_id"] for r in purchases}) == len(purchases)
    for row in purchases:
        assert row["product_id"] == sales[row["transaction_item_id"]]["product_id"]
        assert row["event_datetime"] == sales[row["transaction_item_id"]]["transaction_datetime"]
    assert all(not r["transaction_item_id"] for r in t["user_events.csv"] if r["event_type"] != "purchase")
    origin = {r["store_id"]: r["store_area_id"] for r in t["stores.csv"]}
    assert any(r["buyer_area_id"] != origin[r["store_id"]] for r in t["order_buyer_areas.csv"])
    assert any(r["event_type"] == "community_market" for r in t["seasonal_events.csv"])


def test_overlapping_events_and_effects_come_from_source_calendar(tmp_path):
    config = dict(start_date=date(2024, 12, 1), end_date=date(2024, 12, 31))
    base = load(generate_bundle(GenerationConfig(**config), tmp_path/"base.zip"))
    seasonal = load(generate_bundle(GenerationConfig(profile="seasonal_behavior", **config), tmp_path/"season.zip"))
    events = seasonal.tables["seasonal_events.csv"]
    active = {r["event_type"] for r in events if r["date_start"] <= "2024-12-15" <= r["date_end"]}
    assert {"ber_months", "christmas"} <= active
    assert all(r["date_start"][5:] == "10-31" and r["date_end"][5:] == "10-31" for r in events if r["event_type"] == "halloween")
    assert all(r["date_start"][5:] == "11-01" and r["date_end"][5:] == "11-02" for r in events if r["event_type"] == "undas")
    totals = lambda b, c: sum(int(r["quantity"]) for r in b.tables["transactions.csv"] if r["category_id"] == c)
    assert totals(seasonal, "CAT_09") > totals(base, "CAT_09")*2
    assert totals(seasonal, "CAT_08") == totals(base, "CAT_08")  # Events need not lift every category.


def test_replay_preserves_output_and_differing_overwrite_requires_opt_in(scenarios, tmp_path):
    path = tmp_path/"input.zip"
    first = generate_bundle(GenerationConfig(), path)
    generate_bundle(GenerationConfig(), path)
    with pytest.raises(FileExistsError):
        generate_bundle(GenerationConfig(seed=7), path)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == first.sha256


@pytest.mark.parametrize("kwargs", [
    {"profile": "unknown"}, {"size": "huge"}, {"seed": -1}, {"seed": True},
    {"start_date": date(2026, 12, 1)}, {"end_date": date(2099, 1, 1)},
    {"start_date": date(2010, 1, 1)}, {"end_date": "2026-11-30"},
    {"start_date": date(2019, 1, 1), "end_date": date(2020, 1, 1)},
])
def test_bad_generation_configuration_is_refused(kwargs):
    with pytest.raises(ValueError):
        GenerationConfig(**kwargs)


def test_standard_and_extended_catalogs_have_verified_places_and_varied_assortments(tmp_path):
    # Short windows verify larger catalogs without making unit tests multi-year training jobs.
    for size, stores, areas in (("standard", 32, 10), ("extended", 80, 16)):
        result = generate_bundle(GenerationConfig(size=size, start_date=date(2024, 1, 1), end_date=date(2024, 1, 30)), tmp_path/f"{size}.zip")
        t = load(result).tables
        assert len(t["stores.csv"]) == stores and len(t["areas.csv"]) == areas
        assert len(t["products.csv"]) == 120
        assert len({s["store_name"] for s in t["stores.csv"]}) == stores
        assert any(r["participation_status"] == "not_started" for r in t["coverage.csv"])
        assert len({(r["effective_from"], r["effective_until"]) for r in t["product_offerings.csv"]}) > 2


def test_script_cli_generates_and_validates_without_training(tmp_path):
    output = tmp_path/"from_script.zip"
    command = [sys.executable, "scripts/generate_synthetic_data.py", "--size", "tiny", "--output", str(output)]
    run = subprocess.run(command, capture_output=True, text=True, check=True)
    assert json.loads(run.stdout)["row_counts"]["transactions.csv"] > 0
    verified = subprocess.run([sys.executable, "scripts/verify_input_bundle.py", str(output), "--generated"], capture_output=True, text=True, check=True)
    assert json.loads(verified.stdout)["training_performed"] is False


def rewrite(source, replacements=None, *, manifest_edit=None, extras=(), update_hashes=True):
    with zipfile.ZipFile(source) as archive:
        payloads = {name: archive.read(name) for name in archive.namelist()}
    payloads.update(replacements or {})
    manifest = json.loads(payloads["dataset_manifest.json"])
    if update_hashes:
        manifest["files"] = {n: hashlib.sha256(v).hexdigest() for n, v in payloads.items() if n != "dataset_manifest.json"}
    if manifest_edit:
        manifest_edit(manifest)
    payloads["dataset_manifest.json"] = json.dumps(manifest).encode()
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, value in payloads.items():
            archive.writestr(name, value)
        for name, value in extras:
            archive.writestr(name, value)
    return stream.getvalue()


@pytest.mark.parametrize("attack", ["hash", "traversal", "absolute", "executable", "version", "missing", "duplicate", "columns", "negative", "nan", "unknown_fk", "report_lie", "disclosure"])
def test_corrupt_or_unsafe_archives_are_rejected(scenarios, attack):
    source = scenarios["ordinary_commerce"].output
    bundle = load(scenarios["ordinary_commerce"])
    from bale_ml.synthetic.generator import csv_bytes
    from bale_ml.contracts.input import TABLE_COLUMNS
    if attack in {"negative", "nan", "unknown_fk"}:
        rows = bundle.tables["transactions.csv"]
        rows[0]["quantity" if attack != "unknown_fk" else "store_id"] = {"negative": "-2", "nan": "NaN", "unknown_fk": "missing"}[attack]
        data = rewrite(source, {"transactions.csv": csv_bytes(TABLE_COLUMNS["transactions.csv"], rows)})
    elif attack == "report_lie":
        report = bundle.report
        report["row_counts"]["transactions.csv"] += 1
        data = rewrite(source, {"generation_report.json": json.dumps(report).encode()})
    elif attack == "hash":
        data = rewrite(source, {"transactions.csv": b"changed"}, update_hashes=False)
    elif attack in {"traversal", "absolute", "executable", "duplicate"}:
        name = {"traversal": "../outside.csv", "absolute": "/outside.csv", "executable": "code.py", "duplicate": "transactions.csv"}[attack]
        with pytest.warns(UserWarning) if attack == "duplicate" else nullcontext():
            data = rewrite(source, extras=[(name, b"bad")])
    elif attack == "disclosure":
        data = rewrite(source, manifest_edit=lambda m: m.pop("notice"))
    elif attack == "columns":
        data = rewrite(source, {"transactions.csv": b"wrong_header\nvalue\n"})
    else:
        data = rewrite(source, manifest_edit=lambda m: m.update(schema_version="bale-ml-input-v3") if attack == "version" else m["files"].pop("stores.csv"))
    with pytest.raises(InputBundleError):
        validate_input_bundle(data, check_generated_integrity=True)


def test_archive_limits_are_checked_before_decompression(scenarios, monkeypatch):
    import bale_ml.ingestion.input_bundle as loader
    monkeypatch.setattr(loader, "MAX_TOTAL_BYTES", 20)
    with pytest.raises(InputBundleError, match="Decompressed"):
        loader.validate_input_bundle(scenarios["ordinary_commerce"].output)


def test_malformed_zip_and_duplicate_json_keys_are_rejected(scenarios):
    with pytest.raises(InputBundleError):
        validate_input_bundle(b"not a zip")
    malformed = rewrite(scenarios["ordinary_commerce"].output,
        {"generation_report.json": b'{"data_kind":"synthetic","data_kind":"real"}'})
    with pytest.raises(InputBundleError, match="Duplicate JSON"):
        validate_input_bundle(malformed)


def test_sanitized_text_fixture_is_a_complete_valid_input():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for path in sorted(Path("fixtures/input_v2").iterdir()):
            archive.writestr(path.name, path.read_bytes())
    bundle = validate_input_bundle(stream.getvalue(), check_generated_integrity=True)
    assert bundle.manifest["start_date"] == "2024-01-01"
    assert bundle.manifest["end_date"] == "2024-01-03"
    assert len(bundle.tables["transactions.csv"]) > 0


def test_core_input_without_offerings_is_allowed_but_has_no_product_zero_evidence(scenarios):
    with zipfile.ZipFile(scenarios["ordinary_commerce"].output) as archive:
        payloads = {n: archive.read(n) for n in archive.namelist() if n not in {"product_offerings.csv", "generation_report.json"}}
    manifest = json.loads(payloads["dataset_manifest.json"])
    for name in ("product_offerings.csv", "generation_report.json"):
        manifest["files"].pop(name)
    payloads["dataset_manifest.json"] = json.dumps(manifest).encode()
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, value in payloads.items():
            archive.writestr(name, value)
    bundle = validate_input_bundle(stream.getvalue())
    assert "product_offerings.csv" not in bundle.tables
    assert bundle.report is None


def test_short_reporting_window_fails_instead_of_claiming_all_mutations(tmp_path):
    with pytest.raises(ValueError, match="36 observed"):
        generate_bundle(GenerationConfig(profile="reporting_challenges", start_date=date(2024, 1, 1), end_date=date(2024, 1, 1)), tmp_path/"short.zip")
    assert not (tmp_path/"short.zip").exists()
