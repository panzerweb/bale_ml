"""Generate source records before training; no model predictions enter this process."""

from collections import Counter
import csv
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
import hashlib
import io
import json
import math
from pathlib import Path
import tempfile
from typing import Literal
from zoneinfo import ZoneInfo
import zipfile

import numpy as np

from bale_ml.contracts import INPUT_SCHEMA_VERSION, SYNTHETIC_NOTICE
from bale_ml.contracts.input import GENERATION_PROFILES, OPTIONAL_TABLES, TABLE_COLUMNS
from .catalog import (
    AREAS, CUSTOMER_NAMES, NAME_PARTS, PRODUCT_LIBRARY, REGISTRY_CHECKED_ON,
    REGISTRY_SOURCE, SHOP_TYPES, STORE_ROSTER,
)

GENERATOR_VERSION = "commerce-synthetic-v2.1.0"
SIZES = {"tiny": (4, 4, 4, 4), "standard": (32, 10, 10, 6), "extended": (80, 16, 10, 6)}
MANILA = ZoneInfo("Asia/Manila")


@dataclass(frozen=True, slots=True)
class GenerationConfig:
    profile: str = "ordinary_commerce"
    seed: int = 42
    size: Literal["tiny", "standard", "extended"] = "tiny"
    start_date: date | None = None
    end_date: date = date(2026, 11, 30)

    def __post_init__(self) -> None:
        if self.profile not in GENERATION_PROFILES or self.size not in SIZES:
            raise ValueError("Unsupported generation profile or size")
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise ValueError("seed must be an integer in [0, 2**32)")
        if type(self.end_date) is not date:
            raise ValueError("end_date must be a calendar date")
        start = self.start_date or (self.end_date - timedelta(days=89) if self.size == "tiny" else date(2024, 1, 1))
        if type(start) is not date or start > self.end_date:
            raise ValueError("start_date must be a date no later than end_date")
        if start < date(2020, 1, 1):
            raise ValueError("The synthetic catalog is active from 2020-01-01 onward")
        if self.end_date > datetime.now(MANILA).date():
            raise ValueError("Historical synthetic sales cannot extend past today's Manila date")
        if (self.end_date - start).days > 1826:
            raise ValueError("Use at most five years per bundle")
        object.__setattr__(self, "start_date", start)


@dataclass(frozen=True, slots=True)
class GenerationResult:
    output: Path
    dataset_id: str
    row_counts: dict[str, int]
    sha256: str
    receipt: Path
    private_truth: Path | None


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def csv_bytes(columns: tuple[str, ...], rows: list[dict]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def _instant(day: date, hour: int = 0, minute: int = 0) -> str:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=MANILA).isoformat()


