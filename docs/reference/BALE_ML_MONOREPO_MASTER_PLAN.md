# Bale ML — Monorepo Master Plan

**Status:** Architecture and implementation plan; no repository files are modified by this document.  
**Current scope:** Jupyter/Colab forecasting notebook, reusable Python forecasting package, standalone simulation website.  
**Deferred scope:** FastAPI application, scheduled jobs, production authentication, integration with Bale's production backend and Flutter application.

## 0. Executive decision

Use the existing `bale_ml` repository as a **monorepo** with one Python source-of-truth for machine learning, a notebook as the educational/research runner, and a browser-only Vue simulation website that imports **versioned exported result bundles**. The future FastAPI service will call the same Python package, rather than attempting to run notebook cells.

The prior `BALE_ML_NOTEBOOK_REVISION_SPEC.md` remains the detailed source for dataset definitions, model methodology, feature engineering, backtesting, cleaning and research controls. This plan adds repository architecture, data-exchange contracts, a frontend design and implementation sequencing; where details conflict, explicitly reconcile them before coding rather than silently changing the research methodology.

### Non-negotiables

1. **No FastAPI or production Bale integration now.** No `/api` server, migrations, service credentials, Celery integration or production calls.
2. **Do not execute untrusted uploaded Python or model pickle files in the website.** The browser imports declarative JSON and CSV, not model binaries.
3. **Do not confuse simulated/demo metrics with real-world validation.** Every run and displayed forecast must be labeled with data provenance.
4. **No future leakage** and no mixing selection and final evaluation. Keep fair, chronological seven-day experiments.
5. **No individual buyer information exposed in shared frontend assets.** Use simulated customers and pseudonymous, aggregate-only insights.
6. **Backwards compatibility** for interpreting legacy synthetic fixtures when reasonably feasible. Preserve old commit/branch history.
7. **All exported metrics and forecasts are reproducible and tied to a `run_id`, `dataset_id`, source revision, config and schema version.**

## 1. Git branch strategy and safe reset

The objective is to replace the existing tracked files **on a new branch**, not erase the repository's history or the existing branch.

Suggested branch: `feat/ml-lab-v2`

```powershell
# Run from a verified, clean clone of bale_ml.
git status
# Commit, stash or back up any valuable uncommitted work first.
git switch main
git pull --ff-only origin main
git switch -c feat/ml-lab-v2

# Inspect the tracked files before removing them:
git ls-files
# Remove TRACKED files on this branch only. This preserves .git and history.
git rm -r -- .

# Create the new files, inspect changes, then commit:
git status
git add .
git commit -m "feat: establish Bale ML forecasting laboratory monorepo"
git push -u origin feat/ml-lab-v2
```

- If the actual default branch is not `main`, use its correct name.
- **Do not** use `git clean -fdx`, delete `.git`, or force-push the original branch.
- `git rm` removes tracked files only; inspect untracked/ignored files separately rather than deleting them blindly.
- Keep the previous notebook on the old branch for result comparison and possible migration.
- Recommended: protect `main`, use pull requests and CI. If you later merge this replacement branch, that merge will also replace the tracked files in the destination branch; review the diff carefully.
- Optional: tag the last good legacy commit before the rewrite (e.g., `legacy-ml-notebook-baseline`) if permitted by repository workflow.

## 2. Proposed repository layout

