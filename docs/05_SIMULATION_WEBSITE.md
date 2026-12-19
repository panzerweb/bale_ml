# Static Simulation Website — Functional and UI Requirements

**Current revision:** synthetic-only store Overview, Seasonal Demand and Geographic Sales use imported v2 aggregates and a pinned polygon map. Preserve researcher/customer views and v1 imports; see [STORE_OWNER_REVISION.md](STORE_OWNER_REVISION.md).

## Goal

Create an interactive **research/demo website** that reads and visualizes notebook-produced results. It must work independently of FastAPI, Python runtime, production Bale, private user accounts and remote databases. Its focus is **clarity, truthful provenance, reproducibility and readable role-specific insights**.

## Technology and structure

- Vue 3 Composition API, TypeScript, Vite, Vue Router, Pinia, Tailwind CSS.
- Apache ECharts for chart series, comparisons and forecasts. Leaflet for optional **sourced** barangay points or polygons (otherwise use a geographic comparison table/heatmap).
- Zod for runtime schema checks; JSZip + browser File API for local ZIP import; Vitest/component tests and Playwright or equivalent browser smoke tests where available.
- No server, cloud API, production authentication, web requests for sales records, or upload of imported content to an external service.
- Keep data access behind `ForecastDataSource` interface (`listRuns`, `getMetrics`, `getStoreForecast`, `getAreaTrends`, `getRecommendations`, etc.) implemented today by `ImportedBundleDataSource` and replaceable later by an API adapter.

## Suggested navigation

```text
/                              Intro / data provenance / choose run
/import                        Import a website results ZIP, inspect source ZIP locally
/research/overview             Dataset overview + experiment status
/research/quality              Cleaning, coverage, quarantine/refusal counts
/research/models               Model metrics per forecast scope, baselines and fold plots
/research/features             Ablation / feature availability / importance caveats
/research/geography            Barangay category trends and optional sourced map
/research/seasons              Event calendar, overlapping seasons, event vs normal
/research/export               Export current charts, summary CSV/JSON, report
/stores                        Choose simulated seller identity
/stores/:storeId               Own category forecasts, predicted product ranking, 7-day curve
/customers                     Choose synthetic customer persona
/customers/:customerId         Nearby trends and explained recommendations
/about                         Provenance, target meaning, methodology, limitations
```

Use an app-level imported run selector and simulation role/persona switcher. Named persona labels must be natural (e.g. **Tindahan ni Aling Nena — Store Owner**, **Mika — Customer**); avoid `Demo User 1`, `Store-Demo`, etc. A persistent top-level badge or note must disclose **Synthetic / Simulated Data — Not Actual Store Sales**; no requirement to put `Demo` inside the person's/store's *name*.

## Researcher workflow

1. Open website and import `website_demo_bundle.zip` (or load deliberately packaged tiny synthetic bundle).
2. Validate manifest, schema version, file hashes, role data and provenance; show errors clearly.
3. Display dataset ID, source type, source time range, participating stores, number of categories/products, forecast issue date, model versions, coverage/limitations.
4. Select task `area_category` / `store_category` / `store_product`, candidate algorithm, data scenario and run for comparisons.
5. Visualize ranked algorithms (MAE/RMSE/WAPE with row counts), baselines and time-fold history. Empty/insufficient results must render an honest message, not a fabricated chart.
6. Explore cleaning, coverage and refusal counts; seasonal event effects and feature ablations; map or table of **store-origin** sales patterns.
7. Export selected chart image (if implemented), current filtered table CSV and an HTML/printable report generated from actual imported values.

**Raw source import inspector:** Accept user-selected CSV or input ZIP strictly for **client-local preview** of field names, file names, row counts and sampled records. Never process raw user data as trained forecasts. Avoid persisting raw data by default; warn against uploading real private transactions to a shared computer/browser.

## Store owner workflow

1. Choose an imported synthetic store via a searchable natural-name list.
2. View its own category ranking for next 7 days, historical actual-vs-predicted series, and top forecast products/variants.
3. Show season overlaps/relevant local area trends as **context**, not the primary seller leaderboard.
4. Filter by forecast horizon (day 1–7), category, product, status; offer CSV export for the selected store.
5. Stock warning only if valid availability/current stock is provided; otherwise show “Inventory data unavailable” rather than inventing stock alerts.
6. No seller-specific views may silently include another store's forecast rows.

**Privacy note:** This is a frontend-only simulation with public synthetic data. Its filters are **not** a security boundary. Never bundle sensitive real seller/consumer data assuming a role selector protects it.

## Customer workflow

1. Choose an imported synthetic customer profile with a natural first name (e.g. **Mika**, **Carlo**).
2. Display matching nearby synthetic store products and geographically relevant trends, with source/area labeling.
3. Show recommendations with concrete reasons (“frequently browses beverages”, “popular among participating stores near Gredu”) rather than unsupported scores or fake confidence intervals.
4. Show product availability only when the imported report includes evidence; otherwise label unknown availability.
5. Explain that recommendations are an **explainable rule-based simulation** unless separately trained/evaluated.

## Shared import/export UX

- Two clearly different upload widgets: **Import forecast results** and **Inspect raw dataset**. The latter must say “does not train models.”
- Import errors: wrong ZIP type, missing `manifest.json`, wrong schema version, failed checksum, malformed date/forecast, unknown category/store ID, oversized archive, path traversal, unexpected executable or binary file.
- Keep `run_id` distinct. Compare multiple compatible runs, disclose dataset differences and source overlap; never compare raw MAE as a universal ranking across unlike target scales.
- Export reports in local browser as downloaded CSV/JSON/printable HTML. No fabricated data in export; include data provenance and generated_at.
- A new season configuration uploaded in the website can be *previewed*, but does not change model predictions until Colab **re-trains and re-exports** results.

## Accessibility and quality

Responsive mobile/desktop layout, keyboard-accessible controls, chart data tables, readable empty states, low-motion loading, visible selected filters, unit labels, chart tooltips containing target and date, clear synthetic status, and no fake “open now” business information. Support idempotent import and role/run switching without stale state.

## Acceptance demo

A valid tiny notebook-generated ZIP → import → researcher metrics table with real matching values → choose `Tindahan ni Aling Nena` → its store-only top product forecast → choose `Mika` → customer recommendations with reasons → export a report with matching values → import invalid ZIP and show a controlled error. No backend running.