def _write(path: Path, payload: bytes, overwrite: bool) -> None:
    if path.exists():
        if path.read_bytes() == payload:
            return
        if not overwrite:
            raise FileExistsError(f"Refusing to replace different content: {path}; use --overwrite")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Atomic replacement leaves an existing complete archive intact on write failure.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(payload)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _catalog(config: GenerationConfig) -> dict[str, list[dict]]:
    stores_n, areas_n, products_n, offered_n = SIZES[config.size]
    tables: dict[str, list[dict]] = {name: [] for name in TABLE_COLUMNS}
    for i, (name, code) in enumerate(AREAS[:areas_n]):
        tables["areas.csv"].append(dict(area_id=f"AREA_{i+1:04d}", city="Panabo City", barangay=name,
            psgc_code=code, registry_source=REGISTRY_SOURCE, registry_checked_on=REGISTRY_CHECKED_ON,
            coordinate_source="omitted_no_verified_coordinates"))
    for c, (name, unit, packs, price, _rate, products) in enumerate(PRODUCT_LIBRARY):
        category = f"CAT_{c+1:02d}"
        tables["categories.csv"].append(dict(category_id=category, category_name=name))
        for p, product in enumerate(products[:products_n]):
            pid = f"PROD_{c+1:02d}_{p+1:03d}"
            tables["products.csv"].append(dict(product_id=pid, variant_id=f"{pid}_V1", category_id=category,
                product_name=product, variant_name=packs[p % len(packs)],
                unit_label="set" if packs[p % len(packs)] == "two-piece set" else unit,
                unit_price=f"{price * (1 + .12*p) * (4.6 if c == 0 and p % 2 else 2 if p % 2 else 1):.2f}", currency="PHP",
                active_from="2020-01-01", known_at="2019-12-01T00:00:00+08:00"))
    for i in range(stores_n):
        if i < len(STORE_ROSTER):
            name, area_index, categories = STORE_ROSTER[i]
        else:
            j = i - len(STORE_ROSTER)
            suffix, categories = SHOP_TYPES[j % len(SHOP_TYPES)]
            name = f"{NAME_PARTS[j // len(SHOP_TYPES)]} {suffix}"
            area_index = i % areas_n
        
        assert config.start_date != None
        active = config.start_date + timedelta(days=14 if i % 7 == 6 else 0)
        sid = f"STR_{i+1:04d}"
        store = dict(store_id=sid, store_name=name, store_area_id=f"AREA_{area_index+1:04d}",
            active_from=active.isoformat(), known_at=_instant(config.start_date - timedelta(days=30)),
            store_type=" / ".join(PRODUCT_LIBRARY[c][0] for c in categories),
            scale=f"{.65 + (i % 6)*.22:.2f}", closed_weekday="6" if i % 4 == 2 else "")
        tables["stores.csv"].append(store)
        # Different assortments even among shops of the same type.
        for c in categories:
            candidates = [p for p in tables["products.csv"] if p["category_id"] == f"CAT_{c+1:02d}"]
            for k in range(offered_n):
                product = candidates[(k+i) % len(candidates)]
                effective = active + timedelta(days=7 if i % 5 == 4 and k == 0 else 0)
                until = config.end_date - timedelta(days=7) if i % 5 == 4 and k == 1 else config.end_date+timedelta(days=365)
                if effective > until:
                    continue
                tables["product_offerings.csv"].append(dict(store_id=sid, product_id=product["product_id"],
                    variant_id=product["variant_id"], effective_from=effective.isoformat(),
                    effective_until=until.isoformat(), status="active", known_at=store["known_at"]))
    return tables


def _events(config: GenerationConfig, tables: dict[str, list[dict]]) -> None:
    definitions = (
        ("Ber Months", "ber_months", (9, 1), (12, 31)),
        ("Christmas Shopping", "christmas", (12, 1), (12, 31)),
        ("Valentine's Shopping", "valentines", (2, 1), (2, 14)),
        ("Halloween", "halloween", (10, 31), (10, 31)),
        ("Undas", "undas", (11, 1), (11, 2)),
    )
    # Include the following year so known-ahead events can support seven-day forecasts.
    for year in range(config.start_date.year, config.end_date.year + 2):
        for name, kind, start, end in definitions:
            tables["seasonal_events.csv"].append(dict(event_id=f"EV_{year}_{kind}", event_name=name,
                event_type=kind, date_start=date(year, *start).isoformat(), date_end=date(year, *end).isoformat(),
                recurrence_rule="resolved_annual", geographic_scope="global", scope_id="",
                known_at=_instant(date(year-1, 1, 1)), is_active="true"))
    if config.profile == "seasonal_behavior":
        for year in range(config.start_date.year, config.end_date.year+1):
            for i, store in enumerate(tables["stores.csv"]):
                start = date(year, 10, 10) + timedelta(days=i % 8)
                category = next((o["product_id"].split("_")[1] for o in tables["product_offerings.csv"] if o["store_id"] == store["store_id"]), None)
                if category is None:
                    continue
                promo = dict(promotion_id=f"PROMO_{year}_{store['store_id']}", store_id=store["store_id"],
                    category_id=f"CAT_{category}", date_start=start.isoformat(),
                    date_end=(start+timedelta(days=4)).isoformat(), discount_pct="10",
                    known_at=_instant(start-timedelta(days=14)))
                tables["promotions.csv"].append(promo)
                tables["seasonal_events.csv"].append(dict(event_id=promo["promotion_id"],
                    event_name="Neighborhood Savings Week", event_type="store_campaign",
                    date_start=promo["date_start"], date_end=promo["date_end"], recurrence_rule="none",
                    geographic_scope="store", scope_id=store["store_id"], known_at=promo["known_at"], is_active="true"))
        # A local, explicitly configured event with no uplift in the simulation.
        middle = config.start_date + (config.end_date-config.start_date)//2
        tables["seasonal_events.csv"].append(dict(event_id="EV_local_market_day", event_name="Community Market Day",
            event_type="community_market", date_start=middle.isoformat(), date_end=middle.isoformat(),
            recurrence_rule="none", geographic_scope="area", scope_id=tables["areas.csv"][0]["area_id"],
            known_at=_instant(middle-timedelta(days=14)), is_active="true"))