```text
bale_ml/
├── Bale_Product_Demand_Forecasting_v2.ipynb  # ROOT: research notebook / Colab runner
├── README.md                                 # Quick-start routes, limitations, architecture
├── BALE_ML_NOTEBOOK_REVISION_SPEC.md          # Methodology specification (preserve/copy)
├── BALE_ML_MONOREPO_MASTER_PLAN.md            # This architecture plan
├── pyproject.toml                             # Python package, tooling and supported Python versions
├── requirements-colab.txt                    # Notebook/Colab compatible lock or pinned constraints
├── .gitignore
├── .github/
│   └── workflows/
│       ├── python-tests.yml
│       └── website-checks.yml
├── src/
│   └── bale_ml/
│       ├── __init__.py
│       ├── config.py                          # Typed run config, source/forecast target versions
│       ├── contracts/                         # Manifest/schema definitions and shared constants
│       │   ├── inputs.py
│       │   └── outputs.py
│       ├── ingestion/
│       │   ├── bundle_loader.py               # Input ZIP / manifest / real-or-synthetic modes
│       │   └── schema_validation.py
│       ├── cleaning/
│       │   ├── transactions.py
│       │   ├── coverage.py
│       │   └── audit.py
│       ├── panels/
│       │   └── daily_observations.py           # Area/category, store/category, store/product
│       ├── features/
│       │   ├── sales_history.py
│       │   ├── calendar_seasons.py
│       │   ├── geographic_trends.py
│       │   ├── buying_behavior.py
│       │   ├── price_promotion_inventory.py
│       │   └── feature_registry.py
│       ├── forecasting/
│       │   ├── baselines.py
│       │   ├── candidates.py                   # RF, XGBoost, LightGBM
│       │   ├── temporal_splits.py
│       │   ├── backtesting.py
│       │   ├── metrics.py
│       │   ├── model_selection.py
│       │   ├── reconciliation.py               # Product/category consistency
│       │   └── prediction.py
│       ├── personalization/
│       │   └── demo_recommendations.py         # Rule-based, separate from sales forecasts
│       ├── visualization/
│       │   └── notebook_figures.py
│       ├── exports/
│       │   ├── research_bundle.py
│       │   ├── website_bundle.py
│       │   ├── export_validation.py
│       │   └── privacy_filters.py
│       └── pipeline.py                        # Thin, reusable orchestration functions
├── fixtures/
│   ├── synthetic_profiles/                    # Deterministic generator configurations
│   ├── minimal_synthetic_bundle/              # Small sanitized test bundle
│   └── expected_outputs/                      # Compact golden tests; never real private data
├── scripts/
│   ├── generate_synthetic_data.py
│   └── verify_export_bundle.py
├── tests/
│   ├── test_cleaning.py
│   ├── test_feature_availability.py
│   ├── test_geographic_features.py
│   ├── test_season_features.py
│   ├── test_backtesting.py
│   ├── test_reconciliation.py
│   └── test_exports.py
├── website/
│   ├── package.json
│   ├── package-lock.json
│   ├── index.html
│   ├── vite.config.ts
│   ├── src/
│   │   ├── main.ts
│   │   ├── App.vue
│   │   ├── assets/
│   │   ├── router/
│   │   ├── stores/                            # Pinia
│   │   ├── layouts/                           # Researcher, seller, customer
│   │   ├── components/                        # Cards, charts, tables, import/status components
│   │   ├── features/
│   │   │   ├── workspace/                     # Run selection and comparison
│   │   │   ├── imports/                       # Local ZIP/JSON/CSV reader
│   │   │   ├── experiments/                   # Metrics, ablation, model comparison
│   │   │   ├── geography/                     # Barangay trends & maps
│   │   │   ├── seasons/                       # Defined events and recorded seasonal evidence
│   │   │   ├── sellers/                       # Own store/category/product forecast views
│   │   │   ├── customers/                     # Demo customer profiles / recommendation view
│   │   │   └── exports/                       # Export summaries/images/selected results
│   │   ├── lib/
│   │   │   ├── bundle-schema.ts               # Strict validation (e.g., Zod)
│   │   │   ├── bundle-reader.ts               # JSZip/File API
│   │   │   ├── forecast-client.ts             # Interface; imported-bundle adapter NOW
│   │   │   ├── demo-role-provider.ts
│   │   │   └── formatting.ts
│   │   └── types/
│   ├── public/
│   │   └── demo-bundle/                      # Small sanitized example, or packaged ZIP
│   └── tests/                                # Vitest + E2E browser smoke tests
├── docs/
│   ├── DATA_CONTRACTS.md
│   ├── EXPORT_CONTRACTS.md
│   ├── NOTEBOOK_GUIDE.md
│   ├── WEBSITE_GUIDE.md
│   ├── RESEARCH_VALIDITY.md
│   └── FUTURE_FASTAPI_PLAN.md
└── artifacts/                                # Locally generated, GITIGNORED
    └── runs/<run_id>/
        ├── research_bundle.zip
        └── website_demo_bundle.zip
```

