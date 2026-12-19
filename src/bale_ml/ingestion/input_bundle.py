"""Bounded, checksum-verified input loading; never extract or execute archive entries."""

from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from datetime import date, datetime
import hashlib
import io
import json
import math
from pathlib import Path
import re
import stat
import zipfile

from bale_ml.contracts import INPUT_SCHEMA_VERSION, SYNTHETIC_NOTICE
from bale_ml.contracts.input import GENERATION_PROFILES, OPTIONAL_TABLES, REQUIRED_COLUMNS, REQUIRED_TABLES, TABLE_COLUMNS

MAX_ARCHIVE_BYTES = 128 * 1024**2
MAX_TOTAL_BYTES = 512 * 1024**2
MAX_ENTRY_BYTES = 256 * 1024**2
MAX_METADATA_BYTES = 2 * 1024**2
ALLOWED_ENTRIES = frozenset(TABLE_COLUMNS) | {"dataset_manifest.json", "generation_report.json"}


class InputBundleError(ValueError):
    """Invalid archive, envelope, table schema or generated-data integrity."""


@dataclass(slots=True)
class InputBundle:
    manifest: dict
    tables: dict[str, list[dict[str, str]]]
    report: dict | None


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise InputBundleError(message)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _json(data: bytes) -> dict:
    _require(len(data) <= MAX_METADATA_BYTES, "JSON metadata exceeds limit")
    result = json.loads(data.decode("utf-8"), object_pairs_hook=_pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(InputBundleError(f"Non-finite JSON: {value}")))
    _require(isinstance(result, dict), "Metadata must be a JSON object")
    return result


def _day(value: str) -> date:
    result = date.fromisoformat(value)
    _require(result.isoformat() == value, f"Noncanonical date: {value}")
    return result


def _time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    _require(parsed.utcoffset() is not None, "Naive knowledge/event timestamp")
    return parsed


def _number(value: str, *, positive: bool = False) -> bool:
    try:
        number = float(value)
        return math.isfinite(number) and (number > 0 if positive else number >= 0)
    except (ValueError, TypeError):
        return False


def validate_input_bundle(source: Path | str | bytes, *, check_generated_integrity: bool = False) -> InputBundle:
    """Validate a v2 envelope, optionally checking this generator's semantic invariants.

    Envelope acceptance does not mean every raw transaction is clean. The reporting
    scenario intentionally carries bad rows; only Phase 3 may clean/quarantine them.
    """
    try:
        if not isinstance(source, bytes):
            path = Path(source)
            _require(path.stat().st_size <= MAX_ARCHIVE_BYTES, "Compressed archive exceeds limit")
            source = path.read_bytes()
        _require(len(source) <= MAX_ARCHIVE_BYTES, "Compressed archive exceeds limit")
        with zipfile.ZipFile(io.BytesIO(source)) as archive:
            members = archive.infolist()
            names = [entry.filename for entry in members]
            _require(len(names) <= len(ALLOWED_ENTRIES), "Too many archive entries")
            _require(len(names) == len(set(names)), "Duplicate ZIP entries")
            _require(set(names) <= ALLOWED_ENTRIES, "Unexpected/unsafe ZIP paths or file types")
            _require("dataset_manifest.json" in names and REQUIRED_TABLES <= set(names), "Missing required input tables/manifest")
            _require(sum(entry.file_size for entry in members) <= MAX_TOTAL_BYTES, "Decompressed archive exceeds limit")
            for entry in members:
                _require(entry.file_size <= MAX_ENTRY_BYTES, "Oversized entry")
                _require(not entry.flag_bits & 1, "Encrypted ZIP entries are unsupported")
                _require(not stat.S_ISLNK(entry.external_attr >> 16), "Symbolic links are unsupported")
                _require(entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "Unsupported ZIP compression")
                if entry.filename.endswith(".json"):
                    _require(entry.file_size <= MAX_METADATA_BYTES, "Oversized JSON metadata")
            manifest = _json(archive.read("dataset_manifest.json"))
            _require(manifest.get("schema_version") == INPUT_SCHEMA_VERSION, "Unsupported input schema version")
            _require(manifest.get("data_kind") in {"synthetic", "real", "mixed"}, "Unsupported data_kind")
            _require(manifest["data_kind"] != "synthetic" or manifest.get("notice") == SYNTHETIC_NOTICE, "Missing synthetic disclosure")
            _require(manifest.get("timezone") == "Asia/Manila", "Unsupported timezone")
            _require(isinstance(manifest.get("dataset_id"), str) and bool(manifest["dataset_id"]), "Missing dataset identity")
            _require(_day(manifest["start_date"]) <= _day(manifest["end_date"]), "Invalid source date range")
            files = manifest.get("files")
            _require(isinstance(files, dict) and set(files) == set(names)-{"dataset_manifest.json"}, "Manifest/file membership mismatch")
            payloads = {}
            for name, digest in files.items():
                _require(isinstance(digest, str) and re.fullmatch(r"[a-f0-9]{64}", digest) is not None, f"Invalid SHA-256: {name}")
                content = archive.read(name)
                _require(hashlib.sha256(content).hexdigest() == digest, f"Checksum mismatch: {name}")
                payloads[name] = content
        tables = {}
        for name in sorted(set(payloads) & set(TABLE_COLUMNS)):
            reader = csv.DictReader(io.StringIO(payloads[name].decode("utf-8"), newline=""))
            headers = reader.fieldnames or []
            _require(len(headers) == len(set(headers)), f"Duplicate CSV headers: {name}")
            _require(set(REQUIRED_COLUMNS[name]) <= set(headers), f"Missing required columns: {name}")
            rows = list(reader)
            _require(all(None not in row and all(v is not None for v in row.values()) for row in rows), f"Malformed CSV row width: {name}")
            tables[name] = rows
        report = _json(payloads["generation_report.json"]) if "generation_report.json" in payloads else None
        bundle = InputBundle(manifest, tables, report)
        if check_generated_integrity:
            _check_generated(bundle)
        return bundle
    except InputBundleError:
        raise
    except (OSError, ValueError, TypeError, KeyError, UnicodeError, csv.Error, zipfile.BadZipFile, RuntimeError, EOFError) as error:
        raise InputBundleError(f"Invalid input bundle: {error}") from error


