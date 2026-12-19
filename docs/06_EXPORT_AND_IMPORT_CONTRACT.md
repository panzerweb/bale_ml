# Export / Import Contract — Notebook to Website

**Current revision:** website result 2.0.0 extends this historical v1 contract with full-period reporting, buyer delivery geography, forecast context/rankings and attributed polygons. Both importers retain 1.0.0. See [STORE_OWNER_REVISION.md](STORE_OWNER_REVISION.md) and `schemas/website-results-v2.schema.json`.

## Purpose

The boundary between the research environment (Python/Colab) and the static Vue website is a **versioned, self-contained ZIP**. There is **no Python backend** behind the website now. The same contract can later inform a read-only FastAPI model-serving layer, without making FastAPI a current dependency.

## Bundle types

| Bundle | Consumer | Visibility | Contents |
|---|---|---|---|
| `research_bundle.zip` | Private researcher / Colab | Private, full audit | Metrics, folds, cleaning/quarantine counts, feature dictionary and ablations, validated forecasts, reports, figures, reproducibility metadata; trusted models stored separately or in private trusted area |
| `website_demo_bundle.zip` | Static simulation website | Synthetic only, sanitized | Manifest, run summary, forecasts, metrics, aggregated geographic/seasonal trends, fictional store/catalog/customer profiles, explainable recommendations |
| `bale-ml-input-v2.zip` | Colab data loader | Input scope may be private | Linked source CSV tables and input manifest; **not** equivalent to a forecast-result ZIP |

There must be no `pickle`, `.pkl`, `.joblib`, executable Python, HTML injection payloads, transaction-level customer activity or real identifying data inside the website bundle. The browser should never deserialize Python models.

## Proposed website ZIP directory layout — version 1

```text
website_demo_bundle.zip
├── manifest.json
├── experiment_summary.json
├── metric_comparison.json
├── backtest_chart_points.json
├── data_quality_summary.json
├── forecasts/
│   ├── area_categories.json
│   ├── store_categories.json
│   └── store_products.json
├── insights/
│   ├── geographic_trends.json
│   ├── seasonal_trends.json
│   └── customer_recommendations.json
├── demo/
│   ├── stores.json
│   ├── customers.json
│   └── catalog.json
└── geographic/
    └── areas.geojson            # optional; only sourced/validated coordinates
```

This layout is the **current requested contract**. If the implementation extends it, keep backwards-compatible default fields and bump schema version for breaking changes; update Python exporter, TypeScript/Zod schema and tests together. All substantive predictions and model metrics must be computed, not canned template values.

## Manifest — minimum fields

```json
{
  "schema_version": "1.0.0",
  "bundle_type": "bale_ml_website_results",
  "run_id": "20261213T090000Z_8b71",
  "dataset_id": "seasonal_behavior_2024_2026_seed42",
  "data_kind": "synthetic",
  "export_visibility": "synthetic_demo_only",
  "generated_at_utc": "2026-12-13T09:00:00Z",
  "timezone": "Asia/Manila",
  "forecast_target": "completed_sale_units_v2",
  "forecast_issue_date": "2026-11-30",
  "horizon_days": 7,
  "geography_basis": "store_origin",
  "source_revision": "<replace with actual git commit SHA>",
  "feature_version": "v2",
  "files": [
    {"path": "metric_comparison.json", "sha256": "<actual file checksum>", "size_bytes": 1234}
  ]
}
```

Values above are **illustrative**. The generator must compute actual run ID, timestamp, revision when known, bytes and digests. `schema_version` is the version of the **website export format** (semantic versioning); it is independent of the input `bale-ml-input-v2` version.

`generated_at_utc` is the export timestamp, **not** the time all predictions were supposedly issued; keep forecast issue-time fields explicit.

## Required forecast record