**Why `src/bale_ml`?** Colab invokes `bale_ml.pipeline.run_experiment(...)` and renders the resulting tables/charts. Later, the FastAPI service can import `bale_ml.forecasting.prediction` and other modules. There must be one implementation, not a second set of copy-pasted notebook functions.

**Google Colab:** The notebook starts with a single documented setup cell that clones/checks out the intended repository revision or uploads a packaged source archive, installs the project in editable mode, and then runs. It must not assume the Git checkout already exists in a fresh Colab session. Record Git revision, library versions, seeds and dataset provenance.

## 3. Technology choices

### Python/research

- Jupyter Notebook + Google Colab (CPU first; local Jupyter optional).
- Python release compatible with both current Colab and pinned ML packages; declare exact supported version range in `pyproject.toml` instead of guessing at import time.
- `pandas`, `numpy` for tabular preparation; `scikit-learn`, `xgboost`, `lightgbm` for models; `matplotlib` for baseline plots; `plotly` optional for notebook interactivity.
- `pydantic` or equivalent typed manifest validation; `pytest` for unit tests; `nbclient` for optional automated notebook smoke tests; standard library `zipfile`/`hashlib`/`json` for deterministic export packaging and checksums.
- Use CSV/JSON exports first (universally importable); Parquet is optional for large internal research data, not needed by the initial website.

### Standalone website

- Vue 3 with TypeScript and Vite, scaffolded via official `create-vue`.
- Vue Router for route/layout organization; Pinia for active run, role selection, filters, and import state.
- Tailwind CSS for consistent components; Lucide Vue icons.
- Apache ECharts (and optionally `vue-echarts`) for histories, line plots, comparison bars, distributions and seasonal charts.
- Leaflet for area centroids and any validated geographic boundary GeoJSON; never fabricate precise per-customer coordinates. A non-tile map or chart fallback should work offline.
- Browser File API + JSZip to open `website_demo_bundle.zip`; optionally PapaParse for CSV and Zod for schema validation.
- IndexedDB (through Dexie if needed) for locally retaining large imported demo runs; in-memory mode sufficient initially. No external database for v1.
- Vitest for format/data transforms and Playwright for role and import/export browser flows.
- Static hosting possible (Vite build). For subpath hosting configure `base` appropriately and choose compatible routing. No API or authentication service required.

### Not yet

- Do not create a FastAPI runnable server or API endpoints.
- Do not introduce PostgreSQL, Redis, Celery, Docker deployment, cloud auth or payment processing just for the lab.
- Reserve service-adapter interfaces and document endpoints as future design only.

Official references: https://vuejs.org/guide/quick-start.html ; https://developer.mozilla.org/en-US/docs/Web/API/File_API/Using_files_from_web_applications ; https://echarts.apache.org/handbook/en/concepts/dataset/ ; https://fastapi.tiangolo.com/tutorial/bigger-applications/ .

## 4. Data contracts and model scope

Use the previous notebook revision specification's source data structure as the authoritative starting point: `dataset_manifest.json`, `transactions.csv`, `stores.csv`, `products.csv`, `categories.csv`, `areas.csv`, `coverage.csv`, `seasonal_events.csv`; optional `product_offerings.csv`, `user_events.csv`, `promotions.csv`, `order_buyer_areas.csv`, demo customer records. The declared source mode is `legacy_synthetic`, `synthetic_v2` or `real_v2` (optional explicitly disclosed mixed mode).

### Targets

- Area/category/daily **recorded completed-sale units** (participating stores, store-origin area by default).
- Store/category/daily completed-sale units.
- Store/product-or-variant/daily completed-sale units, respecting active offerings and adequate history.
- Default forecast horizon: **next 7 days**, daily predictions plus a conditional seven-day sum. A 90/180-day history lookback is not a 90/180-day future forecast.
- Personalized product *ranking* is separate from numerical user-purchase forecasting.

### Seasons and geography

