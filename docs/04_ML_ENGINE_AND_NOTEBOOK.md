# Machine Learning Engine and Colab Notebook Specification

**Current revision:** publish the best trained ML candidate by validation MAE; retain baseline comparisons and underperformance warnings. SO reporting uses reusable `insights` modules and notebook sections 19A–19D. See [STORE_OWNER_REVISION.md](STORE_OWNER_REVISION.md).

## 1. Research questions and task boundaries

**RQ1:** Of LightGBM, XGBoost and Random Forest, which gives the most reliable out-of-time seven-day predictions of completed sales units for participating stores/categories/products, relative to sensible baselines?

**RQ2:** How does prediction accuracy change when adding historical geographic sales, configured seasonal-event indicators and **available** aggregated buying behavior?

**RQ3:** What store-owner and customer-facing insights can be generated honestly from forecasts and historical evidence?

**Task boundaries:**
- `area_category`: recorded completed-sales units by **store-origin barangay** and category.
- `store_category`: recorded completed-sales units by participating store and category.
- `store_product`: recorded completed-sales units by participating store and stable product/variant; a top-products view may aggregate compatible variants with a documented rule.
- `personalization`: explainable **recommendation ranking** for fictional demo customers; not a model that numerically predicts each specific person's purchases by default.

The word “demand” in UI may be used with clarification, e.g. “7-day demand forecast (estimated completed-sale units).” Without stock availability evidence, this is **not a validated estimate of latent customer demand**.

## 2. Python package boundaries

```text
src/bale_ml/
├── contracts/          # typed manifests, schema and run settings
├── ingestion/          # ZIP + local directory import and checksum verification
├── cleaning/           # transaction, status, coverage and identity processing
├── panels/             # date-aligned, properly scoped daily observations
├── features/           # sales, calendars, area trends, behavior, promotions
├── forecasting/        # candidates, baselines, folds, backtests, prediction
├── evaluation/         # error metrics, ablation, diagnostics, selection
├── personalization/    # explainable synthetic customer ranking
├── exports/            # private research and sanitized website output
└── pipeline.py         # run_experiment(config, input_bundle) and result DTOs
```

The notebook calls these modules and renders tables/figures. **No business logic should exist only inside notebook cells.** Future FastAPI will import modules, never invoke `nbconvert` or execute `.ipynb` as a server.

## 3. Full data flow

```text
Input ZIP / deterministic generator
  → manifest/hash + schema checks
  → data profiling / missingness
  → cleansing and quarantine audit
  → effective catalog + location mapping
  → reporting & offering/availability reconstruction
  → complete/unknown/censored daily panels
  → issue-time feature engineering (no known_at after cutoff)
  → chronological validation & baselines
  → LightGBM / XGBoost / Random Forest comparisons
  → feature-group ablations
  → untouched chronological final test
  → publishability assessment + 7-day forecast
  → geographic/seasonal/store/customer summary
  → research_bundle.zip + website_demo_bundle.zip
```

## 4. Feature engineering: explicit dictionary

Feature values must be computed from information known **as of the forecast issue timestamp**. Generate features separately per forecast scope and avoid using same-day/future target outcomes in an issuance feature.

| Family | Example features | Availability / leakage caveat |
|---|---|---|
| Historical sales | `sales_lag_7`, `sales_lag_14`, `sales_roll_mean_7`, `sales_roll_mean_28`, `sales_roll_std_28`, `sales_trend_7_vs_28` | Lag/rolling windows shifted so future values cannot enter |
| Time/calendar | `day_of_week`, `month`, `is_weekend`, `week_of_year`, `horizon_day` | Future calendar known in advance |
| Seasonal events | `is_ber_months`, `is_christmas_season`, `is_valentines_season`, `is_undas`, `days_until_event`, overlapping event flags | Event definition and planned date known by issue time; do not leak future unknown promotions |
| Geographic trends | `area_category_roll_7`, `area_category_roll_28`, `area_share_of_category_28`, `neighbor_area_trend` optional | Aggregates from prior **participating store** sales; do not pool same-day truth from scored target |
| Buying behavior | `views_7d`, `carts_7d`, `cart_to_purchase_28d`, `repeat_purchase_rate_28d` | Aggregate counts recorded/known before issue; absent inputs ⇒ unavailable, not invented zeros |
| Retail conditions | `known_discount_pct`, `price_lag`, `stockout_flag`, `store_operating_status` | Future schedules only if already known; inventory/stockout gaps require careful target handling |

**Fold-safe preprocessing:** Fit one-hot encoders/target encoders/imputation/transforms **inside each training fold** (e.g., scikit-learn Pipeline or matching custom split-safe implementation). New store/product/category IDs must use documented cold-start fallbacks. Feature definitions and missingness indicators are versioned and exported.

### Geographic distinction

Default analysis = **store-origin sales**. A transaction sold by Store S in Gredu belongs to Gredu for this measure even if delivered to New Pandan. If reliable online delivery destination exists, create separately named **buyer/delivery geography**; never silently merge it with store-origin geography. Show area sample sizes and participating-store coverage to avoid portraying results as citywide population demand.

### Seasonal distinction

Events can overlap (Dec 15 = Ber Months + Christmas Shopping). Historical actual sales alone determine whether such features help forecasting. Event scope and `known_at` must be date-valid; for rolling evaluation, knowable official calendar dates may be used, while later announced promotions cannot.

### Behavioral distinction

For forecasting store-level sales, use **aggregate, historical** views/carts/purchases to represent buying patterns. For the customer profile view use **synthetic individual preferences** in a separate transparent ranking function. No need to train an additional personalized ML model before proving behavior data quality and availability.

## 5. Model and baseline comparison