def _season_factor(day: date, category: str, store: dict, events: list[dict], promotions: list[dict]) -> tuple[float, str]:
    factor = 1.0
    for event in events:
        if not event["date_start"] <= day.isoformat() <= event["date_end"]:
            continue
        # These are assumptions encoded in source events, never inferred target labels.
        if event["event_type"] == "ber_months" and category == "CAT_10":
            factor *= 1.4
        if event["event_type"] == "christmas":
            factor *= 2.4 if category in {"CAT_09", "CAT_10"} else .85 if category == "CAT_06" else 1.0
        if event["event_type"] == "valentines" and category in {"CAT_09", "CAT_10"}:
            factor *= 1.8
    promo_id = ""
    for promo in promotions:
        if promo["store_id"] == store["store_id"] and promo["category_id"] == category and promo["date_start"] <= day.isoformat() <= promo["date_end"]:
            factor *= 1.25
            promo_id = promo["promotion_id"]
    return factor, promo_id


def _sales(config: GenerationConfig, tables: dict[str, list[dict]]) -> tuple[list[dict], dict]:
    rng = np.random.default_rng(config.seed)
    products = {p["variant_id"]: p for p in tables["products.csv"]}
    areas = {a["area_id"]: a for a in tables["areas.csv"]}
    offerings = {s["store_id"]: [o for o in tables["product_offerings.csv"] if o["store_id"] == s["store_id"]] for s in tables["stores.csv"]}
    clean: list[dict] = []
    observations = Counter()
    days = (config.end_date-config.start_date).days + 1
    for d in range(days):
        day = config.start_date+timedelta(days=d)
        for s, store in enumerate(tables["stores.csv"]):
            offered = offerings[store["store_id"]]
            categories = sorted({products[o["variant_id"]]["category_id"] for o in offered})
            closed = str(day.weekday()) == store["closed_weekday"]
            not_started = day.isoformat() < store["active_from"]
            states = {}
            for c, category in enumerate(categories):
                mode = "complete"
                if config.profile == "reporting_challenges" and c == 0 and not closed and not not_started:
                    if d % 47 == 3:
                        mode = "missing"
                    elif d % 41 == 4:
                        mode = "partial"
                    elif d % 43 == 5:
                        mode = "unknown"
                    elif d % 37 == 7:
                        mode = "stockout"
                states[category] = mode
                observations[mode] += 1
                if mode == "missing":
                    continue
                coverage_known = day+timedelta(days=4) if config.profile == "reporting_challenges" and d % 31 == 9 else day
                if coverage_known != day:
                    observations["late_coverage"] += 1
                tables["coverage.csv"].append(dict(store_id=store["store_id"], category_id=category,
                    date=day.isoformat(), participation_status="not_started" if not_started else "active",
                    reporting_status="unknown" if not_started or mode == "unknown" else "partial" if mode == "partial" else "complete",
                    operating_status="unknown" if not_started else "closed" if closed else "open",
                    availability_status="unknown" if not_started or closed else "stockout" if mode == "stockout" else "available",
                    known_at=_instant(coverage_known, 23, 59), coverage_source="synthetic_generator"))
            for k, offering in enumerate(offered):
                product = products[offering["variant_id"]]
                category = product["category_id"]
                rate = PRODUCT_LIBRARY[int(category.split("_")[1])-1][4]
                weekly = 1.25 if day.weekday() >= 5 else .9
                monthly = 1 + .12*math.sin(day.month*math.pi/6)
                trend = 1 + .15*d/max(days-1, 1)
                # Draw latent quantities for all slots, even censored/inactive ones.
                base = int(rng.poisson(rate*float(store["scale"])*weekly*monthly*trend))
                rounding, channel_draw = rng.random(2)
                if not offering["effective_from"] <= day.isoformat() <= offering["effective_until"] or closed:
                    continue
                mode = states[category]
                if mode == "stockout":
                    tables["inventory_daily.csv"].append(dict(store_id=store["store_id"], product_id=product["product_id"],
                        variant_id=product["variant_id"], date=day.isoformat(), stock_units="0",
                        availability_status="stockout", known_at=_instant(day, 7)))
                    continue
                multiplier, promo_id = 1.0, ""
                if config.profile == "geographic_patterns":
                    area_index = int(store["store_area_id"].split("_")[1])-1
                    multiplier = (.5, 1.0, 1.6, 2.0)[(area_index+int(category[-2:])) % 4]
                elif config.profile == "seasonal_behavior":
                    multiplier, promo_id = _season_factor(day, category, store, tables["seasonal_events.csv"], tables["promotions.csv"])
                    # Persistent shift, a source-generating assumption rather than a learned feature.
                    if d >= days*2//3 and category == "CAT_03":
                        multiplier *= 1.3
                quantity = int(math.floor(base*multiplier+rounding))
                if not quantity:
                    continue
                area = areas[store["store_area_id"]]
                item = f"SYN_{d:04d}_{s:03d}_{k:02d}"
                row = dict(transaction_datetime=_instant(day, 12+(k % 6)), known_at=_instant(day, 19),
                    transaction_id=item, transaction_item_id=f"{item}_L1", transaction_status="completed",
                    store_id=store["store_id"], city=area["city"], barangay=area["barangay"],
                    product_id=product["product_id"], variant_id=product["variant_id"], category_id=category,
                    quantity=str(quantity), unit_label=product["unit_label"],
                    sales_channel="online" if channel_draw < .28 else "pos",
                    unit_price=f"{float(product['unit_price'])*(1+.025*(s % 5))*(.9 if promo_id else 1):.2f}",
                    currency="PHP", promotion_id=promo_id)
                clean.append(row)
                # Preserve missing/partial observation separately from realized sales.
                if mode == "missing" or mode == "partial" and k % 2:
                    observations["unreported_sale_lines"] += 1
                else:
                    tables["transactions.csv"].append(row.copy())
    return clean, dict(observations)