- Events are overlapping, configurable application-defined periods, including examples such as Ber Months and Christmas; use an accurate calendar for Halloween and Undas.
- Features include `is_event_active`, `days_until_event`, lead/lag windows only when the event was known in advance at the forecast issue time.
- Distinguish **store-origin** barangay trends from **buyer-delivery** barangay trends. Never mix or mislabel them.
- Where geographic data is insufficient, show `not_available` rather than synthetic geographic precision.

### Buying behavior

- Use aggregated historic interactions and sales (views, add-to-cart, purchases, historical conversion ratios) only when records were genuinely available at forecast issue time.
- Avoid future behavior leakage and personally identifying exports. Synthetic demo profiles can be used for role demonstrations.
- Recommendation cards should explain their ranking, not claim model-predicted per-user quantities unless a separately validated target exists.

## 5. Notebook chapter structure

The notebook should have clear Markdown explanation cells and runnable section boundaries, with an upfront table of contents:

1. Purpose, scientific limits, role of simulation, reading guide.
2. Environment and dependencies; reproducibility metadata.
3. Experiment configuration (dataset mode, seed, horizon, geography policy, output folder).
4. Input ZIP import and source manifest inspection.
5. Data dictionary, source profiling, quality and completeness.
6. **Data cleaning and audit** (duplicates, cancellations, conflicts, missingness, reporting coverage).
7. Daily observation panels: area/category, store/category, store/product.
8. **Feature engineering** — most extensively documented chapter: lag/rolling sales, season/calendar, geographic aggregates, behavior, optional price/promotions/stock, availability-time examples.
9. Forecast tasks, baselines, LightGBM, XGBoost, Random Forest.
10. Chronological validation, frozen winner-selection and untouched final test.
11. Ablation: sales-only, +season, +geo, +behavior (when valid data exists).
12. Model diagnostics: errors, WAPE/MAE/RMSE/bias, performance by scope, sparse entities and period.
13. Final seven-day forecasts, status/refusal reasons and product/category consistency.
14. Optional customer recommendations prototype, labeled rule-based.
15. Notebook figures, researcher/store/customer preview cards.
16. Export research bundle and sanitized website demo bundle.
17. Run summary, limitations, citations/definitions and what the results do *not* prove.

Notebook cells should call the Python package, not duplicate the package source in giant code cells. Keep outputs and plots readable and avoid committing huge executed notebook outputs unless needed for an explicit snapshot.

## 6. Data preparation, training and backtesting flow

```text
Verified input bundle (legacy/synthetic/real)
    ↓
Manifest validation → reject missing essentials
    ↓
Cleaning and quarantine → data quality audit
    ↓
Known-at / reporting-coverage checks → valid observations and refusal flags
    ↓
Daily panels (area×category, store×category, store×product)
    ↓
Feature engineering (past-only sales, season, geo, optional behavior)
    ↓
Chronological validation cutoffs (identical record sets per candidate)
    ↓
Baselines + Random Forest + XGBoost + LightGBM per target
    ↓
Frozen selection → untouched final test → feature ablation
    ↓
Retain selected models per task / fall back when necessary
    ↓
Next-seven-day forecasts + statuses + honest provenance
    ↓
Research artifacts + privacy-filtered website bundle
```

Do not use random transaction-row splits for future-sales prediction. Respect `known_at` and forecast-issue timestamp; any 7-day recursive forecast must use predictions rather than held-out actual future sales when building future lags. Do not compare MAE from unrelated scales as though they were directly comparable; compare each algorithm against the others and baselines within the same evaluation records. Distinguish descriptive model scores from truly held-out final-test scores. Calibrate forecast interpretation as **observed/completed sale units**, not unconstrained demand when stockouts are unmeasured.

## 7. Notebook → simulation website integration: two export bundles

### A. `research_bundle.zip` — private, full experiment archive

Contains detailed metadata, comprehensive quality audits, per-record backtest predictions, performance by scope/fold, model selection, feature dictionary/ablation, reconciled forecasts, refusal reasons, figures and research report. May contain sensitive aggregates; keep private. It may include version-checked serialized models for a trusted Python-only path, but do not include such files in the website bundle.

