"""Raw, issue-time feature rows. No encoders, imputers or models are fitted here."""

from collections import Counter, defaultdict
from datetime import date, timedelta
import math

import pandas as pd

from bale_ml.cleaning.common import active, calendar_date, frame, history_end
from bale_ml.cleaning.snapshot import CleanSnapshot
from bale_ml.panels.daily import SCOPE_KEYS

FEATURE_VERSION = "issue-snapshot-features-v3.0.0"
FAMILIES = {
    "historical": ("sales_lag_1", "sales_lag_7", "sales_lag_14", "sales_lag_28", "sales_roll_mean_7", "sales_roll_mean_28", "sales_roll_std_28", "sales_trend_7_vs_28", "history_known_days_7", "history_known_days_28", "history_age_days"),
    "calendar": ("day_of_week", "month", "week_of_year", "is_weekend", "horizon_day"),
    "seasons": ("is_ber_months", "is_christmas_season", "is_valentines_season", "is_halloween", "is_undas", "is_store_campaign", "is_area_event", "days_until_christmas", "days_until_valentines"),
    "geography": ("area_category_roll_7", "area_category_roll_28", "area_share_of_category_28", "area_expected_stores"),
    "behavior": ("views_7d", "carts_7d", "purchases_28d", "cart_to_purchase_28d", "repeat_purchase_rate_28d", "behavior_available"),
    "retail": ("known_discount_pct",),
}


def feature_dictionary() -> list[dict]:
    descriptions = {
        "sales_lag_1": "Units on history_end, not on an unobserved future date.",
        "sales_lag_7": "Units six calendar days before history_end (lag 7 for the first next-day target).",
        "sales_lag_14": "Units thirteen calendar days before history_end.",
        "sales_lag_28": "Units twenty-seven calendar days before history_end.",
        "sales_roll_mean_7": "Mean of the seven calendar days ending at history_end; null unless all seven targets are observed.",
        "sales_roll_mean_28": "Mean of the 28 calendar days ending at history_end; null unless all 28 targets are observed.",
        "sales_roll_std_28": "Population standard deviation of a complete 28-calendar-day window.",
        "sales_trend_7_vs_28": "Seven-day mean minus 28-day mean, only when both are available.",
        "history_age_days": "Calendar days between issuance day and the history anchor; stale history must be assessed before publishing forecasts.",
        "cart_to_purchase_28d": "Logged purchase signals / logged cart signals over 28 historical days; null for zero carts, not proven conversion probability.",
        "repeat_purchase_rate_28d": "Fraction of logged purchasing profiles with at least two linked purchases in the 28-day scoped window.",
        "area_share_of_category_28": "Area/category historical mean / sum of comparable participating-area means; null if any area window is incomplete or denominator is zero.",
        "known_discount_pct": "Maximum explicitly known matching scheduled category discount for this target date; absent evidence is null.",
        "behavior_available": "One only when valid, visible historical telemetry exists; missing optional input is unavailable, not invented zero activity.",
        "days_until_christmas": "Days to next Dec 25 in a year with a known Christmas calendar definition.",
        "days_until_valentines": "Days to next Feb 14 in a year with a known Valentine calendar definition.",
    }
    dictionary = []
    for family, columns in FAMILIES.items():
        for name in columns:
            dictionary.append(dict(name=name, family=family, version=FEATURE_VERSION,
                description=descriptions.get(name, f"{name.replace('_', ' ')} computed from the fixed issue snapshot."),
                knowledge_rule="known_at <= issue_time; event dates <= history_end for historical aggregates",
                missing_policy="null, never silently replaced with zero; learned preprocessing belongs inside Phase 4 training folds"))
    return dictionary


def _finite(value):
    return value is not None and math.isfinite(float(value))


def _window(history, anchor, size):
    values = [history.get(anchor-timedelta(days=n)) for n in range(size)]
    valid = [float(value) for value in values if _finite(value)]
    return valid, len(valid) == size