def _mutate(config: GenerationConfig, rows: list[dict]) -> tuple[dict, list[dict]]:
    if len(rows) < 36:
        raise ValueError("reporting_challenges needs at least 36 observed sale lines; use a longer date range")
    rng = np.random.default_rng(np.random.SeedSequence([config.seed, 701]))
    kinds = ("exact_duplicates", "conflicting_duplicates", "cancellations", "voids", "invalid_quantities", "missing_product_keys", "unsupported_statuses", "reviewed_aliases", "late_transactions")
    count = max(4, min(20, len(rows)//500)) if rows else 0
    count = min(count, len(rows)//len(kinds))
    selected = iter(rng.permutation(len(rows)).tolist())
    counts: Counter = Counter()
    ledger = []
    for kind in kinds:
        for n in range(count):
            index = next(selected)
            row = rows[index]
            original = row.copy()
            if kind == "exact_duplicates":
                rows.append(row.copy())
            elif kind == "conflicting_duplicates":
                rows.append({**row, "quantity": str(int(row["quantity"])+3)})
            elif kind in {"cancellations", "voids", "unsupported_statuses"}:
                row["transaction_status"] = {"cancellations": "cancelled", "voids": "voided", "unsupported_statuses": "pending_review"}[kind]
            elif kind == "invalid_quantities":
                row["quantity"] = ("-2", "0", "NaN", "inf")[n % 4]
            elif kind == "missing_product_keys":
                row["product_id"] = ""
            elif kind == "reviewed_aliases":
                row.update(city=" City of Panabo ", barangay=f"Brgy. {row['barangay']}", transaction_status=" COMPLETED ", sales_channel=row["sales_channel"].upper(), unit_label=f" {row['unit_label']} ")
            elif kind == "late_transactions":
                row["known_at"] = (datetime.fromisoformat(row["known_at"])+timedelta(days=5)).isoformat()
            counts[kind] += 1
            ledger.append(dict(mutation=kind, transaction_item_id=row["transaction_item_id"], original=original))
    rng.shuffle(rows)
    counts["shuffled_rows"] = len(rows)
    return dict(counts), ledger


def _interactions(config: GenerationConfig, tables: dict[str, list[dict]]) -> None:
    rng = np.random.default_rng(np.random.SeedSequence([config.seed, 997]))
    profiles = tables["customers_demo.csv"]
    areas = tables["areas.csv"]
    for i, name in enumerate(CUSTOMER_NAMES):
        profiles.append(dict(customer_id=f"CUS_{i+1:04d}", display_name=name,
            area_id=areas[i % len(areas)]["area_id"], preferred_category_id=f"CAT_{i % 12+1:02d}", preference_weight="0.7"))
    for i, row in enumerate(tables["transactions.csv"]):
        if row["sales_channel"] != "online":
            continue
        # Only a fraction of online sales have interaction telemetry; purchases are
        # linked signals, never additional sales targets. Other views/carts do not convert.
        person = profiles[int(rng.integers(len(profiles)))]
        buyer = areas[int(rng.integers(len(areas)))] if rng.random() < .4 else next(a for a in areas if a["area_id"] == person["area_id"])
        tables["order_buyer_areas.csv"].append(dict(transaction_id=row["transaction_id"], store_id=row["store_id"],
            buyer_area_id=buyer["area_id"], known_at=row["known_at"]))
        if rng.random() > .6:
            continue
        purchased = datetime.fromisoformat(row["transaction_datetime"])
        signals = [("view", purchased-timedelta(hours=2)), ("cart", purchased-timedelta(hours=1)), ("purchase", purchased)]
        if i % 5 == 0:
            signals = signals[1:]  # realistic incomplete instrumentation
        for kind, when in signals:
            tables["user_events.csv"].append(dict(event_id=f"UE_{row['transaction_item_id']}_{kind}",
                event_datetime=when.isoformat(), known_at=(when+timedelta(minutes=5)).isoformat(),
                customer_id_hash=person["customer_id"], store_id=row["store_id"], product_id=row["product_id"],
                variant_id=row["variant_id"], event_type=kind,
                transaction_item_id=row["transaction_item_id"] if kind == "purchase" else ""))
        if i % 3 == 0:
            # An unconverted browse/cart pair on the same known offered product.
            for kind, when in [("view", purchased-timedelta(hours=4)), ("cart", purchased-timedelta(hours=3))]:
                tables["user_events.csv"].append(dict(event_id=f"UE_unconverted_{row['transaction_item_id']}_{kind}",
                    event_datetime=when.isoformat(), known_at=(when+timedelta(minutes=5)).isoformat(),
                    customer_id_hash=profiles[(profiles.index(person)+1) % len(profiles)]["customer_id"],
                    store_id=row["store_id"], product_id=row["product_id"], variant_id=row["variant_id"],
                    event_type=kind, transaction_item_id=""))


def generate_bundle(config: GenerationConfig, output: Path | str, *, overwrite: bool = False) -> GenerationResult:
    """Write reproducible input ZIP plus a real-time receipt and separate private oracle.

    Wall-clock creation time belongs to the receipt, not deterministic source bytes.
    Replay to an identical file is allowed; replacing different data requires opt-in.
    """
    from bale_ml.ingestion.input_bundle import validate_input_bundle

    output = Path(output)
    if output.suffix.lower() != ".zip":
        raise ValueError("output must be a .zip path")
    tables = _catalog(config)
    _events(config, tables)
    clean, observation_counts = _sales(config, tables)
    mutation_counts, ledger = {}, []
    if config.profile == "reporting_challenges":
        mutation_counts, ledger = _mutate(config, tables["transactions.csv"])
    if config.profile == "seasonal_behavior":
        _interactions(config, tables)
    elif config.profile == "geographic_patterns":
        # Delivery evidence is independent of optional customer telemetry.
        rng = np.random.default_rng(np.random.SeedSequence([config.seed, 998]))
        for row in tables["transactions.csv"]:
            if row["sales_channel"] == "online" and rng.random() < .8:
                area = tables["areas.csv"][int(rng.integers(len(tables["areas.csv"])))]
                tables["order_buyer_areas.csv"].append(dict(transaction_id=row["transaction_id"], store_id=row["store_id"],
                    buyer_area_id=area["area_id"], known_at=row["known_at"]))
    included = {name: rows for name, rows in tables.items() if rows or name not in OPTIONAL_TABLES}
    payloads = {name: csv_bytes(TABLE_COLUMNS[name], rows) for name, rows in included.items()}
    counts = {name: len(rows) for name, rows in included.items()}
    parameters = {k: v.isoformat() if isinstance(v, date) else v for k, v in asdict(config).items()}
    dataset_id = f"{config.profile}_{config.size}_{config.start_date:%Y%m%d}_{config.end_date:%Y%m%d}_seed{config.seed}"
    report = dict(data_kind="synthetic", notice=SYNTHETIC_NOTICE, dataset_id=dataset_id,
        generator_version=GENERATOR_VERSION, parameters=parameters, row_counts=counts,
        store_count=len(tables["stores.csv"]), product_count=len(tables["products.csv"]),
        category_count=len(tables["categories.csv"]), area_count=len(tables["areas.csv"]),
        mutation_counts=mutation_counts, observation_counts=observation_counts,
        latent_process="shared_poisson_slots_v1", related_profiles=list(GENERATION_PROFILES),
        caveats=["Synthetic assumptions, not measured store sales or evidence of citywide demand.",
            "Profiles share IDs and latent draws; they are related experiments, not independent datasets.",
            "Missing, partial, closed, inactive and stockout observations must not become true zeros.",
            "Tiny mode cannot validate annual seasonality.",
            "Season and geography multipliers are configured assumptions, not measured causal effects.",
            "Customer signals cover only some online sales; purchases must not be counted twice.",
            "Back-to-school omitted until verified year-specific school dates are configured."],
        geography_source=REGISTRY_SOURCE, geography_checked_on=REGISTRY_CHECKED_ON,
        seasonal_effect_assumptions={"christmas_snacks_gifts": 2.4, "christmas_school": .85,
            "valentines_snacks_gifts": 1.8, "ber_months_gifts": 1.4, "community_market": 1.0})
    payloads["generation_report.json"] = json_bytes(report)
    # Fingerprint implementation bytes, so changed code cannot masquerade as the same generator.
    implementation = hashlib.sha256(Path(__file__).read_bytes()+Path(__file__).with_name("catalog.py").read_bytes()
        + Path(__file__).parents[1].joinpath("contracts/input.py").read_bytes()).hexdigest()
    manifest = dict(schema_version=INPUT_SCHEMA_VERSION, dataset_id=dataset_id, data_kind="synthetic",
        notice=SYNTHETIC_NOTICE, timezone="Asia/Manila", start_date=config.start_date.isoformat(),
        end_date=config.end_date.isoformat(), seed=config.seed, generation_profile=config.profile,
        generation_size=config.size, generator_version=GENERATOR_VERSION, generator_code_sha256=implementation,
        random_engine="numpy.PCG64", numpy_version=np.__version__, geography_basis="store_origin",
        unit_policy="sellable_packages_items_not_mass", present_optional_tables=sorted(set(included) & OPTIONAL_TABLES),
        absent_optional_tables=sorted(OPTIONAL_TABLES-set(included)),
        wall_clock_provenance="external_generation_receipt", files={name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()})
    payloads["dataset_manifest.json"] = json_bytes(manifest)
    stream = io.BytesIO()
    # Fixed entry order/metadata and compression level make ZIP replay deterministic
    # within the same NumPy/zlib environment; payload digests do not depend on zlib.
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(payloads.items()):
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compresslevel=6)
    archive_bytes = stream.getvalue()
    validate_input_bundle(archive_bytes, check_generated_integrity=True)
    _write(output, archive_bytes, overwrite)
    private_truth = None
    if config.profile == "reporting_challenges":
        private_truth = output.with_name(output.stem+"_private_truth")
        _write(private_truth/"realized_sales_before_reporting_mutations.csv", csv_bytes(TABLE_COLUMNS["transactions.csv"], clean), overwrite)
        _write(private_truth/"mutation_ledger.json", json_bytes(dict(data_kind="synthetic", dataset_id=dataset_id,
            visibility="private_generator_validation_only", mutations=ledger, observation_counts=observation_counts)), overwrite)
    receipt = output.with_suffix(".receipt.json")
    checksum = hashlib.sha256(archive_bytes).hexdigest()
    _write(receipt, json_bytes(dict(dataset_id=dataset_id, data_kind="synthetic", notice=SYNTHETIC_NOTICE,
        generated_at_utc=datetime.now(timezone.utc).isoformat(), archive_sha256=checksum,
        generator_version=GENERATOR_VERSION, private_truth_written=private_truth is not None)), True)
    return GenerationResult(output, dataset_id, counts, checksum, receipt, private_truth)
