# BALE — Product Demand Forecasting Notebook Revision Specification

**Artifact:** Codex implementation brief for a new/revised Google Colab Jupyter notebook (`.ipynb`)  
**Status:** Design specification; implementation and experimental results are not yet complete  
**Source notebook inspected:** `Bale_Backend_Demo_Colab.ipynb` (33 cells; existing-store synthetic demonstration)  
**Primary objective:** Forecast product demand using geographic sales trends, seasonal events, and user buying behavior, and produce different useful insights for customers and stores.  
**Boundaries:** **Notebook-only prototype. Do not integrate into the production Flutter app, existing FastAPI backend, PostgreSQL, Celery, or a simulation website yet.**

> **Instruction to Codex:** Read this entire file **and** the existing `Bale_Backend_Demo_Colab.ipynb` before editing. Use the notebook as a working baseline, but change its data contracts and forecasting scopes where necessary. Produce a runnable, documented Colab notebook, not a collection of pseudocode. Preserve good safety and evaluation practices from the existing notebook. **Do not claim a new feature is implemented unless it is demonstrably executed and verified.**

---

## 0. Quick start for Codex

**Desired deliverables**

1. `Bale_Product_Demand_Forecasting_v2.ipynb` — the revised notebook, with Markdown explanations before each significant code section.
2. `BALE_ML_DATA_DICTIONARY.md` — the exact input/output schema, field definitions, units, requiredness and availability semantics.
3. `BALE_ML_EXPERIMENT_GUIDE.md` — beginner-friendly instructions for running one dataset, repeating runs, reading metric tables, and interpreting limitations.
4. A small reproducible set of **synthetic demonstration fixtures**, including a normal case and edge cases; generate these locally without exposing personal information.
5. A repeatable validation/check routine, inside the notebook or as testable helper functions, showing pass/fail results for the acceptance tests in Section 21.
6. An example exported results ZIP from a verified synthetic run **if the environment allows execution**. If it cannot run, state exactly which cells/tests were not executed, not that they passed.

**Implementation order**: reproduce legacy baseline → configurable input + cleaning → scope-specific daily panels → geographic/seasonal features → product forecasts → behavior features → chronological evaluation and ablations → visualizations → exports and checks. Separate *required* from *data-dependent* capabilities; avoid making incomplete optional datasets block all base forecasting.

**Notebook defaults**: CPU runtime; `FORECAST_DAYS=7`; `RANDOM_SEED=42`; `SOURCE_TIMEZONE='Asia/Manila'` only if source timestamps are documented as Manila local; no network connection to the Bale app.

---

## 1. Research objective and how it translates into the implementation

### Objective from the capstone discussion

> Machine Learning-Based Demand Forecasting: Forecast product demand using machine learning models that analyze geographic sales trends, seasonal events, and user buying behavior, generating separate demand insights for each customer and each store.

### Operational interpretation

| Research phrase | Operational meaning | Notebook evidence/output |
|---|---|---|
| Product demand | Primarily **future completed-sales units**, used as a proxy for demand; not unobserved demand when unavailable or out of stock | Daily 7-day numerical sales forecasts, with target limitations explicit |
| Geographic sales trends | Differences and changes in participating-store sales by location over time; optionally customer delivery-area purchasing when source supports it | Area/category history, trends, comparisons, geographic features and map-ready outputs |
| Seasonal events | Known calendar indicators for holidays, marketing seasons and special campaigns | Event calendar, event-derived features, seasonal comparisons and ablation |
| User buying behavior | Aggregated, historical purchasing and interaction patterns available **before forecast issuance** | Counts/rates/trends for purchases, views and cart activity; optional customer-specific preference insights |
| Insights for store owners | **The store's own** likely high-demand categories, individual products/variants and trend/stock context | Store/category, store/product forecast outputs and owner-view demo summaries |
| Insights for customers | Trending relevant products/categories near the customer; optionally personally relevant catalog items | Geographic trends + separate rule-based recommendation prototype, only where sufficient data exists |

**Do not conflate three different things**: (a) sales forecasting, (b) retrospective trends, and (c) personalized recommendations. A recommendation is not automatically a prediction of that customer's future quantity purchased. If individual-customer numerical forecasting is not implemented, make that limitation explicit instead of implying the objective has been completely satisfied.

**Do not claim real-world forecasting accuracy based on synthetic fixtures.** Synthetic experiments verify the pipeline and illustrate behavior; real-world performance claims require appropriate actual data and held-out evaluation.

---

## 2. Scope and priorities

### Required in the first working revision (P0)

- [ ] One runnable Google Colab notebook; clean CPU `Runtime > Run all` path.
- [ ] **Synthetic and real-data modes**, clearly labeled, with verifiable input manifests and no synthetic-only hard lock in real mode.
- [ ] Consistent validation/cleaning of transactions, product catalog and location identity; structured quarantine/audits.
- [ ] Daily **area/category**, **store/category**, and **store/product-or-variant** history and forecasts where adequate records exist.
- [ ] Configurable overlapping season/event definitions and leakage-safe event features.
- [ ] Geography features based on the selected store-origin scope, with optional buyer-area analysis when data exists.
- [ ] Retain baseline algorithms: Random Forest, XGBoost, LightGBM; retain naive benchmarks.
- [ ] Chronological backtesting with identical evaluation records for models within each task; **no random row split**.
- [ ] Clear metric tables, per-scope scores, baseline comparison, ablation study and forecast visualizations.
- [ ] Owner-specific outputs with store identity and no cross-store private transaction details.
- [ ] Detailed ZIP export with metadata, checksums, figures, prediction rows, metrics and readable report.
- [ ] Missing-data/coverage handling and refusal reasons; no silent replacement of unknowns with zero.

### Required when the relevant optional data is supplied (P1)

- [ ] Aggregate historical user interactions (views/cart/purchases) without future-event leakage.
- [ ] Historical price/discount/promotion/stock-availability features with accurate availability timestamps.
- [ ] A **separate, clearly labeled customer-insight prototype** using privacy-safe profile preferences, store availability and local trends; it may be deterministic/rule-based rather than an additional ML model.
- [ ] Customer destination-area analysis only when a legitimate, documented and reliable location field is supplied.

### Not required now (P2 / future work)

- [ ] Flutter UI, FastAPI endpoints, database importers, Celery scheduling, login implementation or deployment.
- [ ] Live price/stock syncing or externally hosted interactive website.
- [ ] Deep learning, per-user prediction models or complex recommender training without enough user history.
- [ ] Guaranteed prediction intervals; only add validated, calibrated intervals in a separately described future version.
- [ ] Quantifying **lost demand** during stockouts without suitable supporting observations/assumptions.

---

## 3. What the current notebook already does — preserve rather than discard

The inspected source notebook is a standalone demonstration. It contains **33 cells** and these relevant components:

- Synthetic ZIP upload for `Bale_Backend_Demo_Inputs.zip` with a SHA-256 manifest; currently **requires** `generator_version='backend-catalog-synthetic-v1'` and `data_kind='synthetic'`.
- Existing code has **14** transaction columns in `REQUIRED_COLUMNS`, despite one Markdown cell saying “15”; **use the actual code as the reference and correct the documentation mismatch**.
- `clean_transactions`, `canonical_area`, `parse_timestamp`: timestamp handling, alias normalization, positive quantities, exact deduplication, conflicting-record quarantine, status filtering, and location checks.
- `prepare_coverage`, `daily_panel`, `eligibility`: reporting evidence, `known_at` cutoff behavior, withheld incomplete days, cohort consistency, sparse-history refusal.
- `feature_row`, `training_examples`: existing day-of-week/day-of-month/month/weekend, lag features **1/7/14/28**, and rolling mean/std **7/14/28**.
- `build_estimator`: Random Forest, XGBoost, LightGBM; `last_week`, `weekday_average` baselines.
- `predict_seven`: seven-day **recursive** predictions, with earlier predicted values used as later-day lags (never later actual values).
- `evaluation_windows`, `backtest`, `evaluate_scope`: repeated historical seven-day windows, identical scoring records, first-stage model selection by MAE, later-stage comparison against a baseline.
- Geographic scope `GROUP=['area_id','category_id']`; store scope `STORE_GROUP=['store_id','area_id','category_id']`. **No product-level model scope yet.** Store and area totals are explicitly independently modeled and may not sum exactly.
- Notebook-only charts/maps, results ZIP, audit/metric JSONs, version metadata, saved joblib model, reload-prediction parity checks.