```json
{
  "run_id": "20261213T090000Z_8b71",
  "task_scope": "store_product",
  "store_id": "STR_0001",
  "area_id": "AREA_0009",
  "category_id": "CAT_04",
  "product_id": "PROD_0085",
  "variant_id": "VAR_0112",
  "forecast_issue_time": "2026-11-30T23:59:59+08:00",
  "forecast_date": "2026-12-01",
  "horizon_day": 1,
  "predicted_units": 7.4,
  "unit_label": "pack",
  "method": "LightGBM",
  "model_version": "v2-run-specific",
  "forecast_status": "publishable",
  "coverage_status": "complete",
  "limitation_codes": []
}
```

For area/category and store/category targets, product/variant IDs may be null. For no-data/refused output, use an explicit status/reason with `predicted_units: null` rather than fabricated zero. Forecasts are numeric estimates; decimals may be rendered sensibly for aggregate planning without silently rounding the stored model output. Forecast issue time and date must be coherent with 1–7 day horizon.

## Dataset/role identity and dashboard mappings

`demo/stores.json`: `store_id`, natural `store_name`, `area_id`, active status. `demo/catalog.json`: stable category/product/variant ID mappings, natural labels, unit, offerings. `demo/customers.json`: **fictional** pseudonymous `customer_id`, natural first-name display, area for demo personalization and non-identifying synthetic preferences. No real email/phone/address. All identity fields in a result must map to these dictionaries or be clearly represented as unavailable.

Metrics must specify `task_scope`, `method`, `metric_name/value`, sample rows/groups/folds, time window, dataset/run IDs and whether validation or held-out test; do not compare validation and test in a single leaderboard without labels. Geographic and seasonal aggregates must include sample coverage and basis (`store_origin` versus separately scoped buyer geography). Recommendations include `customer_id`, `store_id`, `product_id`, rank, reason codes, known availability status and explicit rule-based/model source.

## Safe export and import validation

**Python exporter:** serialize with deterministic field ordering where feasible; validate before writing; generate actual digests over exact ZIP payload file bytes; serialize only documented formats; ensure timestamps/version IDs stable; verify archive by reading it back; log warnings if optional assets omitted. Store research and website ZIPs separately, private vs publishable.

**Vue browser:**
1. Confirm ZIP maximum compressed/uncompressed size, file count and individual entry size; reject zip bombs and path traversal (`../`, absolute paths), duplicates and invalid encodings.
2. Only accept specified entries and JSON/CSV/GeoJSON types; reject binaries/scripts.
3. Parse and validate manifest first; enforce `bundle_type`, supported major `schema_version`, `data_kind=synthetic` and `export_visibility=synthetic_demo_only` for public demo.
4. Compute SHA-256 of imported file content and compare to manifest; verify required file presence and checksums.
5. Validate record schemas, unique IDs, foreign-key references, date/horizon consistency, finite nonnegative predictions, status/null conventions and source-scoped privacy.
6. Show `run_id`, generated time, source period, source kind and limitations in UI. Never present imported output as “live current business performance.”
7. On error, do not partially activate the run; keep current good run and show actionable errors.

Do not execute user-supplied code, and do not load untrusted pickle/joblib/ONNX into the browser. If the website supports optional IndexedDB persistence, store only sanitized bundles with explicit user action and a clear removal path; default state may be in-memory.

## Website-exported artifacts

- Filtered metrics and forecasts as CSV or JSON with `run_id`, `data_kind`, method, unit, scope and issue date.
- Browser-generated report/print HTML with active filters, provenance, scope and limitations.
- Figure export only when the plotted values can be reproduced from imported arrays.

The site must **not** export a newly “trained model” or claim that changing seasonal parameters in UI recomputes model predictions. Actual retraining requires rerunning Colab and importing a new result ZIP.

## Compatibility tests

- Exported archive passes Python validator and Vue/Zod importer.
- A known notebook output produces exact matching values in displayed table, chart tooltip and downloadable CSV.
- Invalid hash, missing file, unsupported major version, data_kind other than synthetic, negative forecast, bad timestamp, bad store FK or malformed ZIP is rejected with a clear message.
- A change to Python export schema triggers matching TypeScript schema and fixture update in the same pull request.