### B. `website_demo_bundle.zip` — importable browser-safe subset

Proposed v1 layout:

```text
website_demo_bundle.zip
├── manifest.json
├── experiment_summary.json
├── metric_comparison.json
├── backtest_chart_points.json            # bounded/aggregated, no raw customer data
├── forecasts/
│   ├── store_categories.json
│   ├── store_products.json
│   └── area_categories.json
├── insights/
│   ├── seasonal_trends.json
│   ├── geographic_trends.json
│   └── customer_recommendations.json      # synthetic demo identities only
├── demo/
│   ├── stores.json                         # only authorized demo store examples
│   ├── customers.json                      # synthetic pseudonymous profiles
│   └── catalog.json
├── geographic/
│   └── areas.geojson                       # only if sourced and validated
└── data_quality_summary.json
```

Example `manifest.json` (illustrative interface, subject to schema finalization):

```json
{
  "schema_version": "1.0.0",
  "run_id": "20261213T000000Z-demo001",
  "dataset_id": "synthetic-v2-seasonal-001",
  "dataset_kind": "synthetic_v2",
  "generated_at_utc": "2026-12-13T00:00:00Z",
  "timezone": "Asia/Manila",
  "forecast_target": "completed_sale_units_v2",
  "forecast_issue_date": "2026-12-12",
  "horizon_days": 7,
  "geography_basis": "store_origin",
  "export_visibility": "synthetic_demo_only",
  "source_revision": "<actual_git_commit_sha>",
  "files": [
    {"path": "metric_comparison.json", "sha256": "<actual_checksum>"}
  ]
}
```

The generator must compute real checksums, never use example placeholders in an actual exported bundle. For real data, never pretend that pseudonymization alone makes public release safe; use explicit aggregation, disclosure checks and an approved privacy policy. Default browser-demo export to **synthetic-only** until a safe real-data release policy is developed.

### Forecast row schema

Use stable identifiers and agreed meanings, e.g.: `run_id`, `target_scope`, `store_id?`, `area_id?`, `category_id`, `product_id?`, `variant_id?`, `forecast_date`, `predicted_units`, `method`, `is_publishable`, `refusal_reason?`, `dataset_kind`, `issue_timestamp`. Product/category totals must either be reconciled or explicitly marked independently estimated.

### Data bundle validation on import

1. Read selected local **forecast-result ZIP** (no upload to a remote server).
2. Validate ZIP entry sizes/path safety and known schema version before parsing.
3. Validate manifest and listed files; reject unknown major schema versions, missing IDs, malformed dates, negative predicted units, inconsistent scopes and failed checksums.
4. Show data provenance (`synthetic` versus real), model selection and generated timestamp; never claim current/real-world data unless proved.
5. Store the run in memory or opt-in IndexedDB; maintain active-run and run-comparison state.
6. Render charts and role-scoped read models. Let user export selected chart/report/CSV/JSON locally.

The website must *not* need the notebook or Python server running during browsing. For the first version, ship a tiny synthetic default ZIP with the static website and support replacement by import.

## 8. Website roles, routes and user flows

### Role system **now**

Use a clearly labeled **demo identity/role switcher**, not production authentication. Example profiles: `Researcher Demo`, `Store A Owner Demo`, `Store B Owner Demo`, `Customer A Demo`, `Customer B Demo`. Choose active run and persona; apply route/visible-data filtering. Never suggest this is secure authorization for actual private data. A client-only role switch does **not** protect data already packaged in a browser bundle.

### Researcher / Administrator demo

Provide **two distinct import modes**:

- **Source dataset preview (CSV/ZIP):** inspect declared source tables, column names, counts, date ranges, and lightweight client-side schema checks; optionally download validation notes. This does **not** run the Python cleaning pipeline or train a model, and it must not export actual private transactions into a public static build.
- **Forecast result bundle (ZIP):** load notebook-generated cleaned quality summaries, model metrics, seven-day forecasts and dashboard-ready read models. This is the only import type that enables predicted numbers and scientific evaluation displays.

Suggested routes:

