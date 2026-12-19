# Phase 4 — chronological training and seven-day forecasts

**Current selection policy:** publish the best trained ML candidate/ablation by validation MAE, rather than allowing a baseline to win publication. Baseline metrics remain visible; both notebook and store UI warn about stronger baselines. Final-test outcomes never select a replacement. Existing chronological/eligibility/ablation rules remain. See [STORE_OWNER_REVISION.md](STORE_OWNER_REVISION.md).

**Synthetic / Simulated Data — Not Actual Store Sales.** Local training is available. Complete Colab upload/setup and research/website ZIP exports remain Phase 5 work.

## Run an experiment

Use a new output name when generating updated source bundles, preserving existing inputs:

```powershell
python scripts/generate_synthetic_data.py --profile seasonal_behavior --size tiny --seed 42 --output artifacts/inputs/seasonal_behavior_tiny_forecast_ready.zip
python scripts/train_experiment.py artifacts/inputs/seasonal_behavior_tiny_forecast_ready.zip --issue-time 2026-11-30T23:59:59+08:00 --output artifacts/experiments/seasonal_tiny
```

`bale-ml train ...` and `python -m bale_ml train ...` are equivalent installed interfaces. Use `--trees`, `--threads`, `--max-training-origins`, `--validation-folds` to predeclare the CPU budget. Defaults: 64 trees, 2 threads, at most 12 historical training origins, two validation issues, seven-day horizon, 14 observed historical days in the last 28 and at least two labeled origins for a published group/cohort/unit. At least 84 calendar dates are required; short contract fixtures intentionally cannot support evaluation.

For multi-year data, generate `--size standard` and use a distinct output filename. Tiny mode is a correctness/performance demonstration and cannot establish annual seasonality. If you redesign after inspecting a final test, reserve a genuinely later/new final test for the revised study; repeatedly running a synthetic fixture during development is not independent real-world research evidence.

```python
from datetime import datetime
from bale_ml.contracts import ExperimentConfig
from bale_ml.forecasting.schedule import TrainingSettings
from bale_ml.pipeline import run_experiment
from bale_ml.evaluation.reporting import write_experiment

result = run_experiment(
    ExperimentConfig(issue_time=datetime.fromisoformat("2026-11-30T23:59:59+08:00")),
    "artifacts/inputs/seasonal_behavior_tiny_forecast_ready.zip",
    settings=TrainingSettings(),
    progress=print,
)
result.metrics
result.forecasts
write_experiment(result, "artifacts/experiments/seasonal_tiny")
```

The writer refuses differing existing files unless `overwrite=True` / CLI `--overwrite` is explicit. Each run has a real timestamp/unique ID, so a second experiment is not byte-identical to an earlier run directory. Prefer distinct run directories when retaining results. Models are returned as trusted in-memory pipelines; this phase never loads uploaded models or serializes model binaries to browser-readable artifacts.

## Source correction discovered in Phase 4

Generator v2.0.1 used the observation cutoff as the normal offering end date. The reader correctly interprets that as an explicit expiration: historical evaluation works, but future offers must be refused. Generator **v2.0.2** now declares normal offerings through 365 days after the observation cutoff while retaining specifically discontinued products' earlier end dates. Those are known planned catalog facts, not invented future sales/stock balances. Existing original ZIPs are preserved; new `*_forecast_ready.zip` files carry the revised generation version and actual hashes. Do not bypass offering expiry for real inputs. Update genuine source offering evidence instead.

## Chronological schedule and labels

For the default 2026-11-30 cutoff:

| Role | Issue dates / target dates |
|---|---|
| Earliest possible training origin | Source start +27 days, followed by weekly candidates |
| Bounded training origins | At most 12 evenly spaced candidates across available earlier history, including endpoints |
| Validation | Issues Nov 9 and Nov 16; targets Nov 10–16 and Nov 17–23 |
| Final test | Issue Nov 23; targets Nov 24–30 |
| Publication | Issue Nov 30; seven dates Dec 1–7 |

The entire plan is fixed before selection. Every origin's features come from a fresh Phase 3 issue snapshot, not date slices of final-cutoff panels. Later training folds may use completed earlier validation weeks. Features retain their historical issue knowledge; training labels come only from observations known by the fitting issue. A target date must be no later than that fitting cutoff, with matching group/cohort/unit and a genuinely observed target. This also excludes earlier examples whose area cohort has since changed.

The default budget samples supervised target weeks; it does **not** fit a target example for every historical date. All source history still supports issue-time cleaning and feature windows. Evenly spaced 12-origin sampling can miss particular holidays: the executed Nov 30 standard plan contains no December training target weeks, so its upcoming Christmas forecasts must not be described as a validated learned Christmas response. For a fuller seasonal study, predeclare greater origin coverage (for example `--max-training-origins 156` for weekly candidates across this source period) and appropriate seasonal validation issues before inspecting a new final test. Larger runs have greater CPU/memory costs and were not benchmarked here.

Scoring uses the snapshot at issue +7 days, including its explicit observation/refusal evidence. It does not assume all eventual late reports were already known. Input completeness remains supplied evidence; a premature/incorrect complete-report claim cannot be independently repaired by peeking at future facts.

All candidates are compared on identical issue/group/date/cohort keys **within each scope**. Common eligibility requires both repeat-last-week and all four matching-weekday baseline observations, fresh history, sufficient known days, supported group/cohort/unit, valid current evidence and no explicit future schedule/offer prohibition. Therefore accuracy is conditional on supported keys, not a claim about all participating dates or city demand. `coverage.csv`, `refusals.csv`, metric sample counts and key digests make that population explicit.