def _history_features(history, anchor):
    seven, complete7 = _window(history, anchor, 7)
    twenty_eight, complete28 = _window(history, anchor, 28)
    mean7 = sum(seven)/7 if complete7 else None
    mean28 = sum(twenty_eight)/28 if complete28 else None
    result = {f"sales_lag_{n}": history.get(anchor-timedelta(days=n-1)) for n in (1, 7, 14, 28)}
    result.update(sales_roll_mean_7=mean7, sales_roll_mean_28=mean28,
        sales_roll_std_28=(sum((v-mean28)**2 for v in twenty_eight)/28)**.5 if complete28 else None,
        sales_trend_7_vs_28=mean7-mean28 if complete7 and complete28 else None,
        history_known_days_7=len(seven), history_known_days_28=len(twenty_eight))
    return result


def _calendar_features(snapshot, identity, target, cohort_stores):
    events = [r for r in snapshot.tables["seasonal_events.csv"] if r["is_active"] == "true"]
    matching = []
    for event in events:
        scope, key = event["geographic_scope"], event.get("scope_id")
        if scope == "global" or scope == "area" and key == identity["area_id"] or scope == "store" and key in cohort_stores:
            if event.get("category_id") and event["category_id"] != identity["category_id"]:
                continue
            if event.get("product_id") and event["product_id"] != identity.get("product_id"):
                continue
            matching.append(event)
    result = {}
    for name, kind in (("is_ber_months", "ber_months"), ("is_christmas_season", "christmas"),
                       ("is_valentines_season", "valentines"), ("is_halloween", "halloween"), ("is_undas", "undas")):
        definitions = [e for e in matching if e["event_type"] == kind and calendar_date(e["date_start"]).year == target.year]
        result[name] = int(any(e["date_start"] <= target.isoformat() <= e["date_end"] for e in definitions)) if definitions else None
    result["is_store_campaign"] = int(any(e["geographic_scope"] == "store" and e["date_start"] <= target.isoformat() <= e["date_end"] for e in matching)) if events else None
    result["is_area_event"] = int(any(e["geographic_scope"] == "area" and e["date_start"] <= target.isoformat() <= e["date_end"] for e in matching)) if events else None
    for name, kind, month, day in (("days_until_christmas", "christmas", 12, 25), ("days_until_valentines", "valentines", 2, 14)):
        dates = [date(calendar_date(e["date_start"]).year, month, day) for e in matching if e["event_type"] == kind]
        future = [d for d in dates if d >= target]
        result[name] = (min(future)-target).days if future else None
    discounts = [float(p["discount_pct"]) for p in snapshot.tables["promotions.csv"] if p["store_id"] in cohort_stores and p["category_id"] == identity["category_id"] and p["date_start"] <= target.isoformat() <= p["date_end"]]
    result["known_discount_pct"] = max(discounts) if discounts else None
    return result


def _behavior(snapshot, anchor):
    counts = {scope: defaultdict(Counter) for scope in SCOPE_KEYS}
    purchasing = {scope: defaultdict(Counter) for scope in SCOPE_KEYS}
    events = [r for r in snapshot.tables["user_events.csv"] if anchor-timedelta(days=27) <= r["date"] <= anchor]
    for row in events:
        for scope, columns in SCOPE_KEYS.items():
            key = tuple(row[col] for col in columns)
            counts[scope][key][row["event_type"]+"_28d"] += 1
            if row["date"] >= anchor-timedelta(days=6):
                counts[scope][key][row["event_type"]+"_7d"] += 1
            if row["event_type"] == "purchase":
                purchasing[scope][key][row["customer_id_hash"]] += 1
    return bool(events), counts, purchasing


