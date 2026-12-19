"""SO-01–06 read models derived only from accepted records and visible calendars."""
from collections import defaultdict
from datetime import date, timedelta

from bale_ml.panels.daily import OBSERVED


def summarize_history(rows, start, end):
    """Rank recorded sales; partial subtotals are not complete ML observations."""
    expected = (date.fromisoformat(end)-date.fromisoformat(start)).days+1
    if expected <= 0:
        raise ValueError("Historical range is reversed")
    groups = defaultdict(list)
    for row in rows:
        if start <= row["date"] <= end:
            groups[(row["store_id"], row["task_scope"], row["category_id"], row["product_id"], row["variant_id"])].append(row)
    output = []
    for key, items in sorted(groups.items(), key=lambda pair: str(pair[0])):
        complete = sum(r["observation_status"] in OBSERVED for r in items)
        output.append(dict(zip(("store_id", "task_scope", "category_id", "product_id", "variant_id"), key)) |
            dict(recorded_units=sum(r["recorded_units"] for r in items), unit_label=items[0]["unit_label"],
                period_start=start, period_end=end, expected_days=expected, available_days=len(items), complete_days=complete,
                period_complete=complete == expected, limitation_codes=sorted({r["observation_status"] for r in items if r["observation_status"] not in OBSERVED} | ({"outside_source_period"} if len(items) != expected else set()))))
    return sorted(output, key=lambda r: (-r["recorded_units"], r["store_id"], r["category_id"], r["variant_id"] or ""))


def seasonal_history(daily, events, stores):
    output = []
    store_map = {s["store_id"]: s for s in stores}
    for event in events:
        if event["is_active"] != "true":
            continue
        rows = [r for r in daily if event["geographic_scope"] == "global" or
            event["geographic_scope"] == "store" and event["scope_id"] == r["store_id"] or
            event["geographic_scope"] == "area" and event["scope_id"] == store_map[r["store_id"]]["store_area_id"]]
        for row in summarize_history(rows, event["date_start"], event["date_end"]):
            row.update(event_id=event["event_id"], event_type=event["event_type"], event_name=event["event_name"],
                year=int(event["date_start"][:4]), growth_pct=None, comparison_event_id=None)
            output.append(row)
    event_map = {e["event_id"]: e for e in events}
    index = {}
    product_history = defaultdict(list)
    for item in daily:
        if item["task_scope"] == "store_product":
            product_history[item["store_id"], item["category_id"]].append(item)
    signatures = {}
    def assortment(row):
        key = row["store_id"], row["category_id"], row["period_start"], row["period_end"]
        if key not in signatures:
            counts = defaultdict(int)
            for item in product_history[key[:2]]:
                if key[2] <= item["date"] <= key[3] and item["observation_status"] not in {"not_offered", "not_started", "ended", "offering_unknown"}:
                    counts[item["product_id"], item["variant_id"]] += 1
            signatures[key] = sorted(counts.items())
        return signatures[key]
    for row in sorted(output, key=lambda r: (r["year"], r["event_id"])):
        event = event_map[row["event_id"]]
        key = tuple(row[k] for k in ("store_id", "task_scope", "category_id", "product_id", "variant_id", "event_type", "event_name")) + (event["geographic_scope"], event.get("scope_id", ""))
        prior = index.get(key)
        if prior and prior["year"] == row["year"]-1 and prior["period_complete"] and row["period_complete"] and prior["expected_days"] == row["expected_days"] and prior["recorded_units"] > 0:
            if row["task_scope"] != "store_category" or assortment(row) == assortment(prior):
                row.update(growth_pct=100*(row["recorded_units"]-prior["recorded_units"])/prior["recorded_units"], comparison_event_id=prior["event_id"])
            else:
                row["limitation_codes"].append("changed_assortment")
        index[key] = row
    return output


