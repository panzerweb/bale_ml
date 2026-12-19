"""Snapshot raw facts at issuance before deduplication, normalization and quarantine."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import json
import math

import pandas as pd

from bale_ml.ingestion.input_bundle import InputBundle
from .common import active, barangay, calendar_date, city, frame, instant, issue_timestamp, label, text, unit

TRANSACTION_COLUMNS = ("store_id", "area_id", "category_id", "product_id", "variant_id", "date", "quantity", "event_time", "known_at", "transaction_id", "transaction_item_id", "sales_channel", "unit_label")
IDENTITY = ("sales_channel", "store_id", "transaction_id", "transaction_item_id")


@dataclass(slots=True)
class CleanSnapshot:
    manifest: dict
    issue_time: pd.Timestamp
    tables: dict[str, list[dict]]
    transactions: pd.DataFrame
    quarantine: pd.DataFrame
    duplicates: pd.DataFrame
    excluded: pd.DataFrame
    blocked: list[dict]
    audit: dict


def clean_snapshot(bundle: InputBundle, issue_time: datetime, *, source_timezone: str | None = None,
                   barangay_aliases: dict[tuple[str, str], str] | None = None) -> CleanSnapshot:
    """Keep only knowable facts. Conflicting versions are never resolved by row order.

    Metadata without known_at is an explicitly recorded static-source assumption.
    Invalid knowledge timestamps cannot be safely placed in time and are quarantined.
    """
    issue = issue_timestamp(issue_time)
    if source_timezone is not None:
        try:
            ZoneInfo(source_timezone)
        except ZoneInfoNotFoundError as error:
            raise ValueError("Unknown source timezone") from error
    quarantined, duplicates, excluded, blocked = [], [], [], []
    counts = {name: Counter(input_rows=len(rows)) for name, rows in bundle.tables.items()}
    static_tables = set()
    products = {}
    aliases = {(city(c), barangay(b)): barangay(target) for (c, b), target in (barangay_aliases or {}).items()}

    def record(name, source_row, raw, reason, destination=quarantined):
        destination.append(dict(table=name, source_row=source_row, reason=reason,
            raw_json=json.dumps(raw, ensure_ascii=False, sort_keys=True)))

    def block(raw, reason, day=None, category=None):
        inferred = products.get((text(raw.get("product_id")), text(raw.get("variant_id"))), {}).get("category_id")
        blocked.append(dict(store_id=text(raw.get("store_id")), category_id=category or text(raw.get("category_id")),
            product_id=text(raw.get("product_id")), variant_id=text(raw.get("variant_id")),
            date=day, reason=reason))
        if not blocked[-1]["category_id"] and inferred:
            blocked[-1]["category_id"] = inferred

    def visible(name, *, static=False):
        for index, raw in enumerate(bundle.tables.get(name, []), 2):
            row = {key: text(value) for key, value in raw.items()}
            if "known_at" not in row and static:
                static_tables.add(name)
                row["known_at"] = None
            else:
                try:
                    row["known_at"] = instant(row.get("known_at", ""), source_timezone)
                except (ValueError, TypeError, OverflowError):
                    record(name, index, raw, "invalid_known_at")
                    if name in {"transactions.csv", "coverage.csv", "inventory_daily.csv"}:
                        block(raw, "invalid_known_at")
                    continue
                if row["known_at"] > issue:
                    counts[name]["deferred_future_knowledge"] += 1
                    continue
            counts[name]["visible_rows"] += 1
            yield index, raw, row

    def deduplicate(name, records, keys):
        by_identity = defaultdict(list)
        for index, raw, row in records:
            by_identity[tuple(row.get(key, "") for key in keys)].append((index, raw, row))
        result = []
        for identity, group in by_identity.items():
            if not all(identity):
                for index, raw, row in group:
                    record(name, index, raw, "empty_identity")
                    if name in {"transactions.csv", "coverage.csv", "inventory_daily.csv"}:
                        block(row, "empty_identity", row.get("date"))
                continue
            versions = defaultdict(list)
            for record_ in group:
                # Knowledge receipt times alone do not create different business facts.
                facts = tuple(sorted((k, str(v)) for k, v in record_[2].items() if k not in {"known_at", "source_row"}))
                versions[facts].append(record_)
            if len(versions) > 1:
                for index, raw, row in group:
                    record(name, index, raw, "conflicting_duplicate")
                    if name in {"transactions.csv", "coverage.csv", "inventory_daily.csv"}:
                        block(row, "conflicting_duplicate", row.get("date"))
                continue
            ordered = sorted(group, key=lambda r: (str(r[2].get("known_at") or ""), r[0]))
            result.append(ordered[0])
            for index, raw, row in ordered[1:]:
                record(name, index, raw, "exact_duplicate", duplicates)
        return result

    tables = {}
    for name, keys in (("areas.csv", ("area_id",)), ("categories.csv", ("category_id",)),
                       ("stores.csv", ("store_id",)), ("products.csv", ("product_id", "variant_id"))):
        valid = []
        for index, raw, row in visible(name, static=True):
            try:
                if name in {"stores.csv", "products.csv"} and not row.get("active_from"):
                    raise ValueError("Missing active_from")
                if name == "products.csv":
                    row["unit_label"] = unit(row["unit_label"])
                    if not row["unit_label"]:
                        raise ValueError("Missing catalog unit")
                for key in ("active_from", "active_until"):
                    if row.get(key):
                        calendar_date(row[key])
                valid.append((index, raw, row))
            except ValueError:
                record(name, index, raw, "invalid_active_date")
        tables[name] = [row for _, _, row in deduplicate(name, valid, keys)]
    areas = {r["area_id"]: r for r in tables["areas.csv"]}
    categories = {r["category_id"]: r for r in tables["categories.csv"]}
    stores = {r["store_id"]: r for r in tables["stores.csv"]}
    products = {(r["product_id"], r["variant_id"]): r for r in tables["products.csv"]}
    if any(r["store_area_id"] not in areas for r in stores.values()):
        raise ValueError("A visible store references an unavailable or ambiguous area")
    if any(r["category_id"] not in categories for r in products.values()):
        raise ValueError("A visible product references an unavailable or ambiguous category")

    def references(row, *, product=False):
        if row.get("store_id") not in stores:
            return "unknown_store"
        if product:
            item = products.get((row.get("product_id"), row.get("variant_id")))
            if item is None:
                return "unknown_product_variant"
            if row.get("category_id") and row["category_id"] != item["category_id"]:
                return "category_mismatch"
        elif row.get("category_id") and row["category_id"] not in categories:
            return "unknown_category"
        return ""

    offerings = []
    for index, raw, row in visible("product_offerings.csv"):
        try:
            reason = references(row, product=True)
            if reason:
                raise ValueError(reason)
            calendar_date(row["effective_from"])
            if row["effective_until"]:
                if calendar_date(row["effective_until"]) < calendar_date(row["effective_from"]):
                    raise ValueError("invalid_offering_period")
            row["status"] = label(row["status"])
            if row["status"] not in {"active", "inactive", "discontinued"}:
                raise ValueError("unsupported_offering_status")
            offerings.append((index, raw, row))
        except ValueError as error:
            record("product_offerings.csv", index, raw, str(error))
            block(row, "invalid_offering", category=products.get((row.get("product_id"), row.get("variant_id")), {}).get("category_id"))
    offerings = deduplicate("product_offerings.csv", offerings, ("store_id", "product_id", "variant_id", "effective_from"))
    # Overlapping contradictory offering periods are ambiguous, not last-row-wins.
    ambiguous = set()
    grouped_offerings = defaultdict(list)
    for index, raw, row in offerings:
        grouped_offerings[(row["store_id"], row["product_id"], row["variant_id"])].append((index, raw, row))
    for group in grouped_offerings.values():
        for i, (index, raw, row) in enumerate(group):
            for other_index, other_raw, other in group[i+1:]:
                if max(row["effective_from"], other["effective_from"]) <= min(row["effective_until"] or "9999-12-31", other["effective_until"] or "9999-12-31") and row["status"] != other["status"]:
                    ambiguous.update((index, other_index))
    for index, raw, row in offerings:
        if index in ambiguous:
            record("product_offerings.csv", index, raw, "ambiguous_offering_period")
            block(row, "ambiguous_offering_period", category=products[(row["product_id"], row["variant_id"])]["category_id"])
    tables["product_offerings.csv"] = [row for index, _, row in offerings if index not in ambiguous]
    offer_lookup = defaultdict(list)
    for row in tables["product_offerings.csv"]:
        offer_lookup[(row["store_id"], row["product_id"], row["variant_id"])].append(row)

    def offering_status(row, day):
        if "product_offerings.csv" not in bundle.tables:
            return True  # Catalog-valid positives may survive; product panels still refuse unknown assortment.
        return any(o["status"] == "active" and active(o, day, "effective_from", "effective_until") for o in offer_lookup.get((row["store_id"], row["product_id"], row["variant_id"]), []))

    transactions = []
    for index, raw, row in visible("transactions.csv"):
        reasons = []
        row["transaction_status"] = {"canceled": "cancelled"}.get(label(row["transaction_status"]), label(row["transaction_status"]))
        row["sales_channel"] = label(row["sales_channel"])
        row["unit_label"] = unit(row["unit_label"])
        if row.get("currency"):
            row["currency"] = row["currency"].upper()
        try:
            row["event_time"] = instant(row.pop("transaction_datetime"), source_timezone)
            row["date"] = row["event_time"].tz_convert("Asia/Manila").date()
            if not calendar_date(bundle.manifest["start_date"]) <= row["date"] <= calendar_date(bundle.manifest["end_date"]):
                reasons.append("outside_source_period")
            if row["known_at"] < row["event_time"]:
                reasons.append("known_before_event")
        except (ValueError, TypeError, OverflowError):
            reasons.append("invalid_event_time")
            row["date"] = None
        try:
            quantity = float(row["quantity"])
            if not math.isfinite(quantity) or quantity <= 0:
                raise ValueError()
            row["quantity"] = quantity
        except (ValueError, TypeError):
            reasons.append("invalid_quantity")
        row["city"] = city(row["city"])
        normalized_area = barangay(row["barangay"])
        row["barangay"] = aliases.get((row["city"], normalized_area), normalized_area)
        reason = references(row, product=True)
        if reason:
            reasons.append(reason)
        if row["transaction_status"] not in {"completed", "cancelled", "voided"}:
            reasons.append("refund_requires_reconciliation" if row["transaction_status"] == "refunded" else "unsupported_status")
        if row["sales_channel"] not in {"pos", "online"}:
            reasons.append("unsupported_channel")
        if not all(row.get(k) for k in (*IDENTITY, "product_id", "variant_id", "category_id")):
            reasons.append("empty_identity")
        product = products.get((row["product_id"], row["variant_id"]))
        store = stores.get(row["store_id"])
        if store:
            row["area_id"] = store["store_area_id"]
            area = areas[row["area_id"]]
            if (row["city"], row["barangay"]) != (city(area["city"]), barangay(area["barangay"])):
                reasons.append("geography_mismatch")
        if product and row.get("date"):
            if row["unit_label"] != label(product["unit_label"]):
                reasons.append("unit_mismatch")
            if not active(product, row["date"]) or store and not active(store, row["date"]):
                reasons.append("inactive_catalog_or_store")
            if not offering_status(row, row["date"]):
                reasons.append("offering_not_active")
        if row.get("currency") and row["currency"].upper() != "PHP":
            reasons.append("unsupported_currency")
        if row.get("unit_price"):
            try:
                price = float(row["unit_price"])
                if not math.isfinite(price) or price <= 0:
                    raise ValueError()
                row["unit_price"] = price
            except ValueError:
                reasons.append("invalid_unit_price")
        row["_reasons"] = tuple(sorted(set(reasons)))
        transactions.append((index, raw, row))
    # Exclude validation annotations from normalized facts, so invalid versions still
    # conflict by actual business fields rather than the order of error detection.
    reasons_by_row = {index: row.pop("_reasons") for index, _, row in transactions}
    transactions = deduplicate("transactions.csv", transactions, IDENTITY)
    order_dates = defaultdict(set)
    for index, _, row in transactions:
        if not reasons_by_row[index] and row["transaction_status"] == "completed" and row["event_time"] <= issue:
            order_dates[row["store_id"], row["transaction_id"]].add(row["date"])
    accepted = []
    for index, raw, row in transactions:
        reasons = reasons_by_row[index]
        if len(order_dates[row.get("store_id"), row.get("transaction_id")]) > 1:
            reasons = (*reasons, "inconsistent_order_completion_dates")
        if reasons:
            record("transactions.csv", index, raw, ";".join(reasons))
            inferred = products.get((row.get("product_id"), row.get("variant_id")), {}).get("category_id")
            block(row, "quarantined_sale", row.get("date"), inferred or row.get("category_id"))
        elif row["transaction_status"] != "completed":
            record("transactions.csv", index, raw, row["transaction_status"], excluded)
        elif row["event_time"] <= issue:
            accepted.append(row)
        else:
            counts["transactions.csv"]["deferred_future_event"] += 1
    tables["transactions.csv"] = accepted

    coverage = []
    allowed = {"participation_status": {"active", "not_started", "ended"}, "reporting_status": {"complete", "partial", "unknown"}, "operating_status": {"open", "closed", "unknown"}, "availability_status": {"available", "stockout", "unknown"}}
    for index, raw, row in visible("coverage.csv"):
        try:
            row["date"] = calendar_date(row["date"])
            for key in allowed:
                row[key] = label(row[key])
            reason = references(row)
            if reason:
                raise ValueError(reason)
            if any(row[key] not in values for key, values in allowed.items()):
                raise ValueError("unsupported_coverage_state")
            if row["known_at"].tz_convert("Asia/Manila").date() < row["date"]:
                raise ValueError("coverage_known_before_day")
            coverage.append((index, raw, row))
        except ValueError as error:
            record("coverage.csv", index, raw, str(error))
            block(row, "invalid_coverage", row.get("date") if isinstance(row.get("date"), date) else None)
    tables["coverage.csv"] = [r for _, _, r in deduplicate("coverage.csv", coverage, ("store_id", "category_id", "date"))]

    inventory = []
    for index, raw, row in visible("inventory_daily.csv"):
        try:
            row["date"] = calendar_date(row["date"])
            reason = references(row, product=True)
            if reason:
                raise ValueError(reason)
            row["stock_units"] = float(row["stock_units"])
            row["availability_status"] = label(row["availability_status"])
            if not math.isfinite(row["stock_units"]) or row["stock_units"] < 0 or row["availability_status"] not in {"available", "stockout", "unknown"}:
                raise ValueError("invalid_inventory")
            if row["availability_status"] == "stockout" and row["stock_units"] != 0:
                raise ValueError("inconsistent_stockout")
            inventory.append((index, raw, row))
        except ValueError as error:
            record("inventory_daily.csv", index, raw, str(error))
            block(row, "invalid_inventory", row.get("date") if isinstance(row.get("date"), date) else None,
                products.get((row.get("product_id"), row.get("variant_id")), {}).get("category_id"))
    tables["inventory_daily.csv"] = [r for _, _, r in deduplicate("inventory_daily.csv", inventory, ("store_id", "product_id", "variant_id", "date"))]

    for name, keys in (("seasonal_events.csv", ("event_id",)), ("promotions.csv", ("promotion_id",))):
        valid = []
        for index, raw, row in visible(name):
            try:
                if calendar_date(row["date_start"]) > calendar_date(row["date_end"]):
                    raise ValueError("invalid_event_period")
                if name == "promotions.csv":
                    if references(row) or not 0 <= float(row["discount_pct"]) <= 100:
                        raise ValueError("invalid_promotion")
                else:
                    scope = row["geographic_scope"]
                    if scope not in {"global", "area", "store"} or row["is_active"] not in {"true", "false"}:
                        raise ValueError("invalid_event_scope_status")
                    if scope == "area" and row.get("scope_id") not in areas or scope == "store" and row.get("scope_id") not in stores:
                        raise ValueError("unknown_event_scope")
                valid.append((index, raw, row))
            except (ValueError, TypeError) as error:
                record(name, index, raw, str(error))
        tables[name] = [r for _, _, r in deduplicate(name, valid, keys)]

    accepted_by_item = {r["transaction_item_id"]: r for r in accepted}
    events = []
    for index, raw, row in visible("user_events.csv"):
        try:
            row["event_time"] = instant(row.pop("event_datetime"), source_timezone)
            row["date"] = row["event_time"].tz_convert("Asia/Manila").date()
            if row["known_at"] < row["event_time"] or row["event_time"] > issue:
                raise ValueError("invalid_interaction_time")
            if references(row, product=True) or not row["customer_id_hash"] or not offering_status(row, row["date"]):
                raise ValueError("invalid_interaction_reference")
            if row["event_type"] not in {"view", "cart", "purchase"}:
                raise ValueError("unsupported_event_type")
            product = products[(row["product_id"], row["variant_id"])]
            if not active(product, row["date"]) or not active(stores[row["store_id"]], row["date"]):
                raise ValueError("interaction_outside_active_period")
            row["category_id"] = product["category_id"]
            row["area_id"] = stores[row["store_id"]]["store_area_id"]
            if row["event_type"] == "purchase":
                sale = accepted_by_item.get(row.get("transaction_item_id"))
                if sale is None or any(row[k] != sale[k] for k in ("store_id", "product_id", "variant_id", "event_time")):
                    raise ValueError("purchase_not_known_completed")
            events.append((index, raw, row))
        except (ValueError, TypeError, OverflowError) as error:
            record("user_events.csv", index, raw, str(error))
    events = deduplicate("user_events.csv", events, ("event_id",))
    purchase_links = Counter(r.get("transaction_item_id") for _, _, r in events if r["event_type"] == "purchase")
    final_events = []
    for index, raw, row in events:
        if row["event_type"] == "purchase" and purchase_links[row.get("transaction_item_id")] > 1:
            record("user_events.csv", index, raw, "duplicate_purchase_link")
        else:
            final_events.append(row)
    tables["user_events.csv"] = final_events
    # Buyer geography is deliberately not a feature/target source for store-origin panels.
    buyers = []
    known_orders = {}
    for sale in accepted:
        key = sale["transaction_id"], sale["store_id"]
        if key not in known_orders or sale["event_time"] > known_orders[key]["event_time"]:
            known_orders[key] = sale
    for index, raw, row in visible("order_buyer_areas.csv"):
        sale = known_orders.get((row["transaction_id"], row["store_id"]))
        if sale is None or row["buyer_area_id"] not in areas or row["known_at"] < sale["event_time"]:
            record("order_buyer_areas.csv", index, raw, "invalid_buyer_area_reference")
        else:
            buyers.append((index, raw, row))
    tables["order_buyer_areas.csv"] = [row for _, _, row in deduplicate("order_buyer_areas.csv", buyers, ("transaction_id", "store_id"))]

    for name in counts:
        counts[name]["quarantined_rows"] = sum(r["table"] == name for r in quarantined)
        counts[name]["duplicate_rows_removed"] = sum(r["table"] == name for r in duplicates)
        counts[name]["excluded_rows"] = sum(r["table"] == name for r in excluded)
        counts[name]["accepted_rows"] = len(tables.get(name, []))
        if name not in tables:
            counts[name]["not_processed_rows"] = len(bundle.tables[name])
    global_block = any(b["store_id"] not in stores or b["category_id"] not in categories for b in blocked)
    audit = dict(tables={name: dict(value) for name, value in counts.items()},
        global_block=global_block, blocked_observations=len(blocked), static_metadata_tables=sorted(static_tables),
        source_timezone_for_naive=source_timezone, behavior_available=bool(final_events),
        limitations=["Static metadata without known_at is treated as a declared immutable registry, not reconstructed historical corrections.",
            "Coverage statements are supplied evidence, not independently audited.",
            "Conflicting visible versions are quarantined; this is not a general event-sourced corrections engine."])
    return CleanSnapshot(dict(bundle.manifest), issue, tables, frame(accepted, TRANSACTION_COLUMNS),
        frame(quarantined, ("table", "source_row", "reason", "raw_json")),
        frame(duplicates, ("table", "source_row", "reason", "raw_json")),
        frame(excluded, ("table", "source_row", "reason", "raw_json")), blocked, audit)