- `/lab` — overview: active dataset, run provenance, forecast cutoffs, totals, method winners and warning flags.
- `/lab/import` — source-data preview or result ZIP import, validation report, preview, activate/clear run; clearly label the import type.
- `/lab/quality` — data cleaning counts, reporting coverage, quarantines (aggregated-safe).
- `/lab/models` — LightGBM, XGBoost, RF, baselines, by-task and by-fold metrics.
- `/lab/ablation` — whether geography, season and behavior improved scores.
- `/lab/seasons` — event definitions, event-specific measured sales and time plots.
- `/lab/geography` — barangay-level *participating-store* trends and eligible map or table.
- `/lab/export` — download run summaries and chart images.

Researcher flow: open website → select/import a result ZIP → schema check → see dataset provenance → inspect metrics and quality → switch scenario/run → download descriptive report. A researcher may preview/edit calendar definitions for planning, but **changing an event in the website does not change an already trained forecast**; re-run notebook for that.

### Store-owner demo

- `/seller` — store-specific seven-day forecast overview, top categories/products and comparison with previous periods.
- `/seller/categories` — category rankings, predicted units and historical trend.
- `/seller/products` — product/variant forecasts, eligibility and cold-start/unsupported status.
- `/seller/seasons` — store-specific historical seasonal context and forecast signals.

Store flow: select a demo store identity → filter all displayed store forecasts by `store_id` → explore categories and products → investigate period-specific effects → export store-specific summaries. Avoid showing other stores' private sales, individual buyer histories or claims about all residents of a barangay. Stock alerts only if reliable inventory data exists.

### Customer demo

- `/customer` — synthetic persona overview and local eligible trending products.
- `/customer/discover` — available nearby participating-store products and explained recommendations.
- `/customer/preferences` — sanitized example interests and interaction history, where synthetic input exists.

Customer flow: choose a synthetic profile/area → see products from participating stores → view "Why suggested?" reason codes → filter category/area → inspect store availability metadata. Personalized ranking is a separate demonstration; don't label the score as seven-day per-person demand forecasting.

### Shared user-experience rules

- Persistent visible **"Synthetic demo"** label on synthetic runs; separate "real data — restricted/private" labeling if future internal use is allowed.
- Explain metric units (`MAE` in sellable units; `WAPE` in percent, with undefined handling for zero denominators).
- For every forecast show 7-day horizon, origin period, eligible coverage, data source, model/method and any warning status.
- Charts and maps must have corresponding tables for interpretation and accessibility.
- Gracefully handle missing optional features, invalid imports, partial data, and empty states.
- Keep role navigation separate from cross-run researcher tools.

## 9. Website data access interface for future API substitution

Define TypeScript interface (conceptual; exact types finalized with schema):

```ts
interface ForecastDataSource {
  listRuns(): Promise<RunSummary[]>;
  getRun(runId: string): Promise<RunDetails>;
  getMetrics(runId: string, scope: ForecastScope): Promise<MetricResult[]>;
  getStoreForecasts(runId: string, storeId: string): Promise<StoreForecasts>;
  getAreaTrends(runId: string): Promise<AreaTrend[]>;
  getCustomerRecommendations(runId: string, demoCustomerId: string): Promise<Recommendation[]>;
}
```

Implement `ImportedBundleForecastDataSource` **now**. Later, implement `HttpForecastDataSource` using FastAPI and real authentication/authorization. Components, charts and Pinia stores should depend on the interface, not on direct ZIP parsing or hardcoded dummy arrays.

## 10. Import/export workflows

### Main workflow A — training and presenting

1. Open fresh Colab notebook at a pinned Git revision.
2. Upload `bale_ml_input.zip` or generate a deterministic verified synthetic fixture.
3. Run data cleaning, reports, features, time-series evaluation and final forecasts.
4. Inspect result quality and export `research_bundle.zip` plus `website_demo_bundle.zip`.
5. Open the standalone website, import website bundle (no network or API calls required), select run.
6. Switch researcher, store and synthetic customer demo identities; view relevant pages and charts.
7. Export the research figures/tables for capstone methodology and defense.

### Workflow B — comparing multiple datasets