**Important limits of legacy behavior to document or improve**:

1. The uploaded ZIP contract is synthetic-only; make real data possible by controlled mapping/validation rather than disabling checks.
2. The target is **recorded completed-sale units**, not all true demand.
3. Legacy store/product insights do not exist; adding product granularity needs new product catalog and offering/coverage semantics.
4. Legacy feature engineering has **basic calendar variables**, but does not actually read a configurable event calendar or customer interactions.
5. Current area and store predictions need not reconcile; retain clear labels and decide explicit reconciliation policy for v2.
6. Historical evaluation depends on evidence known at issue time; retain `known_at` and audit limitations.
7. The existing notebook chooses among models with validation MAE and applies a second-stage baseline gate using later scores. Those second-stage scores are **not an untouched final test after that decision**. Revise the protocol so model development/selection and final reporting are not conflated.
8. Do not silently imply stockout/closed days were observed as zero. The old `coverage` fields require careful interpretation; strengthen product-level coverage.

**Backward compatibility:** preserve ability to run a compatible legacy synthetic fixture in `legacy_synthetic` mode, or provide a documented migration adapter and a pass/fail parity test for previously supported behavior. Do not promise numerical parity for changed feature sets; compare **legacy-compatible** mode against the original.

---

## 4. Clear definitions: target, time, identity and units

### Forecast targets

1. **Area/category daily units**: summed completed-sale sellable units from participating stores in one area/category/day, where reporting is complete.
2. **Store/category daily units**: summed completed-sale units in one store/category/day, where reporting is complete.
3. **Store/product or store/variant daily units**: summed completed-sale units of a specific sellable identity in one store/day, where the product was offered and evidence is sufficient.

**Target naming:** `completed_sale_units_v2` (or equivalent documented name). If refunds/returns are not reliably reconciled, call it **gross completed-sale units**; never label it net demand. If refunds are reliably supported, create a *different target version* and separately evaluate it.

**Units:** one sold sellable pack/variant counts as one sold unit unless the source explicitly provides a consistent normalization. Never add kilogram, liter or package mass as if they were interchangeable. Store and report `unit_label`, `unit_policy`, product/variant identity and category mix. Mixed-category totals are “recorded sellable units”, not physical consumption.

**Default horizon:** 7 calendar days, daily resolution, with weekly totals derived by summing seven daily predictions **only when all seven dates are available**. Do not state that a seven-day model supports 30-/90-/180-day future forecasting. Historical 90-/180-day visualizations are lookback windows, not forecast horizons.

**Prediction time:** define one consistent issue time, e.g. 00:15 Asia/Manila after each reported day closes. A historical observation/interaction/promotion may influence the forecast **only if its `known_at` is on/before that issue timestamp**. The configuration/metadata must store the issue-time policy.

**Geographic semantics:**

- `store_area_id`: barangay containing the seller/store. Default area/category forecasting uses this.
- `buyer_area_id`: barangay of buyer/delivery destination **only if known and legitimate for that transaction**. Keep as a separate analytical dimension, never silently substitute it for store location.
- Do not claim the model knows true resident demand by barangay; it knows recorded purchases by participating stores or known destination areas.
- Avoid precise customer GPS in ML training exports; use area IDs and privacy-appropriate aggregation.

---

## 5. Dataset strategy: one coherent collection of related tables

**Not four disconnected CSVs fed directly to the estimator.** A single experiment dataset is a **bundle of related tables** linked by stable IDs. You may run the same notebook separately for multiple bundles (normal, dirty, sparse, seasonal, geographic, real). Each run retains its dataset ID, dates and source type.

### 5.1 Input bundle layout

```text
bale_ml_input.zip
├── dataset_manifest.json          # REQUIRED
├── transactions.csv              # REQUIRED
├── stores.csv                    # REQUIRED
├── products.csv                  # REQUIRED
├── categories.csv                # REQUIRED
├── areas.csv                     # REQUIRED for geographic interpretation
├── coverage.csv                  # REQUIRED for trustworthy evaluated sales histories,
│                                # except an explicit, flagged assumption-only demo
├── seasonal_events.csv           # REQUIRED for seasonal feature analysis
├── product_offerings.csv         # STRONGLY RECOMMENDED for product-level zero-day semantics
├── inventory_daily.csv           # OPTIONAL, but stockouts/closures must not be guessed
├── promotions.csv                # OPTIONAL
├── user_events.csv               # OPTIONAL for interaction-based buying behavior
├── order_buyer_areas.csv         # OPTIONAL; carefully validate buyer geography
└── customers_demo.csv            # OPTIONAL; synthetic/pseudonymous ONLY for demo insights
```

Use a **safe ZIP reader** (no path traversal or duplicate entries, file count/size limits). Validate a manifest of SHA-256 hashes. Keep legacy ZIP support through a separate adapter. Support a local directory of CSVs as an alternative where practical.

### 5.2 Manifest example

```json
{
  "schema_version": "bale-ml-input-v2",
  "dataset_id": "demo-panabo-seasonal-001",
  "data_kind": "synthetic",
  "timezone": "Asia/Manila",
  "start_date": "2025-01-01",
  "end_date": "2026-12-31",
  "generated_at": "2026-12-12T00:00:00Z",
  "files": {
    "transactions.csv": "<sha256>",
    "stores.csv": "<sha256>"
  }
}
```

The date range and hashes above are **illustrative**. In the actual generated bundle all included files must have verified SHA-256 values. `data_kind` must be one of `synthetic`, `real`, `mixed` (and mixed must disclose which components are synthetic), or a separately documented legacy mode. **Never infer data_kind from the file name.**

### 5.3 Required and optional table contracts

#### A. `transactions.csv` — transaction line records (required)

**Legacy-compatible minimum fields** (14 actual fields used in current code):

```text
transaction_datetime,known_at,transaction_id,transaction_item_id,
transaction_status,store_id,city,barangay,product_id,variant_id,
category_id,quantity,unit_label,sales_channel
```

**Optional/additive fields:** `unit_price`, `currency`, `order_id`, `promotion_id`, `buyer_area_id`, `customer_id_hash`, `refund_reference_id`, `source_system`, `source_event_id`.

Rules:
- `transaction_datetime`: actual sale time; `known_at`: when the notebook's source could have known the record.
- `transaction_item_id` must uniquely identify a sale line **within** a transaction and source channel/store identity. Determine proper deduplication keys explicitly.
- A category is derived or cross-checked against the **product/variant catalog** at sale time; if contradictory, quarantine or reconcile using reviewed historical catalog information.
- Only supported completed status counts positively; voided/cancelled excluded; refunds/returns need explicit rule and separate audit.
- `quantity` numeric, finite, **strictly positive** sale quantity before aggregated zeros are created. For quantity units, if fractional selling units are valid, document policy; otherwise enforce integer units.
- No personally identifying customer names, email addresses, phone numbers or street addresses in exported ML tables.

#### B. `stores.csv` — store registry (required)

Required: `store_id`, `store_name`, `store_area_id` (or city/barangay mappable to `areas.csv`), `active_from`; recommended: `active_until`, `store_type`, `known_at` or effective-record history. Stable identity; display labels may change.

#### C. `products.csv` and `categories.csv` — catalog (required)