def _unique(rows: list[dict], columns: tuple[str, ...], name: str) -> dict:
    result = {}
    for row in rows:
        key = tuple(row[c] for c in columns)
        _require(all(key) and key not in result, f"Duplicate/empty {name} identity")
        result[key] = row
    return result


def transaction_anomalies(rows: list[dict]) -> dict[str, int]:
    """Count raw defects independently of the generator's private mutation ledger."""
    counts = Counter()
    seen = set()
    versions = defaultdict(set)
    for row in rows:
        facts = tuple(row[c] for c in TABLE_COLUMNS["transactions.csv"])
        if facts in seen:
            counts["exact_duplicates"] += 1
        seen.add(facts)
        identity = (row["store_id"], row["transaction_id"], row["transaction_item_id"])
        versions[identity].add(facts)
        status = row["transaction_status"].strip().lower()
        counts["cancellations"] += status == "cancelled"
        counts["voids"] += status == "voided"
        counts["unsupported_statuses"] += status not in {"completed", "cancelled", "voided"}
        counts["invalid_quantities"] += not _number(row["quantity"], positive=True)
        counts["missing_product_keys"] += not row["product_id"]
        counts["reviewed_aliases"] += row["city"] != "Panabo City" or row["barangay"].startswith("Brgy.")
        counts["late_transactions"] += (_time(row["known_at"]).date()-_time(row["transaction_datetime"]).date()).days > 1
    counts["conflicting_duplicates"] = sum(len(facts) > 1 for facts in versions.values())
    return dict(counts)