Candidates: `RandomForestRegressor`, `XGBRegressor`, `LGBMRegressor` configured for nonnegative numerical sales prediction (clamp or distributional modeling policy disclosed). Baselines: `repeat_last_week`, `mean_last_four_matching_weekdays` with availability checks. Use reasonable documented defaults first; optional bounded and **equal-budget** tuning on validation data only.

**Prefer shared pooled models by scope** instead of hundreds of individual per-store models. Model may learn store, category, product, area identity through appropriate encodings/features. Sparse products use a transparent hierarchical/category baseline fallback or abstain. Document the threshold for being forecast-eligible.

For seven future days, specify exactly whether forecasting is **recursive one-day** with predicted lags, **direct per-horizon models**, or a validated multi-output approach. Choose one primary approach, document limitations and apply it identically across candidates. The prior notebook's weekly backtesting design may be preserved after an explicit no-leakage review.

## 6. Chronological splitting and evaluation

1. Choose a fixed dataset cutoff and issue timestamp in **Asia/Manila**.
2. Reserve a final chronological test period **before** model selection or tuning. Do not examine test scores to decide hyperparameters/features.
3. On the earlier data, evaluate multiple seven-day historical issuance dates using expanding/rolling windows. Each fold trains on earlier known-at rows and predicts the next seven dates.
4. Use identical issue dates, target IDs, horizon dates and **scored eligible rows** for candidate comparisons within each target scope. Document withheld/unknown truth and target coverage.
5. Select a winner on validation metrics, with baseline performance and practical tie rules. Then evaluate once on final untouched test and provide descriptive honest results.
6. Do not average raw MAE across datasets with different sales scales without careful normalization/weighting. Disclose if four scenarios are related perturbations of the same underlying generator.

Recommended metrics: MAE (primary), RMSE, `bias = mean(predicted - actual)`, WAPE (%) where actual total >0 (otherwise null/not applicable), row counts, valid cutoffs/groups, baseline improvement. Additional breakdowns: horizon day, high/low volume, area/store/category/product, event vs ordinary, missing coverage, stockout/cold-start. **Do not declare small win margins scientifically significant** without uncertainty or additional repeated checks.

## 7. Feature ablation experiments

| Configuration | Features included | Required behavior |
|---|---|---|
| `A0` | Sales history, minimal calendar, IDs | Always available when base data valid |
| `A1` | A0 + seasonal calendar | Same eligible scored rows as A0 |
| `A2` | A1 + geographic historical trends | Same eligible scored rows as A0/A1 |
| `A3` | A2 + historical aggregate views/carts/behavior | Only if optional event input actually exists; same common scored rows |
| `A4` (optional) | A3 + known promotions/price/availability | Only with verified as-of data |

Track runs, feature availability, metrics and sample counts; report worse performance too. Inclusion is not evidence of causal impact, and “seasons caused a 20% uplift” is not a valid conclusion from feature importance alone.

## 8. Forecast publication and reconciliation

Generate 7-day forecasts for supported area/categories, store/categories and store/products. Preserve issue time, horizon day, model, versions, units, source provenance, errors/coverage limitations and publishability status. A store-owner ranked category/product list is derived **only from that selected store's forecasts**.

If category and product levels are modeled separately, totals may differ; choose a documented reconciliation method or explicitly label them independently estimated. Do not silently present a sum of incompatible product variants as a single category demand in kilograms.

For real data, do not claim complete demand if stockout, missing reporting or availability would suppress observed sales. Refund and cancellation semantics must be transparent. Forecast confidence ranges require a validated calibration method; omit them rather than inventing confidence intervals.

## 9. Readable root notebook chapter order

Create substantive markdown and visible tables/figures, not only code cells:

1. Project objective, operational sales target, synthetic-data disclosure and limitations.
2. How to run in Google Colab (source checkout, CPU package install, upload/generator).
3. Dataset/configuration selection, random seed, time range, 7-day horizon.
4. Input manifest, table checks, validation and exploratory statistics.
5. Data cleaning: completed lines, duplicates/quarantine, time, category and unit rules.
6. Reporting coverage and true zero vs missing/closed/stockout.
7. Daily panels for area-category, store-category, store-product.
8. **Feature Engineering — Historical Sales** with examples.
9. **Feature Engineering — Seasonal Events** with calendar examples and overlaps.
10. **Feature Engineering — Geographic Sales Trends** including store-origin vs buyer geography.
11. **Feature Engineering — Aggregated User Buying Behavior** and absent-feature fallback.
12. Feature availability and complete leakage-risk review.
13. Baseline forecasting methods.
14. Chronological splitting / backtesting diagram with real fold dates.
15. Train LightGBM, XGBoost and Random Forest.
16. Model evaluation: validation, final test and bias/WAPE handling.
17. Ablation A0–A3 and interpretation.
18. Seven-day forecast generation and eligibility/refusal summary.
19. Geographic/seasonal plots and selected store category/product preview.
20. Synthetic customer recommendation demonstration (separately labeled).
21. Export research and website ZIPs; validate hash and contents.
22. Plain-language findings, reproducibility and limitations.

## 10. Research interpretation and honest output

Write a narrative report: *what is the data source? what is the prediction unit? which days are known? how are missing records handled? which model wins for which scope? how much better than a baseline? how much do seasonal/geographic/behavior features contribute? how many groups are unscoreable?*

Synthetic performance is useful for **code/algorithm benchmarking under assumed scenarios**; it cannot establish actual performance on real Panabo sales. Do not write fictitious results into templates. All charts and text derive from actual computed pipeline outputs.

Further methodological detail: `reference/BALE_ML_NOTEBOOK_REVISION_SPEC.md` sections 7–16. Official scikit-learn reference: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html and https://scikit-learn.org/stable/common_pitfalls.html .
