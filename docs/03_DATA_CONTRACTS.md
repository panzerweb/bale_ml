# Dataset Contracts — `bale-ml-input-v2`

**Current revision:** no new required input columns. Historical recorded subtotals are distinct from nullable model targets; buyer mappings are optional delivery evidence. See [STORE_OWNER_REVISION.md](STORE_OWNER_REVISION.md) for reporting semantics.

## Core principles

One input is **one coherent bundle of linked data tables**, not one unrelated CSV per model. Synthetic and real inputs should share an explicit canonical format, while adapters can translate documented legacy datasets. Each source table carries stable IDs; input metadata reports origin and file hashes. `data_kind` is independent of display names.

All timestamps must be normalized and evaluated with timezone **Asia/Manila**. `event_datetime` or `transaction_datetime` means when an activity occurred; `known_at` means when the system could first have known it. A backtest issued at time `T` must not use facts whose `known_at > T`.

## Input ZIP layout

```text
input_bundle.zip
├── dataset_manifest.json             # required
├── transactions.csv                  # required, one completed/void/cancelled line per record
├── stores.csv                        # required
├── categories.csv                    # required
├── products.csv                      # required product/variant catalog
├── areas.csv                         # required for verified geographic basis
├── coverage.csv                      # required for trustworthy evaluation
├── seasonal_events.csv               # required for season feature experiments
├── product_offerings.csv             # strongly recommended for product-level zeros
├── inventory_daily.csv               # optional stockouts/stock availability
├── promotions.csv                    # optional known-ahead campaigns
├── user_events.csv                   # optional historical interactions
├── order_buyer_areas.csv             # optional buyer/delivery geography
└── customers_demo.csv                # only synthetic profile output, never real PII
```

Recommended default: generate all required and strongly recommended tables, and create documented empty optional tables only if the importer supports empty files properly. Different scenario profiles may include different optional tables; absence must be explicit.

## Required fields and constraints

| File | Minimum suggested fields | Invariants |
|---|---|---|
| `transactions.csv` | `transaction_datetime,known_at,transaction_id,transaction_item_id,transaction_status,store_id,city,barangay,product_id,variant_id,category_id,quantity,unit_label,sales_channel` | Unique completed line key after dedupe; finite positive sale quantity; valid catalog/store mapping |
| `stores.csv` | `store_id,store_name,store_area_id,active_from` | Unique stable store IDs; natural display labels |
| `categories.csv` | `category_id,category_name` | Unique category IDs |
| `products.csv` | `product_id,variant_id,category_id,product_name,variant_name,unit_label,active_from` | Stable variant-to-category mapping; active and known-at dates when relevant |
| `areas.csv` | `area_id,city,barangay,coordinate_source` | Officially verified barangay identity; `latitude,longitude` only if sourced |
| `coverage.csv` | `store_id,category_id,date,participation_status,reporting_status,operating_status,availability_status,known_at,coverage_source` | Missing/partial reporting not a zero observation |
| `seasonal_events.csv` | `event_id,event_name,event_type,date_start,date_end,recurrence_rule,geographic_scope,known_at,is_active` | Explicit per-year resolved dates, overlapping events allowed |
| `product_offerings.csv` | `store_id,product_id,variant_id,effective_from,effective_until,status,known_at` | Product active/offered status is as-of time-aware |

Optional additions: `unit_price,currency,promotion_id,source_event_id` on transactions; `inventory_daily.csv` for current stock/stockouts; `user_events.csv` with `event_id,event_datetime,known_at,customer_id_hash,store_id,product_id,variant_id,event_type` and optional `buyer_area_id`; promotions with known-ahead times; buyer-area mapping for verified order destinations. Identifiers must be validated across tables.

**Target:** `completed_sale_units` (recorded accepted completed sales). Distinguish “units” for variants—e.g. five bags sold is **5 units** of the 5-kg variant, not 25 units of rice. To show categories, aggregate compatible sellable-unit counts and disclose that a heterogeneous category's “unit” means item units, not total mass or monetary value. Returns/refunds require a transparent rule; never silently subtract cancelled sales twice.

## Manifest example (illustrative; hashes are computed by generator)

```json
{
  "schema_version": "bale-ml-input-v2",
  "dataset_id": "seasonal_behavior_2024_2026_seed42",
  "data_kind": "synthetic",
  "timezone": "Asia/Manila",
  "start_date": "2024-01-01",
  "end_date": "2026-11-30",
  "seed": 42,
  "generation_profile": "seasonal_behavior",
  "generated_at_utc": "<actual timestamp>",
  "files": {
    "transactions.csv": "<actual sha256>",
    "stores.csv": "<actual sha256>"
  }
}
```

Do not copy placeholder hash or timestamp strings into a generated artifact. Each listed file is checked against the actual archive bytes. Define schema major-version migration rules, zip-safe filenames and maximum decompressed entry sizes.

## Cleaning and normalization requirements

1. Preserve raw and cleaned counts in audit reports. Identify exact duplicates by stable sale-line identity and normalized business fields; remove repeated copies once.
2. For conflicting duplicates with the same identity but inconsistent amount/product/status, quarantine both instead of arbitrarily taking one.
3. Exclude cancelled/voided from completed-sale targets. Treat unknown statuses as quarantine/review, not completed.
4. Reject non-finite, zero/negative sale-line quantities (a genuine **daily** zero is created only from sufficient complete reporting and active offering evidence).
5. Map reviewed geographic aliases to registry IDs; no silent fuzzy mappings, especially `San Francisco` versus similarly named places outside Panabo.
6. Validate products/variants/category mapping with effective timestamps and price/unit consistency; unsupported records are refused or quarantined.
7. Coverage: store closed, missing report, stockout, product not offered, and complete observed no-sale are **separate states**.
8. Late-arriving record counts toward as-of evaluation only when `known_at` allows; original event time alone does not make it historically visible.
9. Do not leak future inventory or behavioral interactions when computing issue-time features.
10. Log all rejected records by reason in private research outputs; keep them out of the public website ZIP.

## Daily panels and feature keys

```text
Area/category/day:          (area_id, category_id, date)
Store/category/day:         (store_id, category_id, date)
Store/product/variant/day:  (store_id, product_id, variant_id, date)
```

Allow variant to be null *only* for sources with no variant granularity and a documented unit policy. Do not join on display name alone. Geographic location for these targets defaults to **store-origin area**, and optional buyer geography must be a separately labeled set of metrics/features.

## Versioning, provenance and real inputs

Accepted origins: `synthetic`, `real`, `mixed` with per-table disclosure as needed. The simulation website's default shareable ZIP accepts **synthetic-only** export; real dataset uploads remain in private notebook/research context unless a separately approved privacy-safe release design exists. A realistic store name does not change `data_kind`.

For richer field-level definitions, keep `docs/reference/BALE_ML_NOTEBOOK_REVISION_SPEC.md` section 5 as detailed reference; this contract fixes the filenames and high-level interpretation for the current implementation.