## Models, baselines and ablations

The approach is a **pooled direct-horizon model per scope**, using `horizon_day` as an input. Each future-date row shares the historical anchor at issuance; no predicted or actual future lag is fed back into later dates. Candidates: Random Forest, CPU histogram XGBoost and deterministic CPU LightGBM. The two numerical baselines are repeat last week and the mean of four previous matching weekdays. Missing baseline dates are unavailable, not zero or nearest-row replacements.

Each tree fit contains its own scikit-learn `ColumnTransformer`: scope identity one-hot encoding with unknown-ID handling, then training-only median imputation with missing indicators and retention of all-empty features. Unknown observed targets are never imputed. The preprocessing fit is not reused across training folds. Unknown/cold publication groups are refused rather than silently given pooled predictions. Nonnegative publication is enforced by clamping numerical model outputs at zero; no calibrated uncertainty intervals are claimed.

| Feature variant | Inputs |
|---|---|
| A0 | Scope identities, historical sales/counts/age and basic calendar/horizon |
| A1 | A0 + known scope-matching seasonal/event flags and event distances |
| A2 | A1 + historical area/category context and participating-store counts |
| A3 | A2 + historical logged behavior aggregates, only when training/validation snapshots actually support telemetry |

Every enabled variant uses the same scored rows. A3 absence is reported with a reason; absent data is not fabricated as behavior. No optional A4 price/availability ablation or hyperparameter search is implemented. All algorithms receive the same predeclared tree count, not a claim of equal computational complexity. Any future tuning must remain validation-only with documented comparable budgets.

Publication selection minimizes validation MAE over trained methods/feature variants. Exact trained-model ties prefer LightGBM, XGBoost, then Random Forest; variants sort A0 before later variants. Baseline selection is separate, preferring repeat-last-week over the four-weekday mean on an exact tie. Both choices are frozen before final-test scoring. Final test reports the selected trained model and strongest validation baseline, never choosing a replacement from test MAE. A stronger baseline remains visible with a warning; trained-only publication is a product policy, not evidence that ML improved accuracy.

After reporting that test, the frozen choice is refitted for publication using all permitted earlier origins, including now-observed final-test dates. That deployment refit is not a second test or an improvement claim. `fit_audit.csv` exposes stage, fitting cutoff, actual training row count, maximum label date, origin span and fitted columns. The code records actual dependency versions, Git revision/dirty state where available, package-source hash and input file hashes; a baseline commit plus dirty state must not be mistaken for a committed implementation revision.

## Metrics and interpretation

`metrics.csv` records MAE, RMSE, bias (`predicted - actual`), WAPE (%) with a missing zero-denominator result, rows/groups/folds and SHA-256 over scored keys. Validation and test are separate stages. Baseline-reference improvement is computed from actual measured MAE; negative improvements are retained. On the final test the reference is the baseline already fixed on validation, not a new baseline search over test outcomes.

`ablations.csv` records signed MAE changes and percentage improvement versus A0 for each algorithm/scope on identical keys. Worsening is an outcome, not hidden. `horizon_metrics.csv` and `seasonal_metrics.csv` contain computed slices; an event slice means a configured known event flag, not causal attribution. Unknown calendars are not labeled regular. Avoid averaging raw errors across scopes/scenarios of different unit scales, comparing different scoring populations as equivalent, claiming small margins are significant, or extrapolating synthetic accuracy to actual Panabo businesses.

## Publication and recommendations

Forecast rows retain issue time, date/horizon, group/variant/unit identity, model/feature versions, method/variant, provenance and limitations. Unsupported rows have `forecast_status=withheld`, a reason and missing predicted units; they do not manufacture a zero. Reasons cover stale/insufficient history, unmatched weekdays, bad/unknown latest evidence, cold or changed cohorts, scheduled closures, inactive future stores, explicit offer expiry and known future stockout/unknown availability. A known scheduled area cohort change is refused.

Historical stockouts, missing reports and closures are not ordinary zeros. Unless a known future schedule forbids it, forecasts assume current availability/participation continues; this is not an inventory forecast. Area/category/store-product totals are **independently estimated**, not reconciled, and heterogeneous package units are not physical mass. Store rows remain keyed to their own store; role filtering/authentication is still future simulation UI work.

Synthetic customers may receive a separate rule-based ranking from explicit preferred category, nearby store-origin area and published forecast context. Explanations and rank are exported, availability remains unknown without specific evidence, and no recommendation relevance MAE or per-customer numerical sales prediction is claimed. Real/mixed sources produce no synthetic-profile recommendations.

## Outputs and current boundary

Private files: experiment summary and checksum manifest; validation/test prediction records; metrics, signed ablation, horizon/event slices; future forecasts and refusal records; fit audit and coverage; synthetic rule-based recommendations. The type is `bale_ml_private_experiment`, not `bale_ml_website_results`. No `research_bundle.zip`, `website_demo_bundle.zip` or source-upload Colab bootstrap is delivered by Phase 4. Those boundaries remain Phase 5. The root notebook has local package-driven previews; opening it alone in a fresh Colab runtime is not yet sufficient.

API setup was checked against official [scikit-learn preprocessing](https://scikit-learn.org/stable/modules/generated/sklearn.compose.ColumnTransformer.html), [one-hot encoding](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.OneHotEncoder.html), [LightGBM](https://lightgbm.readthedocs.io/en/stable/pythonapi/lightgbm.LGBMRegressor.html), and [XGBoost](https://xgboost.readthedocs.io/en/stable/python/python_api.html) references; actual tested versions are recorded by each run.