`products.csv` recommended columns: `product_id`, `variant_id`, `category_id`, `product_name`, `variant_name`, `unit_label`, `active_from`, `active_until`, `known_at` or catalog snapshot version.  
`categories.csv`: `category_id`, `category_name`, optional `category_group`.

A **product** can have multiple variants (e.g., 500 g vs 1 kg pack). Define an explicit decision:
- **Primary forecast granularity:** `store_id × product_id × variant_id × day` when a stable variant identity exists, then aggregate variants for “top products”.
- Fallback: `store_id × product_id × day` only if source catalog has no stable variants and unit interpretation is consistent.
- Never mix incompatible units/variants without a disclosed aggregation policy.

#### D. `areas.csv` — geography (required)

`area_id`, `city`, `barangay`, `latitude`, `longitude`, `coordinate_source`.

Coordinates should be safe **representative barangay points** (verified or clearly illustrative), **not private customer home locations**. Normalize aliases against a reviewed registry; do not fuzzy-merge unreviewed barangays.

#### E. `coverage.csv` — reporting and stock-status evidence (required for trustworthy evaluation)

Retain compatible fields: `store_id`, `category_id`, `date`, `participation_status`, `reporting_status`, `operating_status`, `availability_status`, `known_at`, `coverage_source`; include area ID or mappable city/barangay.

Crucial: store/category completeness **does not prove an individual product was stocked/offered**. Add `product_offerings.csv` and/or product-level coverage to distinguish:

- Report complete + offered + available + no sales = **true observed zero**.
- Report missing/partial = **unknown**, not zero.
- Product not listed/offered yet or discontinued = **not eligible**, not zero by default.
- Confirmed out-of-stock = **censored sales/unknown latent demand**, not ordinary zero demand; withhold that day from standard unqualified demand scoring or tag and stratify carefully.
- Store closed = no opportunity to sell; preserve a closed/availability signal and define whether the scope targets actual open-day sales or calendar-day sales. Do not silently fold closure into “unpopular product”.

#### F. `product_offerings.csv` (strongly recommended)

`store_id`, `product_id`, `variant_id`, `effective_from`, `effective_until`, `status` (`active`, `inactive`, `unknown`), `known_at`. Needed for product-level daily panels when an item has no transactions.

#### G. `seasonal_events.csv` — central event definitions (required)

Suggested columns: `event_id`, `event_name`, `event_type`, `date_start`, `date_end`, `recurrence_rule`, `geographic_scope`, `known_at`, `priority`, `is_active`.

Store **actual calendar dates per year** for movable events; a recurrence rule can be an aid to generation, but the resolved per-year dates are the model inputs. All date ranges inclusive and Manila-local by default. **Overlapping events are allowed.** Version the calendar and record when each event/campaign was known; otherwise historical backtests might leak later planning decisions.

**Starting definitions (app-configurable, not assertions about observed effects):**

| ID | Label | Dates / notes |
|---|---|---|
| `ber_months` | Ber Months | September 1–December 31 |
| `christmas_shopping` | Christmas Shopping Season | December 1–31 |
| `valentines_shopping` | Valentine's Shopping Season | February 1–14 (configurable lead-in) |
| `halloween` | Halloween | October 31 (with optional pre-event lead-in) |
| `undas` | All Saints'/All Souls' observance | November 1–2; may include a pre-event period |
| `november_campaign` | November Promotional Season | November 1–30 **only if separately configured**; do not mislabel all of November as Halloween |

Other local events (town fiestas, school seasons) can be added, but only with appropriately sourced/configured dates and label them as modeled definitions, not proven causes of demand.

#### H. `promotions.csv` (optional)

`promotion_id`, `store_id`, `product_id`/`variant_id` or `category_id`, `start_at`, `end_at`, `discount_pct` or applicable price, `known_at`. Use promotion features **only when they were publicly scheduled/known as of forecast issuance**. Do not leak future unannounced promotions or retrospectively fitted uplift.

#### I. `user_events.csv` (optional)

`event_id`, `known_at`, `event_datetime`, `customer_id_hash`, `store_id`, `product_id`, `variant_id`, `category_id`, `event_type` (`view`, `add_to_cart`, `purchase`), optional `quantity`, optional `buyer_area_id`, `source`. Explicit event deduplication, bot filtering when supported, consent/legal basis, and data retention rules are required. If no reliable interactions are available, **disable related features cleanly** and mark the ablation unavailable.

Note: completed purchases should reconcile to transactions; do not **double count purchase quantity** from both event and transaction tables.

#### J. `order_buyer_areas.csv` and `customers_demo.csv` (optional)

Use area-level buyer locations only when legitimately and consistently recorded; define whether the area represents delivery destination, pickup location or a chosen home area. `customers_demo.csv` must contain **fictional/pseudonymous demo profiles** only. Personalized demo outputs should not leak real customer behavior or identities into exported public artifacts.

---

## 6. Dataset modes, import workflow and synthetic fixtures

### Modes

- `legacy_synthetic`: accept/migrate verified legacy ZIP safely; output baseline-compatible artifacts where practical.
- `synthetic_v2`: accept new manifest or generate a deterministic, fully labeled synthetic dataset and demonstrate new features.
- `real_v2`: accept actual operational CSV exports after mapping/validation; **never silently generate replacement transactions** when required inputs are missing.
- Optional `mixed`: only when each synthetic versus observed input is disclosed in the manifest and reports; do **not** publish mixed-data accuracy as real-world accuracy.

### Suggested user experience

1. Set `DATA_MODE`, file location or Colab upload.
2. Inspect manifest and show dataset name, date range, stores, products, categories, area count, rows, missing/optional tables and data origin.
3. Validate schemas and reference integrity before modeling.
4. Show blocking problems and quarantined rows with reasons; ask for corrections only when the run genuinely cannot continue.
5. Generate daily panels, features, experiments and outputs.
6. Save a self-contained ZIP and downloadable report.

### Fixtures to create

- **Normal fixture:** multiple stores, categories, products/variants, ≥ 12 calendar months, known scheduled events; clear but not perfectly deterministic seasonality; constant reproducible seed.
- **Cleaning fixture:** exact duplicates, conflicting IDs/quantities, cancellations, voids, invalid quantities, mismatched categories, messy aliases, missing IDs, source delays.
- **Coverage/stockout fixture:** true zero, partial report, late report, closed day, unoffered product, out-of-stock day.
- **Geography fixture:** two or more barangays with different measured sales patterns; demonstrate store-area vs buyer-area semantics if buyer areas exist.
- **Behavior fixture:** customer event history with missing/late/intermittent observations; verify no future look-ahead.
- **Seasonal fixture:** overlapping December features, Valentine's lead-in, Oct 31 Halloween, Nov 1–2 Undas, promotion/event distinction, shifting annual dates.
- **Cold-start fixture:** new store/product with insufficient history; must produce an explicit fallback or refusal, not fabricated precision.

**Keep the prior four synthetic scenario results** as historical baseline evidence, but do not assume new v2 model numbers must match them. Record data volume, dates, store count, eligible groups, and model versions when comparing.

---

## 7. Data validation and cleaning — dedicated notebook section

Provide separate **Markdown explanation**, **code cell**, **audit table**, and **pass/fail check** for each logical group:

### 7.1 Structural and relationship validation

- Required files/columns/types, date ranges, unique records and stable IDs.
- Validate foreign keys: transaction store/product/variant/category/area must exist in compatible source snapshots.
- Verify `transaction_datetime <= known_at`, coverage timestamps, timezone handling and no impossible chronology.
- Ensure a product/variant belongs to the declared category at the relevant event time; historical changes cannot be overwritten silently by current catalog labels.
- Validate positive finite quantities; consistent unit labels by sellable identity; percentages within valid ranges.
- Validate event periods and overlapping allowed; event IDs unique; unknown event definitions flagged.
- Validate source-file hashes, file count, schema version, data type/provenance.

### 7.2 Cleaning rules

