"""Date-indexed observations that preserve censorship and fixed issuance cohorts."""

from collections import defaultdict
from datetime import timedelta
import hashlib
import json

import pandas as pd

from bale_ml.cleaning.common import active, calendar_date, frame, history_end
from bale_ml.cleaning.snapshot import CleanSnapshot

PANEL_COLUMNS = ("store_id", "area_id", "category_id", "product_id", "variant_id", "date", "units", "recorded_units", "observation_status", "unit_label", "cohort_id", "expected_members", "observed_members")
SCOPE_KEYS = {"area_category": ("area_id", "category_id"),
    "store_category": ("store_id", "category_id"),
    "store_product": ("store_id", "product_id", "variant_id")}
OBSERVED = frozenset({"observed", "observed_zero"})


def build_daily_panels(snapshot: CleanSnapshot) -> dict[str, pd.DataFrame]:
    """Only observed/observed_zero rows have numerical targets; all other units are NA.

    recorded_units is an audit subtotal of known accepted sales, never a substitute
    for an unknown target. Area/category cohorts are fixed within each issuance.
    """
    t = snapshot.tables
    start = calendar_date(snapshot.manifest["start_date"])
    end = min(calendar_date(snapshot.manifest["end_date"]), history_end(snapshot.issue_time))
    days = [start+timedelta(days=i) for i in range(max(0, (end-start).days+1))]
    stores = {r["store_id"]: r for r in t["stores.csv"]}
    products = {(r["product_id"], r["variant_id"]): r for r in t["products.csv"]}
    coverage = {(r["store_id"], r["category_id"], r["date"]): r for r in t["coverage.csv"]}
    offer_lookup = defaultdict(list)
    category_products = defaultdict(set)
    for row in t["product_offerings.csv"]:
        product = products[(row["product_id"], row["variant_id"])]
        key = row["store_id"], row["product_id"], row["variant_id"]
        offer_lookup[key].append(row)
        category_products[(row["store_id"], product["category_id"])].add(key)
    group_pairs = set(category_products) | {(r["store_id"], r["category_id"]) for r in t["coverage.csv"]}
    sales_category, sales_product = defaultdict(float), defaultdict(float)
    for row in t["transactions.csv"]:
        group_pairs.add((row["store_id"], row["category_id"]))
        key = row["store_id"], row["product_id"], row["variant_id"]
        category_products[(row["store_id"], row["category_id"])].add(key)
        sales_category[(row["store_id"], row["category_id"], row["date"])] += row["quantity"]
        sales_product[(*key, row["date"])] += row["quantity"]
    # A quarantined line may be the only evidence that a scoped series existed.
    for row in snapshot.blocked:
        if row["store_id"] in stores and row["category_id"] in {r["category_id"] for r in t["categories.csv"]}:
            group_pairs.add((row["store_id"], row["category_id"]))
    blocks = defaultdict(set)
    for row in snapshot.blocked:
        blocks[(row["store_id"], row["category_id"])].add(row["date"])
    stockout_category, stockout_product = set(), set()
    for row in t["inventory_daily.csv"]:
        if row["availability_status"] == "stockout" or row["stock_units"] == 0:
            product = products[(row["product_id"], row["variant_id"])]
            stockout_category.add((row["store_id"], product["category_id"], row["date"]))
            stockout_product.add((row["store_id"], row["product_id"], row["variant_id"], row["date"]))
    assortment_supplied = "product_offerings.csv" in snapshot.manifest.get("files", {})

    def offered(key, day):
        product = products[(key[1], key[2])]
        return active(product, day) and any(row["status"] == "active" and active(row, day, "effective_from", "effective_until") for row in offer_lookup[key])

    def status(sid, category, day):
        if snapshot.audit["global_block"]:
            return "quarantined_source"
        if None in blocks[(sid, category)] or day in blocks[(sid, category)]:
            return "quarantined_source"
        store = stores[sid]
        if store.get("active_from") and day < calendar_date(store["active_from"]):
            return "not_started"
        if store.get("active_until") and day > calendar_date(store["active_until"]):
            return "ended"
        cov = coverage.get((sid, category, day))
        if cov is None:
            return "missing_report"
        if cov["participation_status"] != "active":
            return cov["participation_status"]
        if cov["operating_status"] == "closed":
            return "closed"
        if cov["operating_status"] != "open":
            return "operating_unknown"
        if cov["availability_status"] == "stockout" or (sid, category, day) in stockout_category:
            return "stockout"
        if cov["reporting_status"] != "complete":
            return "partial_report" if cov["reporting_status"] == "partial" else "unknown_report"
        if cov["availability_status"] != "available":
            return "availability_unknown"
        if assortment_supplied and not any(offered(key, day) for key in category_products[(sid, category)]):
            return "not_offered" if any(offer_lookup[key] for key in category_products[(sid, category)]) else "offering_unknown"
        return "observed"

    store_rows, product_rows = [], []
    for sid, category in sorted(group_pairs):
        if sid not in stores:
            continue
        area = stores[sid]["store_area_id"]
        for day in days:
            state = status(sid, category, day)
            recorded = sales_category[(sid, category, day)]
            if state == "observed" and recorded == 0:
                state = "observed_zero"
            store_rows.append(dict(store_id=sid, area_id=area, category_id=category, product_id=None,
                variant_id=None, date=day, units=recorded if state in OBSERVED else None, recorded_units=recorded,
                observation_status=state, unit_label="sellable_item_units", cohort_id=sid,
                expected_members=1, observed_members=int(state in OBSERVED)))
            for key in sorted(category_products[(sid, category)]):
                product = products[(key[1], key[2])]
                pstate = state
                # Explicit scope rules are not inherited from positive category totals.
                if not assortment_supplied:
                    pstate = "offering_unknown"
                elif not offered(key, day) and pstate not in {"quarantined_source", "not_started", "ended"}:
                    pstate = "not_offered"
                elif (*key, day) in stockout_product:
                    pstate = "stockout"
                observed = sales_product[(*key, day)]
                if pstate in OBSERVED:
                    pstate = "observed" if observed > 0 else "observed_zero"
                product_rows.append(dict(store_id=sid, area_id=area, category_id=category, product_id=key[1],
                    variant_id=key[2], date=day, units=observed if pstate in OBSERVED else None,
                    recorded_units=observed, observation_status=pstate, unit_label=product["unit_label"],
                    cohort_id=sid, expected_members=1, observed_members=int(pstate in OBSERVED)))
    # Fix the participating-store cohort at issuance. New/changed cohorts must be
    # evaluated on their own snapshot, not silently mixed into historical totals.
    area_members = defaultdict(list)
    for sid, category in sorted(group_pairs):
        if sid in stores and active(stores[sid], end):
            area_members[(stores[sid]["store_area_id"], category)].append(sid)
    store_lookup = {(r["store_id"], r["category_id"], r["date"]): r for r in store_rows}
    area_rows = []
    for (area, category), members in sorted(area_members.items()):
        cohort = hashlib.sha256(json.dumps(members, separators=(",", ":")).encode()).hexdigest()[:16]
        for day in days:
            observations = [store_lookup[sid, category, day] for sid in members]
            known = sum(row["observation_status"] in OBSERVED for row in observations)
            recorded = sum(row["recorded_units"] for row in observations)
            complete = known == len(members)
            units = sum(row["units"] for row in observations) if complete else None
            state = ("observed" if units else "observed_zero") if complete else "incomplete_group"
            area_rows.append(dict(store_id=None, area_id=area, category_id=category, product_id=None,
                variant_id=None, date=day, units=units, recorded_units=recorded,
                observation_status=state, unit_label="sellable_item_units", cohort_id=cohort,
                expected_members=len(members), observed_members=known,
                limitation_codes=";".join(sorted({row["observation_status"] for row in observations if row["observation_status"] not in OBSERVED}))))
    return {"area_category": frame(area_rows, PANEL_COLUMNS), "store_category": frame(store_rows, PANEL_COLUMNS),
        "store_product": frame(product_rows, PANEL_COLUMNS)}