def store_owner_insights(prepared, result=None):
    """Full source-period daily aggregates; no transaction/customer identities escape."""
    snapshot = prepared.snapshot
    daily = []
    for scope in ("store_product", "store_category"):
        for row in prepared.panels[scope].itertuples():
            daily.append(dict(store_id=row.store_id, task_scope=scope, category_id=row.category_id,
                product_id=row.product_id if scope == "store_product" else None,
                variant_id=row.variant_id if scope == "store_product" else None, date=str(row.date),
                recorded_units=float(row.recorded_units), observation_status=row.observation_status, unit_label=row.unit_label))
    # Count distinct orders separately for all/category/product, never add product
    # order counts to derive a category count. Unknown includes quarantined mappings.
    mappings = {(r["store_id"], r["transaction_id"]): r["buyer_area_id"] for r in snapshot.tables["order_buyer_areas.csv"]}
    geo = defaultdict(lambda: dict(recorded_units=0., orders=set()))
    for row in snapshot.tables["transactions.csv"]:
        area = mappings.get((row["store_id"], row["transaction_id"]))
        for scope, category, product, variant in (("all", None, None, None),
            ("store_category", row["category_id"], None, None),
            ("store_product", row["category_id"], row["product_id"], row["variant_id"])):
            key = row["store_id"], str(row["date"]), scope, category, product, variant, area
            item = geo[key]
            item["recorded_units"] += row["quantity"]
            item["orders"].add(row["transaction_id"])
    buyer = [dict(zip(("store_id", "date", "task_scope", "category_id", "product_id", "variant_id", "buyer_area_id"), key)) |
        dict(recorded_units=value["recorded_units"], completed_orders=len(value["orders"])) for key, value in sorted(geo.items(), key=lambda pair: str(pair[0]))]
    contexts = []
    rankings = []
    if result is not None:
        for scope in result.summary["selected_models"]:
            choice = result.summary["selected_models"][scope]
            for row in prepared.features[scope].to_dict("records"):
                contexts.append({k: row[k] for k in ("task_scope", "store_id", "area_id", "category_id", "product_id", "variant_id")} |
                    dict(forecast_date=str(row["forecast_date"]), seasonal_features_used=choice["ablation"] in {"A1", "A2", "A3"},
                        event_ids=[e["event_id"] for e in snapshot.tables["seasonal_events.csv"] if e["is_active"] == "true" and e["date_start"] <= str(row["forecast_date"]) <= e["date_end"] and
                            (e["geographic_scope"] == "global" or e["geographic_scope"] == "store" and e["scope_id"] == row["store_id"] or e["geographic_scope"] == "area" and e["scope_id"] == row["area_id"])]))
        groups = defaultdict(list)
        for row in result.forecasts.to_dict("records"):
            if row["task_scope"] != "area_category":
                groups[tuple(row[k] for k in ("store_id", "task_scope", "category_id", "product_id", "variant_id"))].append(row)
        for key, rows in groups.items():
            complete = len(rows) == 7 and all(r["forecast_status"] == "publishable" for r in rows)
            rankings.append(dict(zip(("store_id", "task_scope", "category_id", "product_id", "variant_id"), key)) |
                dict(seven_day_units=sum(r["predicted_units"] for r in rows) if complete else None,
                    unit_label=rows[0]["unit_label"], published_days=sum(r["forecast_status"] == "publishable" for r in rows), rank=None))
        ranks = defaultdict(int)
        rankings.sort(key=lambda r: (r["store_id"], r["task_scope"], -(r["seven_day_units"] if r["seven_day_units"] is not None else -1), r["category_id"], r["variant_id"] or ""))
        for row in rankings:
            if row["seven_day_units"] is not None:
                key = row["store_id"], row["task_scope"]
                ranks[key] += 1
                row["rank"] = ranks[key]
    return dict(source_start_date=snapshot.manifest["start_date"], source_end_date=min(snapshot.manifest["end_date"], str(snapshot.issue_time.date())),
        daily_sales=daily, seasonal_sales=seasonal_history(daily, snapshot.tables["seasonal_events.csv"], snapshot.tables["stores.csv"]),
        buyer_sales=buyer, forecast_context=contexts, forecast_rankings=rankings,
        selection_policy="trained_models_validation_MAE", geography_basis="buyer_delivery",
        limitations=["Recorded accepted sales are lower bounds when reporting is incomplete; stockouts do not measure unmet demand.",
            "Completed orders count distinct orders with accepted completed lines matching the filter; product/category counts overlap.",
            "Unknown delivery areas are never inferred from store location. Category and all-store quantities count sellable items, not physical mass."])