| Problem | Required behavior |
|---|---|
| Exact duplicate completed lines | Count once; audit removed count |
| Same transaction line ID with conflicting facts | Quarantine all conflicting versions pending reconciliation |
| Cancelled/voided sales | Exclude from completed sale units; audit separately |
| Unknown/refunded statuses | Explicit reconciliation or quarantine; no arbitrary negative quantity |
| Zero/negative/nonfinite/non-numeric sale quantity | Quarantine invalid transaction |
| Missing store/product/variant/category identity | Quarantine; block affected aggregation if it cannot be reliably located |
| City/barangay aliases, case/spacing | Normalize only through deterministic reviewed mappings |
| Unsorted records | Sort by event time; totals invariant to input order |
| Partial/unknown reporting | Unknown daily target, **not zero** |
| Late transactions/coverage | History only includes records with `known_at <= issue_time` |
| Stockout or unoffered product | Preserve non-observed/censored status, not ordinary zero-demand label |
| Inconsistent catalog unit or category history | Flag/reconcile; never silently change historical outcomes |
| Future event/interaction information | Block from historical features if not known at issue time |

### 7.3 Cleaning audit outputs

Show counts of input, accepted, excluded, exact duplicate, quarantined and withheld records; audit by reason, file, store, category and product; coverage % by time and granularity. Export only **privacy-safe** aggregate audits publicly; keep raw quarantined records private/operator-only and never inject them into customer/store demo previews.

**Hard failure** for globally unresolvable identities or fundamentally incoherent schema. **Scoped refusal** for specific store/category/product histories that are incomplete; other valid groups may proceed.

---

## 8. Daily observation panel construction — explicit group keys

Prepare **distinct**, tidy daily panels with an observation status column, rather than merging all groups into an ambiguous matrix:

| Panel ID | Group key | Daily target | Usage |
|---|---|---|---|
| `area_category_daily` | `area_id, category_id, date` | Completed-sale units among declared participating stores | Geographic analysis, regional model |
| `store_category_daily` | `store_id, category_id, date` | Completed-sale units at that store | Seller category insight |
| `store_product_daily` | `store_id, product_id, variant_id, date` (where supported) | Completed-sale units per sellable item | Seller product insight |
| `buyer_area_category_daily` | `buyer_area_id, category_id, date` | Completed-sale units delivered/purchased in buyer area | Optional separate customer geography analysis |

**Important:** Store/city/area IDs are retained as attributes as necessary, but do not accidentally create different identity levels merely because a store moved (define movement history). Each daily record must carry `observation_status`, `coverage_source`, `known_at`/snapshot availability, `offered_status`, `stock_status` if known, and `data_kind`/quality flag. Time-varying store cohorts must be controlled and disclosed.

Create daily zero observations **only** when complete reporting and availability/offering rules justify them. Do not assume that a product with no transactions was offered and therefore had zero demand. Fail or mark unknown if the original data cannot establish coverage.

**Product-level eligibility:** Do not blindly apply category-level eligibility thresholds to every product. Define per-scope minimum complete dates, recent observed activity, cold-start policy and coverage thresholds in configuration, log the actual decisions, and compare only scoreable observations.

**Aggregation sanity checks:** valid completed transaction sums must equal eligible daily-panel sums under identical scope and observation filters; documented differences are allowed only because of explicit unknowns/exclusions. Include a reconciliation report.

---

## 9. Feature engineering — MAIN MACHINE LEARNING SECTION

Put **this section as a clearly marked large notebook chapter**, with subsections, feature dictionary tables, and code. It must be the most explanatory part of the notebook. State for every feature **where it comes from, why it might help, when it is known, how missingness is handled, and how it is encoded**.

### 9.1 Foundational rule: feature availability and leakage prevention

> At forecast issue date **T**, inputs may include observed signals with `known_at <= issue_time(T)` and future information that was genuinely **known in advance** (calendar, a scheduled announced promotion). They must **not** include actual future sales, future clicks, future cart additions, future late records, or retrospectively added event knowledge.

For recursive 7-day prediction, calculate lagged future sales using previously predicted values, **not** the held-out actuals. For a direct multi-horizon alternative, evaluate with the exact same information restrictions. Document the chosen strategy, and keep it consistent across candidates.

### 9.2 Feature groups and example feature dictionary

| Group | Feature | Meaning | Allowed availability |
|---|---|---|---|
| Calendar | `day_of_week`, `day_of_month`, `month`, `is_weekend` | Time-of-week/month effects | Known in advance |
| Calendar | `week_of_year`, `month_sin`, `month_cos` | Optional cyclical season/time | Known in advance |
| Sales lag | `lag_1`, `lag_7`, `lag_14`, `lag_28` | Previously recorded daily units | Observed only before T; recursively generated afterward |
| Sales rolling | `mean_7/14/28`, `std_7/14/28` | Historical trend and variability | Strictly past-only |
| Sales trend | `sales_change_7_vs_28`, `recent_nonzero_days_28` | Momentum and intermittency | Strictly past-only, safe denominators |
| Geography | `store_area_id`, optional `buyer_area_id` | Geographic identity | Valid mapped snapshot |
| Geography | `area_category_lag_*`, `area_category_mean_28` | Earlier local category sales trend | Strictly past-only and issue-time snapshot |
| Geography | `area_category_share_28` | Category's proportion of eligible area sales | Historical only; guard missing/partial denominators |
| Seasonal | `is_ber_months`, `is_christmas_shopping`, `is_valentines_shopping`, `is_halloween`, `is_undas` | Current/upcoming event flags | Calendar version known at issue time |
| Seasonal | `days_until_event`, `days_since_event`, `event_lead_window` | Proximity to event | Event definition known at issue time |
| Seasonal | `active_event_count`, `event_type_flags` | Overlapping events | Known calendar only |
| Behavior (optional) | `views_last_7d`, `carts_last_7d`, `purchases_last_7d` | Recent interest and transactions | Events known **before issue time** |
| Behavior (optional) | `conversion_rate_28d`, `repeat_buyer_count_28d` | Past behavior aggregate | Strictly past-only; stable denominator/privacy |
| Behavior (optional) | `category_interest_change_7_vs_28` | Historical change in attention | Strictly past-only |
| Price/promo (optional) | `current_price`, `discount_pct`, `scheduled_promotion` | Price and announced promotions | Must be known at issue time for forecast date |
| Availability (optional) | `was_in_stock`, `stockout_days_28` | Historical availability/censoring evidence | Strictly historical; don't present unobserved demand as known |
| Identity | `store_id`, `category_id`, `product_id`, `variant_id` | Series identity and pooling | Historical/effective mapping |

### 9.3 Sales history features

- Retain the current **1/7/14/28-day lags** and **7/14/28-day rolling averages/standard deviations** as the baseline feature set.
- Use lags/rolling windows **per independent series key**; never let one store's sales enter another store's own lag values.
- Compute rolling features from `shift(1)` or equivalent at each historical training target date; prevent inclusion of the target itself.
- Avoid infinite percentage growth: use safe denominator policies and a `missing_or_zero_denominator` flag.
- Do not treat an unknown day (`NaN` due to reporting) as ordinary zero; choose exclusion/flagging/fallback and explain.
- Allow pooled shared models across stores/products when sensible. Do not require one independently trained model per low-volume item.

### 9.4 Geographic trend features