- Run the **same pinned methodology** on 4 separate, explicitly identified data bundles; use a distinct `run_id` per run.
- Import 4 compatible website result bundles and compare selected metrics within each dataset, with dates/volume/coverage flagged.
- Never claim a single algorithm universally wins merely by counting dataset wins or averaging incompatible raw MAE values.
- If datasets cover unequal periods or have overlapping stores, disclose that in UI and research report.

### Workflow C — new season definition

- Change `seasonal_events.csv` in a new input bundle or configuration → re-run forecasting → export a **new** run → import into website and compare. A UI preview of event boundaries alone is not a model retrain.

## 11. Future FastAPI service design (documentation only, not built now)

Proposed future folder added **later**, without moving the notebook or refactoring its algorithms:

```text
api/
├── pyproject.toml or requirements.txt
└── app/
    ├── main.py
    ├── api/v1/routers/{runs,forecasts,insights,health}.py
    ├── dependencies/{auth,ml_service}.py
    ├── services/{run_service,forecast_service,export_service}.py
    ├── schemas/
    └── persistence/
```

Future responsibilities:

- Expose read-only, authenticated endpoints for previously trained/published forecasts.
- Enforce store ownership on the **server**, not merely frontend route checks; apply customer privacy and minimum aggregate thresholds.
- Load approved/versioned models from a trusted artifact registry; never unpickle untrusted uploads.
- Add training job scheduling/queues only if needed, with model publication approvals and monitoring. CPU-heavy jobs may require a separate worker/queue; do not block HTTP request handlers.
- Authenticate the production Bale backend as a client; the existing Bale backend remains the application authority and delegates forecast queries to the ML service. A future API service should not trust arbitrary client-supplied store IDs without authorization.
- Maintain model/config/feature compatibility, schema versions and auditability, plus fallbacks when no current forecast is available.

Possible future endpoint **design only**:

```text
GET /api/v1/health
GET /api/v1/runs
GET /api/v1/runs/{run_id}/metrics
GET /api/v1/stores/{store_id}/category-forecasts?days=7
GET /api/v1/stores/{store_id}/product-forecasts?days=7
GET /api/v1/areas/{area_id}/trends
GET /api/v1/customers/me/recommendations
```

The API contract should ultimately be OpenAPI-generated and account for authorization/scopes. FastAPI itself can be organized with routers; training workloads should be handled separately from HTTP response execution.

## 12. Implementation order, grouped into deliverable milestones

**Milestone 0 — source audit and safe branch reset**
- Snapshot legacy results, branch safely, remove tracked files *on the new branch*, copy both specifications.
- Establish README, `.gitignore`, project formatters and CI skeleton.

**Milestone 1 — minimal Python package and notebook skeleton**
- Build config and input/output schemas; implement tiny deterministic fixture and a successful clean Colab `Run all` path.
- Preserve baseline regression results from the old synthetic notebook for comparison.

**Milestone 2 — clean data + rigorous features**
- Implement actual transaction cleaning, quarantine, reporting checks, panel construction, event/geography/behavior features.
- Add known-at/leakage unit tests and a readable feature dictionary.

**Milestone 3 — evaluation, forecasting and export**
- Train three algorithms and baselines fairly on all three target scopes; separate model selection from untouched test.
- Export valid seven-day predictions, evaluation, provenance and refusal reasons. Validate checksums and row/schema integrity.
- Generate a small deterministic synthetic `website_demo_bundle.zip` and document how to regenerate it.

**Milestone 4 — Vue website shell and import layer**
- Scaffold Vue 3/TS/Tailwind/Router/Pinia. Build import inspector + schema validator + role switcher + run selection.
- Implement `ImportedBundleForecastDataSource` before any elaborate dashboards; verify it can load regenerated real notebook outputs.

**Milestone 5 — actual demo dashboards**
- Researcher: source dataset preview, notebook-result import, model metrics, data quality, ablation, seasons, area trends.
- Seller: own category/product seven-day forecasts, time curves, statuses and valid stock indicators.
- Customer: synthetic profile, nearby trends and explained recommendations.
- Add filters, export charts/tables, accessibility, responsive layout and empty/error states.

