# Phase 3 — cleaning, daily observations and issue-time features

**Current reporting layer:** `bale_ml.insights.store_owner_insights` retains accepted recorded subtotals independently of nullable training targets, with full-period status metadata. Conflicting completion dates under the same store/order identity quarantine the lines. Buyer mappings remain issue-time filtered and separate from store-origin panels; missing/conflicting mappings remain unknown. See [STORE_OWNER_REVISION.md](STORE_OWNER_REVISION.md).

**Synthetic / Simulated Data — Not Actual Store Sales. `data_kind: synthetic` for the generated scenarios.**

This guide describes preparation, which does not fit models. Local evaluated training is now available through the separate Phase 4 interface. The target is recorded completed-sale package/item units, not all unmet demand. Preparation outputs are private research intermediates, not website result bundles.

## Run preparation

From the repository root with the editable package installed:

```powershell
python scripts/prepare_dataset.py artifacts/inputs/reporting_challenges_tiny.zip --issue-time 2026-11-30T23:59:59+08:00 --output artifacts/prepared/reporting_challenges_tiny
```

Equivalent interfaces: `python -m bale_ml prepare ...` or `bale-ml prepare ...`. Choose any of the four tiny/standard input ZIPs. Replaying identical output is allowed; pass `--overwrite` only when deliberately replacing a different preparation. The output directory is private, and `artifacts/` is ignored. Every run declares `training_performed: false`.

```python
from datetime import datetime
from bale_ml.contracts import ExperimentConfig
from bale_ml.pipeline import prepare_data, write_preparation

config = ExperimentConfig(issue_time=datetime.fromisoformat("2026-11-30T23:59:59+08:00"))
prepared = prepare_data(config, "artifacts/inputs/seasonal_behavior_tiny.zip")
prepared.summary()
prepared.panels["store_product"].head()
prepared.features["store_product"].head()
write_preparation(prepared, "artifacts/prepared/seasonal_behavior_tiny")
```

`clean_snapshot`, `build_daily_panels`, and `build_issue_features` are also public package functions. Preparation takes the canonical input ZIP or a validated `InputBundle`. It never reads the generator report as cleaning truth or opens its private oracle. No Python/model binaries are loaded.

## Knowledge and time rules

All issue/event/knowledge timestamps must be offset-aware. They are normalized to UTC; dates and calendars use Asia/Manila. If source documentation explicitly confirms naive local timestamps, opt in with `--source-timezone Asia/Manila` (or `UTC` for confirmed UTC sources). Naive times are not guessed automatically. A naive issue timestamp is always refused.

Facts with `known_at > issue_time` are deferred **before** duplicate detection, reference validation or feature construction. A future correction cannot poison a past duplicate group. Invalid knowledge timestamps cannot be placed in history and are quarantined conservatively. All historical backtest issue dates must rebuild their own snapshot from raw input; computing once at the final cutoff and slicing dates is not equivalent.

Store/catalog metadata without `known_at` is an explicit immutable-source assumption recorded in `static_metadata_tables`; the generator supplies store/product knowledge times, while area/category dictionaries are static. This cannot reconstruct unreported historical changes. Conflicting visible versions are quarantined, not arbitrarily resolved by newest row or input order. A critical visible metadata reference to an unavailable area/category refuses preparation instead of inventing a mapping.

The historical endpoint is the last completed Manila calendar day, capped by the source manifest's end date. For second-resolution end-of-day issues, `23:59:59` includes that day. Earlier intraday issues exclude that current partial day. The seven feature target dates are the seven calendar dates after the issuance date. `history_age_days` exposes stale or intraday history; Phase 4 must assess publication eligibility rather than assuming all feature rows are forecastable.

Completeness statements are supplied evidence, not independently audited. If a producer claims complete reporting before an unreported late sale is knowable, the snapshot cannot discover that hidden sale without leaking future knowledge. Producers must delay/correct completeness claims when appropriate. This limitation also applies to the intentionally synthetic reporting scenarios; do not interpret a supplied coverage claim as independently verified ground truth.

## Cleaning and audit policy

- Preserve source-row references and raw JSON in private audit files. Normalize Unicode, whitespace, status/channel casing and reviewed unit aliases, while preserving stable ID case. Panabo city aliases and barangay prefixes are reviewed rules; additional spelling aliases require explicit `(city, barangay)` mappings through the Python API. No fuzzy location joins.
- Deduplicate normalized facts under `(sales_channel, store_id, transaction_id, transaction_item_id)`. Receipt-time differences alone are not different business facts. Exact copies contribute once; conflicting visible versions are all quarantined.
- Exclude cancelled/voided lines from completed-sales targets once. Unknown statuses, refunds requiring reconciliation, invalid timestamps, nonpositive/nonfinite quantities, bad references, inactive offerings/catalogs, geographic/unit mismatches and invalid supplied prices/currencies are quarantined.
- Quarantined facts block affected store/category dates and dependent product/area targets. Unlocatable dates block that scoped history; unlocatable store/category identity causes a global refusal signal with all numerical targets missing. An invalid fact must not disappear and leave an apparently true zero.
- Coverage, inventory, offerings, season definitions, promotions and behavior logs have their own timestamp/reference/duplicate validation. Contradictory offering periods, coverage or inventory are not resolved in favor of usable targets. Optional telemetry defects are quarantined separately from sale quantities.
- Purchase signals must link to one known accepted sale with matching store/product/variant/time. Duplicate purchase links are quarantined; views/carts/purchases never add another sale quantity. Buyer areas are validated separately and never relocate store-origin sales. Customer persona preferences are not forecast features; their raw table is explicitly recorded as unprocessed in this phase.