For a store/category or store/product forecast, add **aggregated historical area-level category information** (e.g., last 7/28 days' area sales), while retaining a separate identifier for the individual store. This helps explore whether broader recorded local patterns add predictive signal to that store's sales.

**Pitfall:** If an area's category sales include the focal store, this can still be a valid historical predictor, but compute it strictly **as of issue time** and describe its meaning; consider an optional `area_excluding_store` feature if data volume allows. Avoid future category aggregates and self-target leakage.

Examples of outputs (not necessarily model input features): `area_category_units_7d`, `prev_period_units_7d`, `growth_pct`, `active_store_count`, `reporting_coverage`, trend classification. Compare geographic areas only within a like-for-like category, unit policy, coverage and time window. Do not call this independent geographic *causality*.

### 9.5 Season and event features

- Read events from `seasonal_events.csv` rather than hardcoding them in trained code.
- Create a separate binary feature for **each supported event label**; **overlaps allowed**. December 15 can be both `ber_months=1` and `christmas_shopping=1`.
- Keep Halloween **October 31** and Undas **Nov 1–2** distinct. A November-long marketing period is its own configured event.
- For lead-up effects, use a **preconfigured window** (e.g., 7 or 14 days) and test it, not a handpicked window chosen by looking at test outcomes.
- Resolve movable holidays for each year from reliable app-defined dates; store version and `known_at`.
- Calendar flags alone don't prove uplift; report observed historical associations and held-out effect on accuracy, not “Christmas causes sales to double”.
- Evaluate event-period errors separately where enough independent event examples exist. With one Christmas period, mark annual recurrence conclusions **limited**.

### 9.6 Aggregated buying-behavior features

- Historical interaction events: product page views, cart additions, completed purchases, repeat purchasing and measured conversion funnels.
- Aggregate to a supported key (e.g., `store × product × date` and/or `area × category × date`); use appropriate deduplication and event-date/known-date rules.
- Avoid incorporating the same completed-sale quantity twice via `transactions` and `user_events`.
- Treat views and cart adds as **signals of interest**, not completed demand.
- If user events have uneven logging coverage, add recording completeness/available-signal flags or disable the feature rather than equating “no events recorded” with “no interest”.
- Make interaction-based features **optional**, with no synthetic fill-in in `real_v2` mode.
- Never feed raw customer identifiers into the public forecasting output.

### 9.7 Historical price, promotions and stock features

- Include only prices/promotions scheduled or valid **and known** as of issue time. Define how to handle unknown future prices (e.g., last known price with explicitly logged assumption); do not peek at actual future price.
- Keep historical stockout or closure indicators for interpreting censored sale days, but avoid letting unavailable days be incorrectly used as true low-demand training targets.
- If no trustworthy availability history, omit stock features and label results as sales forecasting with stockout uncertainty.

### 9.8 Encoding, missingness, feature versions

- One-hot encoding or other suitable stable encoding for IDs; `handle_unknown='ignore'` where appropriate.
- Never fit encoders/imputers/scalers to all dates before a validation fold; place transformations inside fold-specific pipelines.
- Store `feature_version`, list of columns, source tables, missingness policy and transformation parameters in metadata.
- Provide a feature availability report showing which groups are enabled/disabled for each run and why.
- Optional features should be compared using **the same scoreable time/group records**, not different records that make the ablation misleading.

### 9.9 Worked feature example — use in notebook text

Assume a hypothetical forecast is issued on **December 10** for December 11. The model may use:

- Real recorded sales through December 10 available by issuance time.
- Past 7/28-day store and area/category sales summaries.
- Seasonal calendar flags saying December 11 is in Ber Months and Christmas Shopping Season.
- Earlier known page views and cart additions through issuance time.
- A future scheduled promotion **only if announced/known before issuance**.

It must **not** use December 11 actual sales, cart adds, page views or late transaction records which arrived after December 10's issuance.

---

## 10. Modeling design and task boundaries

### 10.1 Three primary numerical forecasting tasks

| Task | Model training group and predictors | Output audience |
|---|---|---|
| A. Area/category | Area/category history, calendar/season, relevant geographic/behavior aggregates | Researcher / geographic analysis; optional privacy-safe customer trends |
| B. Store/category | Store/category history + historical area signals + event + available behavior | **Store owner** |
| C. Store/product/variant | Store/product or variant history + store/category and area signals + event + behavior | **Store owner** |

Use **shared pooled models per task** where appropriate, not necessarily one model per store/category/product. The same algorithm can win differently across tasks. Record a separate model selection decision per task, with a baseline fallback if no learned model is meaningfully better.

### 10.2 Candidate methods

Required: `RandomForestRegressor`, `XGBRegressor`, `LGBMRegressor` and simple baselines:

- `repeat_last_week` (same weekday from last week)
- `average_last_four_matching_weekdays`
- Optional `recent_7d_average` / intermittent-sales baseline (clearly configured)

All candidates within a task must use the same eligible observations, issue dates, targets, forecasts and scoring keys. Hyperparameters can differ across algorithms but tuning budgets must be documented and fair; seed all relevant libraries. Provide a reasonable **no-tuning baseline first** and a separate, time-respecting tuning phase only if useful.

### 10.3 Product and category coherence

Store category and store product forecasts may be produced independently, meaning their totals **will not necessarily sum exactly**. **Do not silently add them and imply agreement.**

First implementation: keep category and product forecasts separate; export `aggregation_consistency_status='independent_unreconciled'` and a diagnostic table comparing category predicted units with sum of supported variants. Show category insights and product insights in separately labeled blocks.

Optional later enhancement: implement and evaluate an explicit hierarchical reconciliation strategy **only when the catalog/offerings have comprehensive coverage**. Test whether reconciliation improves or worsens held-out error before selecting it. Do not invent an “other products” number to force equality.

### 10.4 Cold start, inactive products and intermittent selling

- New store/product: explicit status and a simple supported fallback (e.g., previous category pattern), **only if evaluated and labeled**; otherwise withhold.
- Unoffered/discontinued product: exclude from predictions beyond valid offering dates.
- Very intermittent products: mark low evidence and compare against appropriate simple methods; never force near-certainty or convert unknowns into zeros.
- Unknown upcoming inventory: display a sales estimate **conditional on future availability**, with a limitation note.

### 10.5 Predicting 7 days

Retain recursive 1–7-day forecasting initially, with recorded sales/feature history at issuance and predicted future lag values for subsequent days. When using extra predictors for horizons 2–7, ensure their **future values are known in advance** or derived entirely from issue-time available information. For past-only interaction features, keep them at the latest known cut-off or implement a clearly documented decay/forecast assumption; **never populate them with actual future events**.

An alternative direct horizon-specific model may be added only as a separately evaluated experiment, not silently switched in the main result.

---

## 11. Chronological splitting, backtesting and honest evaluation

### 11.1 Why no random train/test split

Historical forecasting must mimic deployment: train on information available before a cutoff; predict the future seven days; compare with later complete observations. A random transaction-row split or global feature calculation can leak future information.

### 11.2 Recommended selection protocol

Use explicit, **non-overlapping chronological roles**:

1. **Development/training history** — fit candidate models before each historical cutoff.
2. **Validation walk-forward cutoffs** — compare methods, hyperparameters, feature sets and baselines on repeated 7-day forecasts.
3. **Untouched final-test cutoffs** — evaluate the **already chosen** method and baselines, with *no final-test-based retuning or winner selection*.
4. **Production-style forecast at the final eligible cutoff** — after reporting final-test results, retrain the chosen predeclared configuration on all appropriate history (including the final test period if it is now truly historical) to issue a new forecast. This output is *not itself* a test result.

The existing notebook currently has validation, reserved weeks and a later baseline gate. Preserve the useful walk-forward design but **do not call scores independent final-test evidence if used to change the published winner**. If a final-test gate is needed, mark it honestly as another selection stage and reserve a truly untouched later period for the final test, or report only descriptive post-selection performance.

### 11.3 Minimum available history

The existing notebook supports a simplified 84+ day workflow and uses four validation, four reserved, four final weeks if 180+ days exist. V2 should choose fold counts based on eligible data and explain refusals rather than hardcode a nominal 180-day requirement for all tasks.

Recommended evidence labels:

- **Development/smoke only:** not enough contiguous reliable data to support meaningful held-out evaluation.
- **Short-history evaluated:** enough eligible past days to perform at least two valid chronological future-week checks; seasonal conclusions limited.
- **Seasonally informative:** approximately 12+ months historical coverage, but many annual events may occur only once.
- **Stronger recurrent event evaluation:** preferably multiple annual cycles and multiple event examples; no blanket guarantee.

Each result must report actual dates, horizons, group counts, eligibility and refusal reasons.

### 11.4 Fair comparison across datasets

It is valid to upload **four bundles separately into the same notebook** with the same standardized procedure. Prefer identical calendar periods when explicitly benchmarking data conditions. But if sale volumes/targets differ across datasets, **never declare one dataset better because its raw MAE is numerically lower**. Compare candidate models *within* datasets, then assess repeatability and relative performance. Store whether datasets overlap in source stores/records.

### 11.5 Scoring rules

- Same held-out issue dates and identical scored keys (`task_scope`, group IDs, `forecast_date`, `horizon_day`) for all candidates in a task.
- Truth must be known and complete at the **evaluation snapshot**, never at the earlier model's issuance.
- Drop/withhold unscoreable truth **consistently across candidates**, disclose how many and why.
- Show metrics by scope, dataset, model, horizon day (1–7), group and seasonal vs ordinary periods (if sample is sufficient).
- Preserve group/store weighting policy in metadata; unweighted row MAE vs weighted business impact are different questions.

---

## 12. Metrics and selection criteria

### Required metrics

| Metric | Formula / meaning | Interpretation |
|---|---|---|
| MAE | Mean `abs(predicted - actual)` | Primary metric: average daily sellable units missed; lower better |
| RMSE | Root mean squared error | Penalizes larger errors more |
| Bias | Mean `(predicted - actual)` | Positive = overforecast; negative = underforecast |
| WAPE (%) | `100 × sum(abs(errors)) / sum(abs(actual))` | Relative total error; **undefined** when actual total is zero |
| Rows / valid groups / valid cutoffs | Sizes actually scored | Avoid conclusions from tiny or uneven samples |
| Baseline improvement | Difference or percentage vs strongest relevant simple baseline | ML must justify its complexity |

Do not invent R² as the central performance criterion for intermittent sales; it can be reported as an optional descriptive metric if appropriate. Display precision appropriately (not a misleading six-decimal leaderboard).

**Primary method selection:** lowest validation MAE for each scope, subject to a documented minimum relevant improvement / tie policy and baseline check. Do not claim small differences like 4.0548 vs 4.0607 are substantively meaningful without uncertainty/context. Keep unmodified test scores descriptive even if results disappoint.

**Additional required diagnostics:** actual vs predicted plots; errors over time; errors by horizon; biases during season vs normal; behavior-feature missingness; no-sales/low-volume performance; category/product/area breakdown; predictions vs coverage status.

---

## 13. Feature ablation — prove that added information helps (or does not)

To align the paper's objective with experimental evidence, train/evaluate identical methods using progressively expanded feature groups:

| Ablation ID | Features |
|---|---|
| A0 | Sales lags/rolling stats + minimal calendar + identity (existing baseline) |
| A1 | A0 + defined seasonal-event features |
| A2 | A1 + geographic trend features |
| A3 | A2 + historical buying-behavior features **only if real/quality-controlled signals exist** |
| A4 (optional) | A3 + documented price/promo/availability predictors |

**Critical controls**:

- For A0–A2, identical eligible rows and evaluation windows. For A3/A4, explicitly restrict to the same common coverage for a valid feature comparison; report unavailable ablations if doing so leaves insufficient evidence.
- Train and evaluate **within each task**; do not compare area/category MAE directly to product-level MAE.
- Preserve algorithms and tuning budgets when comparing feature sets; identify whether improvement is attributable to feature group in the *experiment* without overstating causal conclusions.
- An ablation may show no improvement or worse performance: **report it honestly**, and keep a simpler deployed candidate if supported.
- Export `feature_ablation.csv` including feature set, scope, algorithm, period, MAE, WAPE, scored rows, and differences from A0.

---

## 14. Separate customer insight prototype — not an extra forecasting task by default

**Goal:** demonstrate how customers could see personally relevant product discoveries without making false claims of numerical per-user forecasting.

### 14.1 Basic recommendation ranking (optional and transparent)

Use only synthetic/pseudonymous demo profiles or otherwise legitimately processed, minimal customer histories. Compute an explainable rank such as:

`relevance_score = category_preference_weight + recent_product_interest_weight + nearby_area_trend_weight + availability_weight`

Do **not** treat example weights as scientifically optimal. Expose and document the chosen rules; use only products listed by participating stores, filter by available/active items, show “Why suggested?” explanations. If no profile history, fall back to generic **nearby participating-store trends** rather than fabricate preferences.

### 14.2 Outputs

- `customer_demo_recommendations.csv` (synthetic example IDs only), with `demo_customer_id`, `product_id`, `store_id`, `rank`, `reason_codes`, `relevance_score`, `source_data_kind`.
- `nearby_trending_products.csv` by *verified area*, not raw consumer GPS.
- Optional profile cards in notebook with narrative disclaimers.

### 14.3 Separate evaluation

No purchase-forecast MAE for recommendations. If enough historical user activity exists, use time-held-out recommendation ranking metrics (e.g., Precision@K or Recall@K) with clear candidate and exposure definitions. Otherwise label recommendations **demonstration rules, not validated predictive personalization**.

**Privacy:** no real emails, names, phone numbers, exact addresses, or user-level raw events in public export ZIP. No seller access to individual customer histories. No invented consent or legal basis.

---

## 15. Notebook chapter/cell structure — required, readable and teachable

A notebook intended for a first-time ML student must have these explicit Markdown headings and clear code underneath. **Do not compress everything into two giant opaque cells.**

1. **Title, objective, scope and limitations** — what is actually predicted, from what kind of data.
2. **How to run this Colab notebook** — CPU runtime, ZIP upload or demo generator, notebook outputs.
3. **Install/import dependencies and versions** — pinned or reproducibly recorded versions, no reliance on unpublished private packages.
4. **Experiment configuration** — mode, timezone, dataset path, issue cutoff, 7-day horizon, random seed, eligibility policies.
5. **Dataset import and manifest validation** — files, hashes, schema, origin, dates.
6. **Dataset profiling / exploratory data analysis (EDA)** — row counts, periods, stores, categories, products, missingness, class/status distributions.
7. **Data Cleaning — Transactions** — deduplication, status filtering, quarantine, units and time.
8. **Data Cleaning — Catalog and Geographic Identities** — stable IDs, aliases, effective mappings and coordinates.
9. **Data Cleaning — Reporting Coverage, Stockouts and Missing Dates** — unknown vs zero, completeness audit.
10. **Daily Aggregation and Forecasting Targets** — area/category, store/category, store/product.
11. **Feature Engineering — Sales History** — lags, rolling stats, trends.
12. **Feature Engineering — Seasonal Events** — calendar source, overlaps, lead/lag dates.
13. **Feature Engineering — Geographic Sales Trends** — historical local aggregates; scope explanation.
14. **Feature Engineering — Aggregated Buying Behavior** — optional views/carts/purchases, time-safe aggregation.
15. **Feature Engineering — Promotions, Price and Availability** — optional, clear availability policy.
16. **Modeling Approach and Baseline Models** — candidate algorithms, recursive 7-day strategy.
17. **Chronological Data Splitting and Backtesting** — fold timeline, as-of filtering and eligibility.
18. **Model Training and Fair Comparison** — per-scope model training, reproducibility.
19. **Model Evaluation** — MAE, RMSE, bias, WAPE, sample counts, baseline comparisons.
20. **Feature Ablation Experiments** — A0–A4 (where possible), same-score-row checks.
21. **Final Model Selection and Limitations** — validation choice, untouched final test, no inappropriate retuning.
22. **Generate 7-Day Forecasts** — issue-time features, horizons, statuses.
23. **Geographic, Seasonal and Buying-Behavior Visualizations** — trends, event overlays, comparisons.
24. **Store Owner View / Product Demand Insights** — own store's categories and products.
25. **Customer Insight Demonstration (optional)** — nearby trends and explainable ranking, no claim of validated per-user forecast.
26. **Export Results and Reproducibility Metadata** — CSVs, reports, private/public separation, ZIP.
27. **Validation Tests and Run Summary** — test checklist, limitations, next steps.

For every ML chapter, include a plain-language callout answering **“What is this section doing?”, “Why is it needed?”, and “How does it support our capstone objective?”**

---

## 16. Visualizations and notebook-only dashboards

Visualizations should use actual generated outputs and the documented metric definitions. Do not invent a screenshot-like chart with dummy forecast values and present it as a result.

### Researcher visualizations

- Dataset profile: count and completeness of rows/stores/products/categories over time.
- Cleaning audit waterfall / quarantines by reason.
- Daily historical sales by scope; show missing days as gaps, not zeros.
- Geographic view: **barangay representative coordinates** and available category trend/forecast values, coverage and unit policy.
- Seasonal timeline with overlapping labeled event bars and historical sales overlays.
- Optional buying behavior funnels: views → carts → completed purchases, with event source caveats.
- Model leaderboard by **scope**, not mixed error scales; validation vs final-test clearly labeled.
- Actual vs predicted, forecast horizon error, WAPE/MAE breakdown, seasonal vs nonseasonal error.
- Ablation comparison showing whether extra features actually help.
- Comparison of store/category forecast vs sum of supported products as a coherence diagnostic.

### Store-owner preview

Provide a notebook widget or static/interactive table filtered to **one store_id**:

- Top **forecast categories** ranked by seven-day forecasted units (and meaningful trend labels if prior reference period complete).
- Top **forecast products** (aggregate variants carefully) with forecast units and traceable category.
- Historical vs next-seven-day graphs; available inventory/stock alerts **only if stock evidence supplied**.
- Forecast method, as-of date, data completeness and caveats.
- Store preview must never show another store's private transaction rows.

### Customer preview

- Trending categories/products for a chosen participating area (identify whether it is store-location popularity or buyer-location purchases).
- Optional fictional demo customer's preferences/recommendations, with rule reasons and confidence caveats.
- Only show products currently active/available where data confirms this; otherwise label availability unverified.

For geographic examples use Panabo barangays **only when the validated input contains them**. Do not fabricate a list of official barangays or geographic coordinates.

---

## 17. Export contract — researcher, seller demo and private artifacts

The notebook should create one timestamped, immutable run directory and verified ZIP. Suggested structure:

```text
run_YYYYMMDDTHHMMSSZ_<id>/
├── run_metadata.json
├── dataset_profile.json
├── data_validation_report.json
├── cleaning_summary.json
├── reporting_coverage_summary.csv
├── refused_forecast_groups.csv
├── feature_dictionary.csv
├── feature_availability.json
├── model_validation_comparison.csv
├── model_final_test_metrics.csv
├── model_backtest_predictions.csv
├── feature_ablation.csv
├── geographic_category_trends.csv
├── seasonal_event_summary.csv
├── area_category_daily_forecast.csv
├── store_category_daily_forecast.csv
├── store_product_daily_forecast.csv
├── store_owner_summary.csv
├── product_category_consistency.csv
├── customer_demo_recommendations.csv       # optional, synthetic/demo only
├── forecast_figures/                       # or flattened PNGs
├── run_report.md
└── private_operator/                       # separate private ZIP or excluded from shareable ZIP
    ├── quarantined_rows.csv
    ├── duplicates.csv
    ├── fitted_models.joblib
    └── restricted_history.csv
```

**Important security choice:** Joblib/pickle-style model serialization is unsafe to load from untrusted sources. Save/reload only notebook-generated **trusted** files locally. Do not place model binaries or quarantined/raw user records into customer-facing or generally shareable export bundles.

### Required forecast row fields

At minimum:

```text
run_id, dataset_id, data_kind, scope, group_key,
store_id, area_id, category_id, product_id, variant_id,
forecast_issue_time, forecast_date, horizon_day,
predicted_units, predicted_unit_label,
forecast_method, model_version, feature_version,
forecast_status, coverage_status, limitation_codes
```

Allow nullable IDs where a scope does not use that dimension; do not fill with arbitrary fake IDs. Include optional `last_7d_units`, `next_7d_total_units`, and trends only when supported by complete observations. Add human-readable area/store/category/product names through separate mappings for visualizations, not as sole identifiers.

### `run_metadata.json` must record

- Executed notebook/code digest and source notebook version.
- Dataset manifest/schema versions and verified source file hashes.
- Synthetic/real/mixed provenance and any source assumptions.
- Exact target definitions, scope keys, unit policy and horizon.
- Timezone, cutoff, as-of snapshot, issue-time policy.
- Feature groups enabled, feature column names, feature version.
- Candidate algorithms, hyperparameter settings, seed, dependency versions.
- Exact chronological validation and final-test dates.
- Model selection and baseline-gate rules, eligibility/refusal thresholds.
- Count of scoreable groups/rows per model/task and coverage.
- Whether store/product/category forecasts are reconciled.
- Any missing optional data and limitations.
- Export file hashes and reload-prediction parity status for locally saved trusted models.

**Fail export verification** if expected files are missing, hashes disagree or saved-model prediction parity fails (when persistence enabled).

---

## 18. Technical structure and implementation guidance

- Use pandas, numpy, scikit-learn, xgboost, lightgbm, matplotlib; optional plotly/folium/ipywidgets only where compatible. CPU execution must work without GPU.
- Prefer **pure, testable helper functions** for data validation, cleaning, panel generation, feature creation, folds, metrics, export. A self-contained Colab notebook may embed them in well-labeled cells; if extracting modules, supply all files and keep the first-run upload/run workflow straightforward.
- Use a central config object/dataclass, no untracked mutable globals for feature definitions. Config changes must invalidate/check incompatible cached models.
- Seed libraries and deterministic fixtures; record library versions; avoid relying on deprecated APIs when updating dependencies.
- Prefer `Pipeline`/`ColumnTransformer` to avoid fitting encoders outside the fold.
- Avoid `DataFrame` concatenations in extremely tight per-row loops if performance becomes problematic, but prioritize correctness first.
- Use strict keys in merges (`validate='one_to_one'`, `many_to_one` etc.) and explicit sorting to avoid silent row multiplication.
- For any map display, representative coordinates are **metadata**, not predictors unless justified and evaluated.
- Keep charts usable with 3 stores and 200 stores; use filtering, sampling of displayed points without sampling score rows, and tabular exports.
- Avoid writing the notebook as a production service; do not create API endpoints or DB migrations.

---

## 19. Research reporting requirements and honest conclusions

The final report must explicitly answer:

1. What dataset was used, how was it collected/generated, and which dates/stores/products/areas were covered?
2. What are the prediction **target**, unit and horizon?
3. How were duplicates, statuses, reporting gaps, stockouts, and invalid rows handled?
4. Which feature groups were enabled, from which sources, and which were unavailable?
5. How did we ensure no future leakage (especially season definitions, interactions and late reports)?
6. How were candidate algorithms/baselines compared on the same historical cutoffs?
7. Which method won on validation **per scope**, what was untouched final-test performance, and did it beat the baseline?
8. Did seasonal/geographic/behavior features **improve** held-out results in an ablation?
9. What are the actual example 7-day category and product forecasts for an eligible store?
10. What geographic statements are supported, and what is **not** established about broader citywide demand?
11. Are personalized customer insights rule-based demos or validated recommendations?
12. What limitations remain: synthetic vs real data, incomplete purchase history, new products, sparse categories, stockouts, holidays occurring once, bias, geography, future inventory and cohort changes?

Do not equate “LightGBM won 3/4 synthetic scenarios” with proof it is globally best. Report uncertainty, sample size, and close scores plainly.

---

## 20. Implementation phases — manageable checkpoints

### Phase 1 — Reproducible baseline
- [ ] Run the existing 33-cell notebook on its legacy input.
- [ ] Capture legacy output contracts, limitations, and benchmark summaries.
- [ ] Add a legacy-mode compatibility adapter/test and protect against regression.

### Phase 2 — Data contracts and cleaning
- [ ] V2 manifest/ZIP loader with real/synthetic modes and schemas.
- [ ] Product/variant catalog and time-effective mapping.
- [ ] Reporting/offerings/stock status handling, quarantine and audits.
- [ ] Correct schema documentation (legacy **14** required transaction fields).

### Phase 3 — Feature engineering
- [ ] Sales lags, recent trends, calendar and seasonal events.
- [ ] Geographic historical aggregate features.
- [ ] Optional behavior, promotion and inventory features with availability snapshots.
- [ ] Show feature dictionary and no-leakage verification.

### Phase 4 — Forecast models and backtests
- [ ] Area/category; store/category; store/product tasks.
- [ ] Baselines plus Random Forest/XGBoost/LightGBM.
- [ ] Chronological validation/final-test separation, shared score keys, performance by horizon.
- [ ] Ablations and product/category consistency status.

### Phase 5 — Demonstrations and exports
- [ ] Research plots, seller view and optional synthetic customer view.
- [ ] Versioned export and metadata/checksums.
- [ ] Run acceptance tests, document remaining gaps and submit verified notebook.

**Priority principle:** A simple, correctly validated v2 notebook is more valuable than an elaborate notebook with hidden time leakage, fabricated zeros or mislabeled customer personalization.

---

## 21. Acceptance tests — must demonstrate passes, not just write them

Each test should have **input fixture, action, expected behavior, and actual outcome**. A notebook cell should print or export a compact pass/fail table.

### Import / schema / cleaning

- [ ] Exact duplicate completed sale counted once.
- [ ] Conflicting copies of same sale line do not double count; all conflicting versions quarantined.
- [ ] Cancelled/voided sale excluded; unknown/refunded statuses not silently interpreted as returns.
- [ ] Nonfinite, zero and negative transaction quantities quarantined.
- [ ] Missing product/category/store ID blocks or quarantines affected aggregation with traceable reason.
- [ ] Known normalized aliases produce identical area IDs; unreviewed misspellings do not silently merge.
- [ ] Shuffling raw input produces identical daily totals and metrics with fixed configuration.
- [ ] Foreign-key/catalog mismatches detected.
- [ ] Source timestamps standardized appropriately to Manila date without inventing a timezone.
- [ ] Real-data mode does not reject data solely for being non-synthetic, and does not invent synthetic replacement inputs.

### Availability / temporal leakage

- [ ] Completely reported open/available/offered no-sales day produces zero observation.
- [ ] Missing/partial reporting day remains unknown (not zero).
- [ ] Unoffered product remains ineligible, not zero.
- [ ] Product stockout is flagged/censored, not ordinary low-demand zero.
- [ ] Late transaction/coverage record is invisible to forecasts issued before `known_at`.
- [ ] Future views/cart events and previously unannounced promotions do not affect an earlier forecast.
- [ ] Historical model features for target day use only earlier target values; future actuals cannot enter multi-step recursion.
- [ ] Historic category/product mapping change respects effective/known dates.

### Feature engineering / geographic / seasonal

- [ ] December 15 has both `ber_months` and `christmas_shopping` indicators.
- [ ] Oct 31 Halloween is distinct from Nov 1–2 Undas; Nov 1–30 marketing campaign does not masquerade as Halloween.
- [ ] Event dates/events not yet known at a historical cutoff are not used in that cutoff's forecast.
- [ ] Area-feature values are computed from **past** area/category records only.
- [ ] Store geography and buyer destination geography remain distinct, when buyer data exists.
- [ ] With no user event table, sales-only forecast still runs and behavior ablation is visibly unavailable.
- [ ] A0/A1/A2 and any other ablations have equal scoring keys or explicitly report why comparability failed.

### Modeling / evaluation / outputs

- [ ] Each task forecasts exactly 7 future dates for eligible groups, with horizon day 1–7.
- [ ] No negative/nonfinite published predictions; zero handling is documented.
- [ ] Algorithms and baselines compared on identical score rows per task.
- [ ] Final-test weeks not used for tuning or selecting the method that is reported as final-tested.
- [ ] WAPE returns “undefined” (not infinity or zero) if total actual units are zero.
- [ ] New/low-history products show `insufficient_history`, supported fallback or other honest status.
- [ ] Owner preview filtered to one store contains no other store's private raw records.
- [ ] Product/category forecasts are labeled **unreconciled** unless an explicit evaluated reconciliation is implemented.
- [ ] Customer demo recommendations are labeled recommendations, not future per-user sale-unit forecasts.
- [ ] Export ZIP contains correct source hashes and reproducibility metadata; trusted local model reload produces prediction parity if supported.
- [ ] The report always states synthetic-vs-real provenance, eligible rows, baseline comparison and unverified capabilities.

---

## 22. Definition of done

Codex may call the revised notebook **complete** only when:

1. A fresh CPU Colab-like environment can run `Bale_Product_Demand_Forecasting_v2.ipynb` with the supplied verified synthetic fixture and no production Bale dependencies.
2. The notebook produces correct, traceable **area/category**, **store/category**, and **store/product** seven-day outputs, with statuses for unsupported groups.
3. Geographic, seasonal and behavior feature groups are explicitly documented and correctly gated on input availability; at least the seasonal and geographic groups run in the main synthetic demonstration.
4. Validation/final-test chronology and no-leakage controls pass, and algorithm comparisons/ablation tables are populated where data supports them.
5. The outputs clearly demonstrate **store owner's own** top predicted categories and products; optional synthetic customer insights are labeled separately.
6. The export ZIP and human-readable report are verified, privacy-aware and reproducible.
7. Test status, remaining limitations and absent optional datasets are reported transparently.

If real-world user interactions or 2+ annual seasonal cycles are unavailable, **do not invent them or fail the entire base notebook**. Label those experiments `not_evaluated_insufficient_data` and continue with supported capabilities.

---

## 23. Copy/paste request to Codex

> **Task:** Refactor the attached/current `Bale_Backend_Demo_Colab.ipynb` into `Bale_Product_Demand_Forecasting_v2.ipynb` according to `BALE_ML_NOTEBOOK_REVISION_SPEC.md`. Preserve its validated deduplication, transaction-`known_at`, coverage/cohort safety, seven-day rolling forecasts, Random Forest/XGBoost/LightGBM baselines, readable teaching commentary, charts and verified exports where appropriate. Build a new versioned data loader that supports real and synthetic input bundles; add product/variant forecasting, configurable overlapping Philippine seasonal events, historical geographic features, and optional aggregated user-interaction features. Use proper time-respecting backtesting, separate validation and untouched final testing, fair baseline evaluation, feature ablation, and explicit group refusals. **Do not connect to the existing Flutter app, FastAPI API, PostgreSQL, Celery or a website.** Make notebook chapters easy for an ML beginner to follow. Include supporting data dictionary, experiment guide, fixture generator and tests. Execute all feasible tests; report honestly what passed, failed or couldn't be executed. Do not report synthetic forecasting results as real-world accuracy.

---

## 24. Additional methodological references (not dependencies)

These references explain general methodological principles; the **source-specific existing-notebook description above comes from the inspected `.ipynb`**, while the redesigned methods are requirements proposed for v2.

- scikit-learn, **TimeSeriesSplit** — time-ordered model evaluation: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html
- scikit-learn, **Cross-validation of time series data** — limits of shuffled splits: https://scikit-learn.org/stable/modules/cross_validation.html
- Hyndman & Athanasopoulos, **Forecasting: Principles and Practice**, forecasting with known future calendar predictors: https://otexts.com/fpp3/dynamic-regression.html

**End of specification.**