**Milestone 6 — end-to-end tests and defense rehearsal**
- Clean Colab run → exported ZIP → website import → switch stores/customers → compare models → export report.
- Validate no external API dependency or real private data in website build.
- Write capstone-friendly explanation of dataset origin, cleaning, features, training, evaluation, results, limitations and future service migration.

A single Codex task may implement all milestones *sequentially*, with tests between milestones; it should never skip tests, replace missing data with fabricated metrics, or declare success simply because UI cards render.

## 13. Definition of done (current scope)

- [ ] A fresh Colab session can install the repo, load the notebook, and run the deterministic example to completion on CPU.
- [ ] Dataset sources and feature groups (sales, event, geography, optional behavior) are documented and validated.
- [ ] All model evaluations are chronological, comparable, leakage-safe, and report baselines.
- [ ] The three forecast scopes are present where sufficient data exists, including products and store-specific category predictions.
- [ ] Export bundles follow one documented `schema_version`; ZIP file checksums and schema validations pass.
- [ ] A static Vue website supports preview-only source bundle import and opens a real notebook-generated result bundle with working charts and role-specific pages; it never claims browser preview is actual Python ML execution.
- [ ] Synthetic researcher, store and customer identities work without implying production security; public assets contain no real customer details.
- [ ] Changing simulated season definitions in UI alone does not imply that predictions changed without retraining.
- [ ] Website can import at least two runs, switch them, and produce an accurate comparison with data provenance.
- [ ] No FastAPI application is created, required, or run; future server integration remains documented only.
- [ ] Unit/integration/smoke tests pass, and remaining unknowns/limitations are written in README.

## 14. Code-review decisions that must be explicit

1. Will the notebook use a **shared pooled model per forecasting scope** or a different one by store? Default: pooled by scope, with store/category/product features and baselines for sparse entities.
2. Are outputs product-level or variant-level? Default: predict stable sellable variant where data supports it; optionally aggregate for a product-level display.
3. What constitutes a valid zero-sales day? Require complete reporting and active offering evidence; otherwise missing/unknown.
4. How are forecast levels reconciled? Explicitly choose hierarchy/reconciliation policy; never silently show inconsistent totals.
5. Which geographic basis is selected? Default store-origin, separately labeled buyer/delivery geography if available.
6. What is the future issue timestamp? Make it explicit, consistent and Asia/Manila aware.
7. Which data can be loaded by static website? Default synthetic and fully sanitized demonstration exports only; research bundle stays private.
8. How to handle model artifacts? Trusted Python-only path; never in frontend bundle.
9. What should seasonal experimentation prove? Report whether features actually improve out-of-time accuracy; avoid assuming holidays cause an observed uplift.
10. What happens when data are insufficient? Show a clearly described nonpublishable status or baseline fallback, never invented certainty.

## 15. Initial Codex task framing (when implementation is authorized)

> Rebuild the `bale_ml` repository **on a newly created branch** as a research+simulation monorepo. Use `BALE_ML_NOTEBOOK_REVISION_SPEC.md` as the ML methodology/data-contract specification and `BALE_ML_MONOREPO_MASTER_PLAN.md` as architecture/frontend/export/roadmap specification. Preserve history and verify a clean working tree before deleting tracked files from the new branch. Build a single reusable Python package used by the root Colab notebook; do not copy ML logic between notebook and future server. Implement a Vue 3 + TypeScript + Vite + Tailwind static simulation website in `website/` that imports a versioned, validated, synthetic-safe result bundle generated by the notebook. Include researcher, store-owner and customer demo roles, interactive charts and geographic/seasonal insights, import/export and automated tests. **Do not implement FastAPI, background jobs, production Bale integration or real account authentication yet.** Verify notebook-to-export-to-website end to end and document exact commands and limitations.

---

### Relationship to the earlier notebook specification

This document intentionally **does not replace** the detailed dataset and methodology specification. Keep its feature-engineering, cleaning, target definitions, chronological splits, metrics and ablation criteria intact. The current master plan determines *where components live*, *how notebook results reach the website*, and *how the future API can reuse the model implementation*.