## Daily panels and observation states

Keys are `(area_id, category_id, date)`, `(store_id, category_id, date)`, and `(store_id, product_id, variant_id, date)`. Every panel is date-indexed through the issue cutoff. Natural entity names appear in feature previews; keys remain stable IDs.

| State | Numerical `units` | Meaning |
|---|---|---|
| `observed` | Positive recorded units | Complete/open/available evidence, valid references and active scope |
| `observed_zero` | 0 | Same sufficient evidence, with no accepted completed-sale units |
| `missing_report`, `partial_report`, `unknown_report` | Missing | No trustworthy complete target |
| `closed`, `operating_unknown` | Missing | Closure is deliberately not an ordinary zero-sales observation |
| `stockout`, `availability_unknown` | Missing | Censored/unknown availability, not evidence of low demand |
| `not_started`, `ended`, `not_offered`, `offering_unknown` | Missing | Inactive or unsupported scope |
| `quarantined_source` | Missing | Raw defects could make a numerical total incomplete |
| `incomplete_group` | Missing | At least one store in the area's issuance cohort has unusable evidence |

`recorded_units` is the subtotal of known, accepted completed lines even when the full observation is unusable. It is retained for audit; it is not silently substituted for `units` in features or later scoring.

Product-level numerical observations require known active offerings. Without an offerings table, explicit category coverage can still support category targets, but all product observations remain `offering_unknown`, including positive audit subtotals. Coverage availability is treated as the producer's assertion for the scoped assortment; sparse inventory rows do not imply positive stock balances. Any known SKU stockout/zero-stock fact conservatively censors its category and dependent product targets for that date. Missing inventory alone does not override explicit category availability evidence.

Area/category cohorts fix the set of known participating stores at issuance. If a required store was not started, closed, missing, partial or otherwise censored on a historical date, the area target is missing; the code never silently publishes a smaller store subtotal as a comparable full-area total. `cohort_id`, `expected_members` and `observed_members` expose this. Cohorts can differ between issue snapshots and require explicit comparison checks in Phase 4.

## Feature definitions

Version: `issue-snapshot-features-v3.0.0`. `feature_dictionary()` returns 36 searchable definitions and is written to `feature_dictionary.json`. Definitions and preview tables are shown in the root notebook through package calls.

| Family | Definitions and availability |
|---|---|
| Historical | Lags 1/7/14/28 are anchored to `history_end` for every horizon. Lag 1 is that day, lag 7 is six days earlier. Means and population standard deviation use exactly 7/28 calendar days, return missing unless the window is fully observed, and expose known-day counts. Trend is mean7 minus mean28. No future actuals enter later horizon lags. |
| Calendar | Target weekday, ISO week, month, weekend and horizon 1–7 are knowable future calendar fields. |
| Seasons | Known, scope-matching configured events may overlap. Missing yearly definitions produce missing flags, not invented dates. Store/area flags indicate any matching known configured event; an area flag may reflect a participating member's campaign, not every seller. Days-until Christmas/Valentine's use known yearly definitions. No unverified school dates are inferred. |
| Geography | Strict historical area/category means, participating-area category share and expected-store counts, all from the same issue snapshot and fixed cohorts. Shares are missing for incomplete/zero-denominator comparisons. No coordinates or buyer-area facts enter these features. |
| Behavior | Logged views/carts over 7 days, linked purchases over 28 days, logged purchase/cart ratio (missing for zero carts), and repeated-purchaser fraction. Only visible historical telemetry is used. No valid telemetry in the historical 28-day window disables the family; missing optional inputs do not become zero activity. Counts of zero with an available feed mean zero logged signals, not proof of no customer interest. |
| Retail | Maximum matching scheduled category discount known by issuance, otherwise missing. It does not rewrite prices/sales or imply causal uplift. |

Feature frames contain identifiers, natural labels, versions, units and provenance alongside raw features. They contain no actual future target or predicted-unit column. No encoder, imputer, scaler or model is fitted here. Phase 4 must select model columns explicitly, fit learned preprocessing inside each training fold, and use identical eligible scored keys across candidates/ablations. A feature row is not a published forecast or an eligibility guarantee.

## Private output and verification

Each preparation directory contains accepted transactions, private quarantine/duplicate/excluded-status audits, three daily-panel CSVs, three feature CSVs, a feature dictionary, summary and checksum manifest. Manifest type is `bale_ml_private_preparation`, visibility is `private_research_only`, and no trained ZIP/model is produced. Checksums cover exact output bytes. Private raw audit records must never be placed into the website result ZIP.

Tests cover independent hand-calculated ledgers, every required reporting/refusal state, as-of changes across all source families, duplicate/correction timing, purchase reconciliation, scope distinctions and private output checksums. Local notebook execution is different from a fresh Colab test. Training/evaluation is available through the [Phase 4 guide](TRAINING_AND_EVALUATION_GUIDE.md); trained ZIP exports and the complete source-ZIP Colab workflow remain Phase 5 work.