def build_issue_features(snapshot: CleanSnapshot, panels: dict[str, pd.DataFrame], *, horizon_days: int = 7) -> dict[str, pd.DataFrame]:
    """Make seven future-date rows per known group, with historical windows frozen at issuance.

    Lags are anchored to history_end for every horizon. No actual future outcomes
    are inserted, and missing observations remain null for fold-safe handling later.
    """
    if horizon_days != 7:
        raise ValueError("Only seven-day feature requests are supported")
    anchor = min(calendar_date(snapshot.manifest["end_date"]), history_end(snapshot.issue_time))
    issue_day = snapshot.issue_time.tz_convert("Asia/Manila").date()
    areas = {r["area_id"]: r for r in snapshot.tables["areas.csv"]}
    stores = {r["store_id"]: r for r in snapshot.tables["stores.csv"]}
    categories = {r["category_id"]: r for r in snapshot.tables["categories.csv"]}
    products = {(r["product_id"], r["variant_id"]): r for r in snapshot.tables["products.csv"]}
    area_history, area_roll, area_members = {}, {}, {}
    for key, group in panels["area_category"].groupby(list(SCOPE_KEYS["area_category"]), sort=True):
        history = dict(zip(group["date"], group["units"]))
        area_history[key] = history
        area_roll[key] = _history_features(history, anchor)
        area_members[key] = {sid for sid in panels["store_category"].loc[(panels["store_category"].area_id == key[0]) & (panels["store_category"].category_id == key[1]), "store_id"] if active(stores[sid], anchor)}
    behavior_available, behavior_counts, purchases = _behavior(snapshot, anchor)
    outputs = {}
    for scope, panel in panels.items():
        rows = []
        for key, group in panel.groupby(list(SCOPE_KEYS[scope]), sort=True):
            identity = group.iloc[-1].to_dict()
            history = dict(zip(group["date"], group["units"]))
            historical = _history_features(history, anchor)
            area_key = identity["area_id"], identity["category_id"]
            geographic = area_roll.get(area_key, {})
            same_category = [r.get("sales_roll_mean_28") for k, r in area_roll.items() if k[1] == area_key[1]]
            denominator = sum(same_category) if same_category and all(_finite(v) for v in same_category) else None
            area_mean = geographic.get("sales_roll_mean_28")
            members = {identity["store_id"]} if scope != "area_category" else area_members.get(area_key, set())
            counts = behavior_counts[scope][key]
            profiles = purchases[scope][key]
            behavior = dict(views_7d=counts["view_7d"] if behavior_available else None,
                carts_7d=counts["cart_7d"] if behavior_available else None,
                purchases_28d=counts["purchase_28d"] if behavior_available else None,
                cart_to_purchase_28d=counts["purchase_28d"]/counts["cart_28d"] if behavior_available and counts["cart_28d"] else None,
                repeat_purchase_rate_28d=sum(n >= 2 for n in profiles.values())/len(profiles) if profiles else None,
                behavior_available=int(behavior_available))
            for horizon in range(1, horizon_days+1):
                target = issue_day+timedelta(days=horizon)
                row = {col: identity.get(col) for col in ("store_id", "area_id", "category_id", "product_id", "variant_id", "unit_label", "cohort_id")}
                row.update(task_scope=scope, issue_time=snapshot.issue_time.isoformat(), history_end=anchor,
                    forecast_date=target, feature_version=FEATURE_VERSION, data_kind=snapshot.manifest["data_kind"],
                    history_age_days=(issue_day-anchor).days,
                    day_of_week=target.weekday(), month=target.month, week_of_year=target.isocalendar().week,
                    is_weekend=int(target.weekday() >= 5), horizon_day=horizon,
                    area_category_roll_7=geographic.get("sales_roll_mean_7"), area_category_roll_28=area_mean,
                    area_share_of_category_28=area_mean/denominator if _finite(area_mean) and denominator and denominator > 0 else None,
                    area_expected_stores=len(area_members.get(area_key, set())),
                    city=areas[identity["area_id"]]["city"], barangay=areas[identity["area_id"]]["barangay"],
                    category_name=categories[identity["category_id"]]["category_name"],
                    store_name=stores[identity["store_id"]]["store_name"] if scope != "area_category" else None,
                    product_name=products[(identity["product_id"], identity["variant_id"])]["product_name"] if scope == "store_product" else None)
                row.update(historical)
                row.update(behavior)
                row.update(_calendar_features(snapshot, identity, target, members))
                rows.append(row)
        empty_columns = ("task_scope", "issue_time", "history_end", "forecast_date", "feature_version", "data_kind",
            "store_id", "area_id", "category_id", "product_id", "variant_id", "unit_label", "cohort_id",
            "city", "barangay", "category_name", "store_name", "product_name",
            *(name for names in FAMILIES.values() for name in names))
        outputs[scope] = frame(rows, empty_columns)
    return outputs