def _check_generated(bundle: InputBundle) -> None:
    from bale_ml.synthetic.catalog import AREAS, REGISTRY_SOURCE

    m, t, report = bundle.manifest, bundle.tables, bundle.report
    _require(m["data_kind"] == "synthetic" and m.get("notice") == SYNTHETIC_NOTICE, "Missing synthetic provenance")
    _require(report is not None and report.get("data_kind") == "synthetic" and report.get("notice") == SYNTHETIC_NOTICE, "Missing generation report provenance")
    _require(report["dataset_id"] == m["dataset_id"], "Report/dataset mismatch")
    _require(report["row_counts"] == {name: len(rows) for name, rows in t.items()}, "Generation row counts mismatch")
    _require(m.get("generation_profile") in GENERATION_PROFILES, "Unknown generation profile")
    _require(set(m.get("present_optional_tables", [])) == set(t) & OPTIONAL_TABLES, "Optional-table presence mismatch")
    _require(set(m.get("absent_optional_tables", [])) == OPTIONAL_TABLES-set(t), "Optional-table absence mismatch")
    areas = {key[0]: row for key, row in _unique(t["areas.csv"], ("area_id",), "area").items()}
    stores = {key[0]: row for key, row in _unique(t["stores.csv"], ("store_id",), "store").items()}
    categories = {key[0] for key in _unique(t["categories.csv"], ("category_id",), "category")}
    products = _unique(t["products.csv"], ("product_id", "variant_id"), "product/variant")
    offerings = _unique(t["product_offerings.csv"], ("store_id", "product_id", "variant_id"), "offering")
    for name, expected in (("store_count", len(stores)), ("area_count", len(areas)), ("product_count", len(products)), ("category_count", len(categories))):
        _require(report.get(name) == expected, f"Reported {name} mismatch")
    for area in areas.values():
        _require((area["barangay"], area["psgc_code"]) in AREAS and area["city"] == "Panabo City", "Unverified geographic identity")
        _require(area["registry_source"] == REGISTRY_SOURCE and area["coordinate_source"] == "omitted_no_verified_coordinates", "Geographic provenance mismatch")
        _require(not any(key in area for key in ("latitude", "longitude")), "Coordinates have not been verified")
    for store in stores.values():
        _require(store["store_area_id"] in areas, "Unknown store-origin area")
        _time(store["known_at"])
    for product in products.values():
        _require(product["category_id"] in categories and product["currency"] == "PHP" and _number(product["unit_price"], positive=True), "Invalid catalog category/currency/price")
        _require(_time(product["known_at"]).date() <= _day(product["active_from"]), "Catalog definition known too late")
    for row in offerings.values():
        _require(row["store_id"] in stores and (row["product_id"], row["variant_id"]) in products, "Unknown offering reference")
        _require(row["status"] == "active" and _day(row["effective_from"]) <= _day(row["effective_until"]), "Invalid offering period/status")
        _require(row["effective_from"] >= stores[row["store_id"]]["active_from"], "Offering predates store")
        _require(_time(row["known_at"]).date() <= _day(row["effective_from"]), "Offering definition known too late")
    # All human-readable entity labels must be natural; synthetic provenance is metadata.
    labels = [r[field] for name, field in (("stores.csv", "store_name"), ("areas.csv", "barangay"), ("products.csv", "product_name"), ("categories.csv", "category_name"), ("customers_demo.csv", "display_name")) for r in t.get(name, [])]
    _require(not any(re.search(r"\b(demo|fake|mock|sample|test|synthetic)\b|\d+$", label, re.I) for label in labels), "Artificial display label")
    _require(len({s["store_name"] for s in stores.values()}) == len(stores), "Duplicate shop names")
    coverage = _unique(t["coverage.csv"], ("store_id", "category_id", "date"), "coverage")
    offered_categories = {(o["store_id"], products[(o["product_id"], o["variant_id"])]["category_id"]) for o in offerings.values()}
    for (sid, category, day), row in coverage.items():
        _require((sid, category) in offered_categories, "Coverage outside store assortment")
        _require(m["start_date"] <= day <= m["end_date"], "Coverage outside source period")
        _require(row["participation_status"] in {"active", "not_started"} and row["reporting_status"] in {"complete", "partial", "unknown"} and row["operating_status"] in {"open", "closed", "unknown"} and row["availability_status"] in {"available", "stockout", "unknown"}, "Invalid coverage state")
        _require(_time(row["known_at"]).date() >= _day(day), "Coverage known before reporting day")
    actual = transaction_anomalies(t["transactions.csv"])
    expected = report.get("mutation_counts", {})
    for key, count in actual.items():
        _require(count == expected.get(key, 0), f"Undocumented transaction anomaly: {key}={count}")
    _require(all(key in actual or key == "shuffled_rows" for key in expected), "Unknown declared mutation")
    if expected:
        _require(expected.get("shuffled_rows") == len(t["transactions.csv"]), "Shuffle count mismatch")
    if m["generation_profile"] != "reporting_challenges":
        _require(not expected and not any(actual.values()), "Clean profile contains transaction mutations")
    for row in t["transactions.csv"]:
        sid = row["store_id"]
        _require(sid in stores and row["category_id"] in categories, "Unknown transaction store/category")
        event, known = _time(row["transaction_datetime"]), _time(row["known_at"])
        _require(known >= event and m["start_date"] <= event.date().isoformat() <= m["end_date"], "Invalid transaction time range")
        area = areas[stores[sid]["store_area_id"]]
        _require(row["city"].strip() in {"Panabo City", "City of Panabo"} and row["barangay"].removeprefix("Brgy. ") == area["barangay"], "Store-origin geography mismatch")
        product = products.get((row["product_id"], row["variant_id"]))
        if not row["product_id"]:  # Deliberate raw-row defect, already counted above.
            continue
        _require(product is not None, "Unknown transaction product/variant")
        _require(product["active_from"] <= event.date().isoformat(), "Sale predates catalog activity")
        _require(row["category_id"] == product["category_id"] and row["unit_label"].strip() == product["unit_label"], "Catalog/unit mismatch")
        _require(row["sales_channel"].strip().lower() in {"pos", "online"} and row["currency"] == "PHP" and _number(row["unit_price"], positive=True), "Invalid sale channel/currency/price")
        offering = offerings.get((sid, row["product_id"], row["variant_id"]))
        _require(offering is not None and offering["effective_from"] <= event.date().isoformat() <= offering["effective_until"], "Sale outside active offering")
        cov = coverage.get((sid, row["category_id"], event.date().isoformat()))
        _require(cov is None or cov["operating_status"] == "open" and cov["availability_status"] != "stockout", "Sale on closed/stockout day")
    _check_optional(bundle, products, offerings, stores, categories, areas)


def _check_optional(bundle, products, offerings, stores, categories, areas) -> None:
    t = bundle.tables
    profiles = {key[0]: row for key, row in _unique(t.get("customers_demo.csv", []), ("customer_id",), "customer").items()}
    for person in profiles.values():
        _require(person["area_id"] in areas and person["preferred_category_id"] in categories and 0 <= float(person["preference_weight"]) <= 1, "Invalid synthetic preferences")
    transactions = {row["transaction_item_id"]: row for row in t["transactions.csv"]}
    purchases = set()
    _unique(t.get("user_events.csv", []), ("event_id",), "event")
    for row in t.get("user_events.csv", []):
        _require(row["customer_id_hash"] in profiles and (row["store_id"], row["product_id"], row["variant_id"]) in offerings, "Invalid interaction reference")
        _require(_time(row["known_at"]) >= _time(row["event_datetime"]), "Interaction knowledge precedes event")
        _require(row["event_type"] in {"view", "cart", "purchase"}, "Invalid event type")
        if row["event_type"] == "purchase":
            item = row["transaction_item_id"]
            sale = transactions.get(item)
            _require(sale is not None and item not in purchases, "Unlinked or duplicate purchase telemetry")
            _require(all(row[k] == sale[k] for k in ("store_id", "product_id", "variant_id")) and row["event_datetime"] == sale["transaction_datetime"], "Purchase/sale mismatch")
            purchases.add(item)
        else:
            _require(not row["transaction_item_id"], "Non-purchase signal links a sale")
    orders = {(r["transaction_id"], r["store_id"]): r for r in t["transactions.csv"]}
    _unique(t.get("order_buyer_areas.csv", []), ("transaction_id", "store_id"), "buyer order")
    for row in t.get("order_buyer_areas.csv", []):
        sale = orders.get((row["transaction_id"], row["store_id"]))
        _require(sale is not None and sale["sales_channel"] == "online" and row["buyer_area_id"] in areas and _time(row["known_at"]) >= _time(sale["transaction_datetime"]), "Invalid separately scoped buyer geography")
    for row in t.get("inventory_daily.csv", []):
        _require((row["store_id"], row["product_id"], row["variant_id"]) in offerings and row["availability_status"] == "stockout" and row["stock_units"] == "0", "Invalid generated inventory fact")
        _require(bundle.manifest["start_date"] <= row["date"] <= bundle.manifest["end_date"], "Inventory outside source period")
        _time(row["known_at"])
    promotions = _unique(t.get("promotions.csv", []), ("promotion_id",), "promotion")
    for row in promotions.values():
        _require(row["store_id"] in stores and row["category_id"] in categories and _day(row["date_start"]) <= _day(row["date_end"]), "Invalid promotion scope/dates")
        _require(0 <= float(row["discount_pct"]) <= 100 and _time(row["known_at"]).date() <= _day(row["date_start"]), "Promotion not known ahead")
    for sale in t["transactions.csv"]:
        if sale["promotion_id"]:
            promo = promotions.get((sale["promotion_id"],))
            _require(promo is not None and promo["store_id"] == sale["store_id"] and promo["category_id"] == sale["category_id"] and promo["date_start"] <= sale["transaction_datetime"][:10] <= promo["date_end"], "Sale/promotion mismatch")
    _unique(t["seasonal_events.csv"], ("event_id",), "season")
    for row in t["seasonal_events.csv"]:
        _require(_day(row["date_start"]) <= _day(row["date_end"]) and _time(row["known_at"]).date() <= _day(row["date_start"]), "Invalid seasonal effective/knowledge dates")
        _require(row["geographic_scope"] in {"global", "area", "store"} and row["is_active"] in {"true", "false"}, "Invalid event scope/status")
        _require(row["geographic_scope"] != "area" or row["scope_id"] in areas, "Unknown event area")
        _require(row["geographic_scope"] != "store" or row["scope_id"] in stores, "Unknown event store")
