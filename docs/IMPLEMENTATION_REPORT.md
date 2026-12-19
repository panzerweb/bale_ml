# Implementation report

Latest status (2026-12-14): Phase 6 is implemented: bounded synthetic-result import, researcher/store/customer dashboards, raw-source inspection and local downloads. Local notebook and Chromium checks passed. The user's Colab attempt exposed the preloaded-NumPy setup defect corrected below; successful remote installation/restart/training remains unverified. Phase 7 remains the consolidated final verification milestone. Earlier sections record the state at each previous phase.

## Phase 0 — legacy audit and preservation

Date: 2026-12-13. Branch: `revised_ml`, explicitly selected by the user instead of creating a new branch. Baseline revision: `2feb3fdcef4dc34bcdb35bda7f88a12b633e0a85`. No commits, pushes, resets or deletions performed.

Delivered: `LEGACY_AUDIT.md` and this report. No Phase 1 scaffold is claimed; it belongs to the next implementation phase. Existing instructions, documentation, notebook, `.codex` and `.venv` are preserved.

### Commands and observations

- `Get-Content -Raw` read the master prompt and ordered specifications/references; PowerShell `ConvertFrom-Json` parsed notebook JSON for static source inspection. No notebook code was executed.
- Initial plain `git status`, branch and remote queries failed with Git's ownership check because the sandbox user differs from the repository owner. Subsequent read-only Git commands used a command-scoped `-c safe.directory=<repository absolute path>`; no global Git setting was changed.
- `git ... status --short`: baseline had untracked `AGENTS.md`, `Prompt.md`, and `docs/`; no tracked modifications reported.
- `git ... branch --show-current`: `revised_ml`; `git ... branch --list`: `main` and `revised_ml`.
- `git ... rev-parse HEAD`: baseline revision above. `git ... ls-files`: `.gitignore` and the legacy notebook.
- `git ... remote -v`: origin is `https://github.com/panzerweb/bale_ml.git`; no network fetch or push performed.
- `rg --files` excluding environment/agent directories: specifications and legacy notebook found; no new package, tests, scenario input ZIP or result bundles found in that inventory.
- `Get-FileHash Bale_Backend_Demo_Colab.ipynb -Algorithm SHA256`: `8c9d0d3cdff4bec8a993f23c1ba6825fa3496d38df1c8b60a54c61f50ed7b153`.

### Verification boundary and next milestone

Phase 0 uses static inspection and preservation checks only. No ML tests, training, browser checks or Colab run have passed or been claimed. Generated dataset counts, measured scores and output ZIPs are not available yet. Tests/builds are not applicable to these documentation-only additions.

The selected Colab setup is upload of the new notebook plus a matching source ZIP. Phase 5 must include a safe source setup, package/dependency installation, tiny smoke dataset, four documented scenario generators, full pipeline invocation and download/validation of `research_bundle.zip` and `website_demo_bundle.zip`. Fresh-runtime Colab execution remains NOT VERIFIED. The website follows in Phase 6; final end-to-end acceptance belongs to Phase 7. FastAPI and production integration remain deferred.

## Phase 1 — package and static frontend foundations

Implemented on user-selected `revised_ml`, based on the same baseline revision. No commit, push, reset or deletion performed. The legacy notebook SHA-256 remains `8c9d0d3cdff4bec8a993f23c1ba6825fa3496d38df1c8b60a54c61f50ed7b153`. The existing virtual environment was reused and extended with the editable package and pytest; it was not recreated. Local agent settings were not modified.

### Deliverables

- Setuptools `src` package with version metadata, typed seven-day experiment configuration, contract identifiers, domain module boundaries, `bale-ml info` / `python -m bale_ml info`, development extras and a Colab requirements entry point.
- CPU ML dependency compatibility ranges. Installation is not model execution; no training or forecast scores are claimed.
- Root v2 notebook reserved as a clearly labeled status-only notebook. No training cells or source-ZIP upload flow exist yet; these belong to Phase 5.
- Vue/TypeScript/Vite/Tailwind shell with Pinia, hash routing, simulation perspective navigation, synthetic notice, accessible labels, missing-route handling and honest empty states. ECharts, Zod and JSZip are installed for later implementation; no importer, charts, forecast data or validated manifests are claimed. Leaflet omitted because coordinates have not been verified.
- Frontend lockfile, unit and browser smoke tests, README, developer guide and generated/private-file exclusions. Static output is in ignored `website/dist/`. Existing instruction documents remain preserved and untracked.

### Commands actually run and outcomes

| Command | Outcome |
|---|---|
| `python --version`, `node --version`, `npm.cmd --version` | Python 3.12.6, Node 26.13.1, npm 11.20.0 |
| `python -m pip list --format=freeze` | Inspected existing environment before installation |
| `python -m pip install -e ".[dev]"` | Initial sandbox attempt failed to download setuptools (WinError 10013); approved retry installed editable bale-ml 0.1.0 and pytest 9.2.0 successfully |
| `python -m pytest -q` | 11 passed; CLI capability reporting and invalid/ambiguous experiment settings covered |
| `python -m bale_ml info` | Passed; installed package and actual dependency versions reported; `training_available: false` |
| `python -m pip check` | No broken requirements found |
| `npm.cmd install` | Initial sandbox run stalled and was interrupted; approved retry with `--fetch-retries=0 --fetch-timeout=30000` installed dependencies and generated lockfile |
| `npm.cmd run test` | Initial sandbox Vite config resolution failed with access denied; approved retry passed. Final rerun after dependency cleanup: 3 passed |
| `npm.cmd run build` | Initial sandbox Vite config resolution failed after typecheck; approved retry and final rerun passed TypeScript and production build (37 modules) |
| `npm.cmd audit --json` | Initially reported five moderate development dependency findings through the optional Vue test helper |
| `npm.cmd audit fix` | Applied compatible changes but four findings remained; this was not a clean audit |
| `npm.cmd uninstall @vue/test-utils` | Removed optional helper after converting the same smoke tests to direct Vue mounting; npm reported zero vulnerabilities. Final frontend tests and build passed |
| `npm.cmd ls --depth=0` | Dependency tree resolved successfully; exact versions recorded in lockfile |
| `npm.cmd run test:e2e` (first attempt) | Preview started, but test failed before application execution because Playwright Chromium was not installed; see browser follow-up below |
| `git ... diff --check` | Passed |
| `git ... check-ignore` with generated/private/environment probes | Confirmed artifacts ZIP, raw CSV, agent settings, node_modules and egg metadata are excluded |
| Python JSON parse of reserved notebook | Passed; nbformat 4, status-only, no code cells |
| Python SHA-256 assertion on legacy notebook | Passed; identical to Phase 0 hash |

Dependency setup emitted an npm warning about esbuild's unapproved postinstall script; no broad install-script approval was added. Actual tests and build succeeded using the installed platform binary. Node/jsdom also emitted a localStorage experimental warning; tests do not use browser persistence.

Installed Python ML versions: NumPy 2.5.4, pandas 2.3.3, scikit-learn 1.9.1, LightGBM 4.7.0, XGBoost 3.4.1, matplotlib 3.11.2. Frontend: Vue 3.5.47, Router 4.6.5, Pinia 3.0.4, Vite 7.3.8, Tailwind 4.3.5, TypeScript 5.9.3, vue-tsc 3.4.1, Vitest 4.1.12, Playwright 1.66.0, ECharts 6.1.0, JSZip 3.10.2 and Zod 4.6.7.

Framework setup was checked against the official [Vite guide](https://vite.dev/guide/) and [Tailwind Vite integration](https://tailwindcss.com/docs/installation/using-vite). No geographic verification or sales-data research was performed in this phase.

### Gate and remaining work

Phase 1's required editable import, Python smoke tests, frontend unit tests and static build passed. Later phases remain unimplemented: no generated datasets, model comparisons, research/result ZIPs or notebook-to-website parity exist. Fresh Colab execution remains NOT VERIFIED. The source-ZIP workflow is documented but not yet packaged; the first training-ready handoff remains Phase 5.

### Browser follow-up and final state

`npx.cmd playwright install chromium` completed successfully with approval, downloading Chromium 160.0.8195.19 and its Playwright runtime dependencies. The second `npm.cmd run test:e2e` passed: **1 Chromium test**, against the actual static production build served by Vite preview. It verified home rendering, store/customer perspective navigation, persistent synthetic disclosure and absence of uncaught page errors. This is a foundation-shell test, not Phase 6 dashboard or Phase 7 ZIP parity verification. Preview was stopped by the test runner.

Final `git ... diff --check` passed and `website/package-lock.json` exists. Working-tree status: `.gitignore` modified; instructions/docs remain untracked alongside the new README, notebook, Python configuration/source/tests and website. No generated dependencies or model/data outputs were staged or committed. Phase 1 acceptance gate: **PASS**. Next authorized phase, when requested: Phase 2 deterministic scenario generation.

## Phase 2 — deterministic synthetic source scenarios

**Synthetic / Simulated Data — Not Actual Store Sales. `data_kind: synthetic`.**

Implemented on `revised_ml` without branch changes, commits, resets or deletion of existing work. Generator version: `commerce-synthetic-v2.0.1`. Python 3.12.6 / NumPy 2.5.4; no additional dependencies were installed for generation. The original legacy notebook still has the Phase 0 SHA-256. Existing `.codex` settings were not modified.

### Delivered behavior

- Four profiles, each using versioned shared catalogs, deterministic latent draws and explicit overlap disclosure: ordinary commerce, reporting challenges, geographic patterns, and seasonal behavior. Natural fictional shops and product labels, PHP prices, stable variant/unit mappings, varied assortments/active periods/scales, explicit closure/reporting/stockout evidence, known-at timestamps and yearly overlapping seasons.
- Package implementation under `src/bale_ml/synthetic`, canonical table definitions, bounded ZIP loading and generated semantic integrity checks. The loader does not extract paths, execute code or deserialize models. General input envelopes accept real/mixed metadata for later private research; generated-integrity validation requires synthetic provenance. It does not clean raw transactions.
- CLI `generate` / `verify-input`, script wrappers, versioned manifest schema, dataset guide and a sanitized 66-transaction, three-day text fixture. Website/notebook/README status text now reflects dataset availability, not training readiness.
- Eight local input ZIPs (four tiny and four standard), actual-time receipts, generation reports and separate private reporting-profile oracles. These generated files are ignored by Git. No research/website results ZIP or trained model was produced.

### Actual generated rows

Every tiny input has 4 stores, 4 areas, 12 categories, 48 products/variants and 32 offerings. Dates: 2026-09-02 through 2026-11-30. Every standard input has 32 stores, 10 areas, 12 categories, 120 products/variants and 384 offerings. Dates: 2024-01-01 through 2026-11-30 (1,065 calendar days).

| Profile | Tiny transactions | Standard transactions | Standard coverage rows | Standard ZIP bytes |
|---|---:|---:|---:|---:|
| ordinary_commerce | 1,911 | 279,113 | 68,160 | 5,089,316 |
| reporting_challenges | 1,848 | 270,261 | 67,452 | 6,621,720 |
| geographic_patterns | 1,853 | 267,459 | 68,160 | 4,920,581 |
| seasonal_behavior | 1,911 | 279,046 | 68,160 | 7,183,507 |

Transaction counts above are raw source lines, including deliberate duplicate/invalid lines in reporting challenges. They are not accepted completed-sale counts. Tiny coverage is 720 rows in ordinary/geographic/seasonal profiles and 712 in reporting challenges.

Seasonal standard input additionally has 163,289 interaction signals, 78,502 buyer-area mappings, 96 scheduled promotions, 117 resolved calendar/event rows and 12 fictional customers. Reporting standard input has 5,160 sparse stockout inventory facts. Other absent optional inputs are explicitly listed in manifests. Every generated profile includes offerings, although they remain strongly recommended rather than mandatory for general external v2 sources.

The reporting profile has 4 selected rows per mutation kind in tiny mode and 20 per kind in standard mode: exact duplicates, conflicting duplicates, cancellations, voids, invalid quantities, missing product keys, unsupported statuses, reviewed aliases and late transactions. All raw lines are shuffled. Standard reporting observation counts: 708 missing coverage statements, 772 partial, 700 unknown, 860 stockout category-days, 2,208 late coverage statements and 4,974 omitted sale lines. These overlap neither with the meaning of transaction mutation counts nor with a claim of cleaned targets.

### Output inventory and hashes

Files are `artifacts/inputs/<profile>_<size>.zip`, with adjacent `<profile>_<size>.receipt.json`. Reporting oracles are adjacent `<profile>_<size>_private_truth/` directories and never members of input ZIPs. Per-table checksums live in each input manifest; complete actual counts/bytes/ZIP digests were saved to ignored `artifacts/phase2_verification.json` after independent readback.

Final standard archive SHA-256 values:

| Profile | SHA-256 |
|---|---|
| ordinary_commerce | `5018fb7a13a252fe32c277dceb2f278186cbad75a6927cefd5b6abc0bb3343e1` |
| reporting_challenges | `d7eccaa5ece8d3a1a4c9f482023f2c1f0d65300b603f23efe840c1f7f2fcc7d1` |
| geographic_patterns | `a54443f224bbfc1629259d12b67c5307fb5dd362d01d77159b32ea897fde7aac` |
| seasonal_behavior | `fd45a19c71f78b189977246573235bfde7fafd3907c43e6a0b158e9feeca81aa` |

### Commands and verification

- Ran `python scripts/generate_synthetic_data.py --profile <profile> --size <tiny|standard> --seed 42 --output artifacts/inputs/<profile>_<size>.zip` while implementing individual scenarios. Final normalized inputs were regenerated through `generate_bundle(GenerationConfig(...), ..., overwrite=True)` for all eight combinations after final unit/config refinements. Only this phase's own generated artifacts and fixture were replaced.
- Ran `python scripts/verify_input_bundle.py artifacts/inputs/reporting_challenges_tiny.zip --generated`: valid envelope, generated integrity checked, raw rows still require cleaning, no training performed.
- An initial ad-hoc multiline verification invocation using `python -c` failed with a shell quoting SyntaxError before executing. The corrected PowerShell here-string piped to Python independently reopened all eight final ZIPs, checked generated integrity and each actual receipt's full-archive SHA-256, and saved `phase2_verification.json`: all passed.
- `python -m pytest -q`: final **51 passed**, including all-profile byte-identical replay, seed variation, shared IDs, declared dirty mutations and private ledger, units/active offerings/coverage, seasonal overlap/no-uplift cases, purchase-to-sale reconciliation, separately scoped buyer geography, extended catalog integrity, CLI generation/verification, fixture reconstruction, overwrite protection and corrupt/unsafe archive rejection. Full standard generations additionally run generated-integrity validation before writing.
- `python -m bale_ml info`: reports implementation phase 2 and `training_available: false`.
- `npm.cmd run test`: **3 passed**. `npm.cmd run build`: **passed** including TypeScript; approved execution was used due to the already-established sandbox directory restriction. No frontend dependencies changed. Browser smoke was not repeated for the caption-only website edit; the Phase 1 browser result remains historical, not a new Phase 2 run.
- `git ... diff --check`: passed. `git ... check-ignore` confirmed input ZIPs, private-oracle directory names and receipt files are excluded. Legacy notebook SHA-256 assertion passed. Notebook and manifest-schema JSON syntax parsed successfully; a general JSON Schema engine was not run.

### Decisions, provenance and limits

Geographic code/name pairs were checked on 2026-12-13 using the official [PSA Panabo registry](https://psa.gov.ph/classification/psgc/barangays/1102315000), whose displayed list is labeled 31 July 2025. The [city barangay page](https://panabocity.gov.ph/barangays/) was consulted as a secondary source. The package records the PSA URL/check date and uses 16 reviewed area identities at most. Coordinates are omitted. No real business turnover, personal contacts or household coordinates were sourced or fabricated as real records.

Determinism/clock resolution: the illustrative input manifest's wall-clock timestamp is optional and is omitted from canonical dataset bytes. Adjacent receipts contain actual UTC generation times and archive digests; manifest metadata explicitly declares that external provenance. Thus replayed ZIPs match without claiming a fixed historical timestamp was the actual creation time. Byte replay is verified in the current NumPy/zlib environment, not promised across arbitrary dependency implementations.

Size examples in the specification were interpreted as illustrative: extended mode increases stores/areas/rows while retaining the 120-product catalog. A 30-day extended ordinary input passed tests; full-span extended scenarios were not generated or benchmarked. Standard inputs were generated and validated, but model memory/training duration is not yet measured. No verified local back-to-school dates were supplied, so those events remain omitted rather than guessed. Synthetic seasonal/geographic differences and prices are configured assumptions, not measured causal effects or current price quotations.

Phase 2 acceptance gate: **PASS** for required tiny/standard scenarios. No new model metrics, ML evaluation, Colab execution, cleaning/panel correctness, trained exports or ZIP-to-website parity are claimed. Next is Phase 3: quarantining/cleaning, coverage-aware panels and issue-time features. The first runnable Colab training handoff remains Phase 5.

## Phase 3 — issue-time cleaning, daily panels and raw features

**Synthetic / Simulated Data — Not Actual Store Sales. `data_kind: synthetic` for all executed scenarios.**

Branch remains user-selected `revised_ml`, with the same baseline revision and existing uncommitted work preserved. No commit, reset, deletion, dependency installation or production integration was performed. The legacy notebook SHA-256 is unchanged. Phase 2 source ZIPs and private generator oracles were not modified by preparation.

### Implemented interfaces and policies

- `clean_snapshot` reconstructs visible facts before any duplicate/reference processing: `known_at <= issue_time`. UTC timestamps and Manila dates, explicit opt-in for documented naive source timestamps, reviewed aliases, finite positive sale quantities, stable catalog/offering/unit mapping, exact-copy removal, conflict quarantine, cancellation/void exclusion and scoped safety blocks are implemented. Unknown/unlocatable identities can refuse all numerical targets; future facts cannot poison earlier conflicts.
- Independent validation covers coverage, inventory, offerings, scheduled seasons/promotions, behavior and separate buyer geography. Exact visible metadata duplicates do not change totals, contradictory facts are not resolved by input order, and overlapping contradictory offering periods are refused. Static metadata assumptions and unprocessed persona rows are recorded explicitly. The generator report/oracle is not used to derive cleaning decisions or features.
- `build_daily_panels` produces area/category, store/category and store/product/variant panels. `units` is numerical only for observed/observed_zero states. Missing/partial/unknown reports, closures, unavailable/stockout states, inactive/unknown offerings, quarantine and incomplete area groups remain missing. Private `recorded_units` is an audit subtotal, not an alternative target. Area cohorts are fixed within each issuance and expose member counts and a cohort ID.
- `build_issue_features` produces raw seven-date requests with frozen historical anchors, 1/7/14/28 lags, strict calendar rolling means/std/trend and known-day counts, target calendar fields, overlapping known seasons, scoped campaigns/discounts, historical area means/shares, and historical logged behavior aggregates. No actual future targets are included. Missing behavior disables that family; duplicate/unlinked purchase signals do not become sale quantities. No learned encoder/imputer/scaler/model is fitted.
- Public `prepare_data(ExperimentConfig, input_bundle)` and `write_preparation` compose/write these stages. CLI `prepare` and `scripts/prepare_dataset.py` expose them. Output type is `bale_ml_private_preparation`, with private visibility, source kind, issue time, feature version and checksums. It is not a trained research bundle or a website ZIP.
- Added `DATA_PREPARATION_GUIDE.md`, public package exports and 36 searchable feature definitions, updated developer/README status, and expanded the new notebook with substantive explanations and package-driven example tables. The website source was unchanged in this phase.

Feature version: `issue-snapshot-features-v3.0.0` (independent of the v2 input format and website schema). Seven horizons share lags/windows anchored to `history_end`; lag 1 is the last completed historical day and lag 7 is six days earlier. `history_age_days` explicitly exposes stale/intraday history. These feature requests do not establish forecast eligibility. Learned preprocessing, chronological training/validation/test splitting, scored-key parity and ablation measurements belong to Phase 4.

### Executed preparation results

All runs used issue time `2026-11-30T23:59:59+08:00`, normalized to `2026-11-30T15:59:59+00:00`. Output directories are `artifacts/prepared/<profile>_<size>/`. Exact state counts, source audit counts and file checksums are retained there and summarized in ignored `artifacts/phase3_verification.json`.

| Profile | Size | Raw sale lines | Accepted completed lines | Duplicate copies removed | Quarantined lines | Cancelled/voided excluded | Future-known sale lines deferred |
|---|---|---:|---:|---:|---:|---:|---:|
| ordinary_commerce | tiny | 1,911 | 1,911 | 0 | 0 | 0 | 0 |
| reporting_challenges | tiny | 1,848 | 1,815 | 4 | 20 | 8 | 1 |
| geographic_patterns | tiny | 1,853 | 1,853 | 0 | 0 | 0 | 0 |
| seasonal_behavior | tiny | 1,911 | 1,911 | 0 | 0 | 0 | 0 |
| ordinary_commerce | standard | 279,113 | 279,113 | 0 | 0 | 0 | 0 |
| reporting_challenges | standard | 270,261 | 270,101 | 20 | 100 | 40 | 0 |
| geographic_patterns | standard | 267,459 | 267,459 | 0 | 0 | 0 | 0 |
| seasonal_behavior | standard | 279,046 | 279,046 | 0 | 0 | 0 | 0 |

These counts reconcile raw lines independently of the private generator ledger. Standard reporting also deferred 64 coverage facts that were not yet known. Its 100 quarantined sale lines include both versions of conflicting identities, not 100 unique sale identities. Clean-scenario closure/inactivity states are still missing targets even though there are no quarantined sale lines.

| Profile | Size | Area/category numerical observations / panel rows | Store/category numerical observations / panel rows | Store/product numerical observations / panel rows |
|---|---|---:|---:|---:|
| ordinary / geographic / seasonal (each) | tiny | 694 / 720 | 694 / 720 | 2,776 / 2,880 |
| reporting_challenges | tiny | 640 / 720 | 640 / 720 | 2,560 / 2,880 |
| ordinary / geographic / seasonal (each) | standard | 48,732 / 51,120 | 65,620 / 68,160 | 393,556 / 408,960 |
| reporting_challenges | standard | 46,374 / 51,120 | 62,453 / 68,160 | 374,582 / 408,960 |

Each tiny preparation produces 56 area/category, 56 store/category and 224 store/product feature requests. Standard preparations produce 336, 448 and 2,688 respectively. These are feature rows, **not forecasts**. Seasonal standard preparation validated/retained 163,289 interaction signals and 78,502 separately scoped buyer-area rows. All numerical target masks, unique panel keys and output hashes were checked in the eight-run verification script.

### Commands actually run and evidence

- `python scripts/prepare_dataset.py artifacts/inputs/reporting_challenges_tiny.zip --issue-time 2026-11-30T23:59:59+08:00 --output artifacts/prepared/reporting_challenges_tiny`: completed successfully. The same command shape for the standard reporting input also completed successfully.
- Invoked `prepare_data` / `write_preparation` directly for seasonal standard, then in a sequential Python loop for all eight input combinations. Final outputs replaced only this phase's own earlier preparation artifacts with `overwrite=True`. The loop asserted unique scoped date keys, missing numerical targets for every non-observed state, nonnegative observed targets and exact SHA-256 parity for each declared output file, then wrote `phase3_verification.json`: passed.
- `python -m pytest tests/test_preparation.py -q`: first 42 tests passed. Added independent temporal, privacy, CLI, inventory-conflict and empty-history cases; final `python -m pytest -q`: **100 passed** (11.45 seconds in the final full run). No ML models or trained binaries were loaded.
- Tests use independently specified quantities 1–40 to check exact lags/means/totals, real zero conditions and missingness. A multi-table future-mutation test checks all panel/feature values remain identical at the earlier issue despite changed future sales, coverage, catalogs, stores, offerings, inventory, events, promotions, user signals and buyer metadata. Tests also cover future corrections becoming conflicts only when knowable, naive time opt-in, local quarantine/global refusal, area cohorts, absent offerings, purchase linkage, behavior zero denominators and output hashes. All-profile tests generate their own inputs, and a read guard forbids access to private generator oracle paths.
- Trusted new notebook preview cells were executed locally through Python from their JSON source: **7 code cells completed**, yielding 56/56/224 feature requests and 36 dictionary entries. This confirms package calls and table selections execute locally; it is not a fresh Colab execution or a claim about saved/rendered notebook outputs. The legacy notebook was not executed.
- `python -m bale_ml info`: phase 3, `training_available: false`. CLI JSON now uses standard Unicode escapes to preserve metadata across Windows console encodings; canonical data files remain UTF-8.
- `git ... diff --check`: passed. `git ... branch --show-current`: `revised_ml`. SHA-256 assertion for the legacy notebook passed. Frontend tests/build/browser checks were not repeated because frontend source/dependencies were unchanged; earlier phase results remain historical evidence, not new Phase 3 runs.

### Remaining limits and gate

Coverage completeness is trusted as supplied. A hidden late sale cannot be discovered at an earlier issuance without future leakage; if its producer prematurely declared complete reporting, that claim can still yield an apparent zero. Static metadata without knowledge timestamps and arbitrary historical correction streams likewise cannot be independently reconstructed. Those limitations are explicit in the guide/audit. No assertion is made that synthetic coverage is audited real evidence or that generated patterns establish actual Panabo demand.

Category-level availability plus known active offerings is treated as scoped availability evidence. Known individual stockouts conservatively censor the category and dependent product targets. Complete-window requirements mean weekly closures can leave rolling features missing; Phase 4 must handle missing features inside training folds and withhold unsupported targets rather than filling sales gaps with zeros. Cohorts can change across issuances and must be checked during evaluation.

Phase 3 acceptance gate: **PASS** for implemented quarantine, coverage, identity/unit, temporal and feature behavior, with all eight required tiny/standard preparations exercised. Full-span extended preparation and arbitrary real-data adapters were not tested. No training, baselines, model selection, final-test evaluation, measured ablation benefit, publication eligibility or result ZIPs are claimed. The new notebook still requires the package already installed locally; source-ZIP upload/bootstrap and fresh-session Colab validation remain Phase 5 work. Next is Phase 4 modeling/evaluation; FastAPI and production Bale integration remain deferred.

## Phase 4 — models, validation-only selection, final test and publication

Date: 2026-12-14. **Synthetic / Simulated Data — Not Actual Store Sales. `data_kind: synthetic`.** Continued on user-selected `revised_ml`; baseline Git revision remains `2feb3fdcef4dc34bcdb35bda7f88a12b633e0a85`, with the implementation still uncommitted. No branch reset, commit, push or legacy-file deletion occurred. All eight original Phase 2 source ZIPs and the legacy notebook passed unchanged SHA-256 assertions.

### Implemented behavior and interfaces

- CPU Random Forest, XGBoost and LightGBM pipelines plus repeat-last-week and four-matching-weekday baselines. One pooled direct-horizon model per scope, with fixed issuance history and explicit horizon input; no recursive actual-future lag substitution.
- Predeclared chronological plans, fresh knowledge-filtered issue snapshots, training labels known only by each fit cutoff, cohort/unit-aware truth joins, and strict shared scoring keys. All learned one-hot encoding and median imputation/missing indicators fit inside each training fold. Unseen-ID transformation is supported, but cold/changed publication groups require enough observed training origins rather than receiving unsupported outputs.
- A0/A1/A2, and A3 only for observed training/validation telemetry, measured on identical keys. No hyperparameter search or A4 is claimed. Validation MAE selects method and variant; ties use a documented deterministic order. Selection is frozen/fingerprinted before test scoring and never replaced using final-test performance.
- Final test compares the frozen choice to the strongest validation baseline; deployment refits the frozen choice afterward using then-known historical targets. Finite/nonnegative publication is enforced; unsupported rows retain null predictions and reasons. Known future closures, offer expiry, inactive stores, cohort changes and explicit future inventory prohibitions are checked. Totals are explicitly independently estimated; no confidence intervals or inventory forecasts are invented.
- Metrics include MAE/RMSE/bias/WAPE with zero-denominator handling, rows/groups/folds, baseline-reference improvement and exact scored-key digests. Computed signed ablations, horizon/event slices, fit audits, coverage and refusal records are written privately. Synthetic-customer recommendations use a separate transparent preference/nearby-store/forecast-context ranking, with unknown availability and no relevance MAE or personal numerical forecasts. Real/mixed sources receive no synthetic-profile ranking.
- Public `pipeline.run_experiment`, `TrainingSettings`, typed `ExperimentResult`, `write_experiment`, CLI `train` and `scripts/train_experiment.py`. Added a detailed training guide and local package-driven notebook model/metric/ablation/forecast/recommendation previews. `bale-ml info` now truthfully reports training available. No backend or website training code was added.

### Producer correction and preserved inputs

Phase 4 publication checks exposed that generator v2.0.1 ended ordinary offerings at the observation cutoff. These are genuine explicit expirations under the contract, so bypassing them would be wrong. Generator v2.0.2 declares ordinary planned offerings through cutoff +365 days, retaining intentional earlier discontinuations and generating **no future actual sales**. New inputs use `*_forecast_ready.zip`; original ZIPs and the historical v2.0.1 fixture are preserved. An integration test confirms expired input still produces all-withheld future rows rather than fabricated zero forecasts.

New executed inputs: four `artifacts/inputs/<profile>_tiny_forecast_ready.zip` files and `artifacts/inputs/seasonal_behavior_standard_forecast_ready.zip`, each validated with hashes and generated integrity checks. Source row counts remain 1,911 / 1,848 / 1,853 / 1,911 for tiny profiles and 279,046 for seasonal standard. Catalog scheduling/provenance bytes differ from earlier source bundles; input identities must include generator version/file hashes, not dataset label alone.

### Actual executed experiments

All reported default runs used seed 42, 64 trees per learned candidate, 2 CPU threads, maximum 12 sampled base training origins and two validation issues. Tiny inputs have only five eligible weekly base origins, so all five are used. Dates: validation issues Nov 9 and Nov 16, final-test issue Nov 23 with targets Nov 24–30, and publication issue Nov 30 with dates Dec 1–7. These are historical research issuances relative to current date, not live business forecasts.

| Run directory under `artifacts/experiments/` | Published rows | Withheld rows | Validation-selected area/category | Store/category | Store/product |
|---|---:|---:|---|---|---|
| ordinary_commerce_tiny | 324 | 12 | Random Forest A2 | Random Forest A2 | LightGBM A2 |
| reporting_challenges_tiny | 264 | 72 | Random Forest A0 | Random Forest A0 | LightGBM A1 |
| geographic_patterns_tiny | 324 | 12 | Four-weekday baseline | Four-weekday baseline | LightGBM A2 |
| seasonal_behavior_tiny | 324 | 12 | XGBoost A1 | XGBoost A1 | LightGBM A2 |
| seasonal_standard | 3,263 | 209 | XGBoost A2 | LightGBM A2 | XGBoost A2 |

Standard seasonal validation used 3,798/4,119 training rows for area/category, 5,130/5,562 for store/category, and 30,698/33,290 for store/product in its first/second validation fits. Final-test fits used 4,440 / 5,994 / 35,882 training rows respectively. Those are supervised daily/horizon examples, not raw transaction counts. Later publication refits additionally use now-known final-test weeks; the test does not select those refits.

Actual standard seasonal held-out results, for identical rows within each scope:

| Scope | Frozen selected method | Validation MAE | Test MAE | Fixed baseline test MAE | Test RMSE | Test WAPE (%) | Scored daily rows |
|---|---|---:|---:|---:|---:|---:|---:|
| area_category | XGBoost A2 | 3.136755 | 3.396479 | 3.345016 | 5.118086 | 20.208891 | 321 |
| store_category | LightGBM A2 | 2.840461 | 3.021615 | 3.030671 | 4.148928 | 23.793980 | 432 |
| store_product | XGBoost A2 | 1.131572 | 1.124713 | 1.218825 | 1.556267 | 51.458804 | 2,510 |

The fixed reference baseline is the four-matching-weekday mean in all three standard scopes. The selected area model is **worse** than that baseline on this final test (MAE improvement -1.538504%); it was correctly not switched afterward. Store/category's +0.298817% and product's +7.721501% are descriptive results in this synthetic experiment, not claims of statistical significance or real-world validity. Bias and all raw values remain in `metrics.csv`.

Standard ablation results include both improvements and worsening: store/category Random Forest A1 changed MAE by +0.023953 versus A0, while area/category XGBoost A2 changed it by -0.115802 versus A0. A3 did not win the standard selection. No statement is made that season/geography/behavior caused sales changes or universally improved forecasting.

### Files, provenance and verification

Each experiment directory contains `experiment_summary.json`, `experiment_manifest.json`, `metrics.csv`, validation/test prediction CSVs, `forecasts.csv`, `refusals.csv`, `fit_audit.csv`, `coverage.csv`, `ablations.csv`, `horizon_metrics.csv`, `seasonal_metrics.csv` and `recommendations.csv`. The manifest type is `bale_ml_private_experiment`; no result ZIPs or model binaries were written. Exact source ZIP hashes, actual run IDs, selections, counts and default training seed were saved in ignored `artifacts/phase4_verification.json`; tiny-run summaries also appear in `phase4_tiny_runs.json`.

Actual dependencies: NumPy 2.5.4, pandas 2.3.3, scikit-learn 1.9.1, LightGBM 4.7.0, XGBoost 3.4.1, Python 3.12.6. Each run records its dependency versions and input digests. The standard run captured package-code hash `c23ad6e897240bd66e1519ea4750e033fd879ab510ca56787a67827aea08f0ea` at start. The current hash is `e33c6b62a13e47ed675ed2751266fd211af17642cdfbb1e71652688dd54ece94`: a verification recomputation confirmed the difference is only the later CLI capability text/phase/training-available flag, not model, feature, schedule or selection code. The recorded as-executed hash was not replaced with the current hash. Git revision is accompanied by `working_tree_dirty: true`; it is not a claim that this implementation exists at the baseline commit.

Commands/checks actually executed:

- `python scripts/generate_synthetic_data.py --profile ordinary_commerce --size tiny --output artifacts/inputs/ordinary_commerce_tiny_forecast_ready.zip`, then `python scripts/train_experiment.py ... --trees 8 --threads 1 --output artifacts/experiments/ordinary_tiny_smoke`: initial labeled smoke run passed. Its smaller tree budget is not used as the default reported benchmark.
- Direct `generate_bundle` / `run_experiment` / `write_experiment` calls ran all four tiny profiles with default settings. Direct calls also generated and evaluated the full multi-year standard seasonal input using the default 64-tree/12-origin plan: completed. No GPU, credentials or new installations were needed.
- `python -m pytest tests/test_forecasting.py -q`: 19 initial tests passed; two later tests added full expired-source refusal and real-source recommendation exclusion. Final `python -m pytest -q`: **121 passed** in 38.96 seconds. Coverage includes hand-calculated baseline/metric values, zero denominators, shared-key rejection, fold-only preprocessing with unknown IDs, all three actual estimators, enabled ablations, known-future refusals, label cutoffs, checksums and exact frozen selection. Perturbing only final-test sale quantities changed test truth but left validation metrics and choices identical.
- Executed the trusted new notebook's **11 code cells** locally through Python, including actual tiny model fitting, computed metrics/ablations and labeled recommendation previews: passed. No legacy notebook cells, uploaded Python or model binaries were executed. Notebook outputs remain unstored; this is local code execution, not a rendered/fresh Colab acceptance test. A Windows here-string punctuation encoding issue in one Markdown notice was corrected to the canonical UTF-8 synthetic notice.
- Independent readback of all five default experiment directories verified every output checksum, recomputed all MAE/RMSE/bias/WAPE/sample counts from saved predictions (tolerance 1e-12), reselected solely from validation CSVs, and checked finite/nonnegative published values plus null/refusal reasons for withheld rows: all passed. New source ZIPs passed generated semantic validation. Original Phase 2 ZIP digests and the legacy notebook SHA-256 remained unchanged.
- Dirty-scenario table concatenation emitted pandas FutureWarnings about all-NA column dtype inference. Readback of the wide mixed-scope standard CSV also emitted a nullable-column DtypeWarning. Neither was a failed fit or a dropped candidate; recomputed keys/counts/metrics/hashes passed. Numeric model columns are explicitly cast and learned imputation remains fold-local; pandas 3 compatibility is not claimed (`pandas<3`).
- `python -m bale_ml info`: phase 4 / training available. `git ... diff --check`: passed. Frontend source/dependencies were unchanged, so npm/browser checks were not repeated; previous phase results remain historical.

### Interpretation limits and gate

The default 12-origin budget samples supervised target weeks across the period; it is not a label for every historical date. The executed quarterly-like standard origin dates missed December target weeks. Thus its upcoming December forecasts must not be advertised as an empirically validated learned Christmas response, despite multi-year source records and known future calendar flags. A broader seasonal study needs predeclared greater origin coverage/seasonal validation and a new appropriate final test. This run validates the machinery and reports its measured conditional accuracy; it is not a complete annual-seasonality or real-business study. Synthetic development fixtures were repeatedly exercised for code verification, not presented as independent real-data trials.

Common-key filtering is conservative and excludes some groups/dates. Accuracy is conditional on those observed populations; null forecasts are meaningful outcomes. Completeness/static-metadata assumptions from Phase 3 remain. Category/product/area forecasts are independently estimated and not reconciled, future availability is assumed unchanged absent explicit contrary evidence, and recommendations have no relevance evaluation. Other standard-profile model sweeps and extended training were not run; all four profiles were trained at tiny size, and only seasonal behavior at full standard size.

Phase 4 acceptance gate: **PASS** for actual baseline/tree execution, fold-safe preprocessing, common-key comparisons, validation-only selection/final holdout separation, enabled ablations, publication/refusal behavior and separate synthetic rankings. Fresh Colab/source-ZIP bootstrap, private/public trained result ZIP exports, calibrated intervals and website result import remain unimplemented/unverified. Next is Phase 5: complete readable Colab runner and validated research/website exports. FastAPI and production Bale integration remain deferred.

## Phase 5 — readable Colab runner and validated exports

Date: 2026-12-14. Continued on user-selected `revised_ml`, baseline HEAD `2feb3fdcef4dc34bcdb35bda7f88a12b633e0a85`. Working tree remains dirty with the prior untracked implementation and this phase's additions. No commit, push, reset, branch replacement or removal of existing work occurred.

### Delivered behavior

- Replaced the new runner (not the legacy notebook) with all 22 specified chapters and 20 executable cells. Markdown explains the target, provenance, missingness, scope/units, features, leakage, baseline/fold design, selection/test distinction, ablations, refusals, rankings and interpretation. Actual preparation tables, fold dates, computed metrics, six PNG diagnostics, geography/seasonal summaries and a computed research narrative are displayed.
- `scripts/build_colab_source.py --update-notebook` builds an allowlisted source-only ZIP, pins its entire SHA-256 in the notebook, and places the matching notebook copy beside it. The source excludes the notebook to avoid a circular fingerprint, as well as environments, Git, agent settings, website dependencies, private data, generated results and model binaries. The standard-library first cell verifies that pin before executing even the bootstrap helper. Safe unpacking verifies payload membership/hashes, paths and limits, refuses differing existing content, and then permits installation of the reviewed local package.
- Source provenance survives extraction without Git: recorded revision/branch/dirty state is reused only when the package-code fingerprint matches. The actual fresh-kernel result records `source_transport=verified_source_archive`. Seed and sampled training-calendar coverage are now exported; model selection/training mathematics were not changed.
- `requirements-colab.txt` plus `constraints-colab.txt` pin the six scientific dependencies verified here. Colab requires Python 3.12+ for this pinned set and CPU only. Already-loaded incompatible scientific libraries trigger an explicit session restart instruction. Default generation is seasonal-behavior tiny, seed 42; other profiles, standard size and canonical input ZIP upload are selectable. Data uploads are never executed.
- `export_bundles` writes separate private `research_bundle.zip` and synthetic-only `website_demo_bundle.zip`, checks source/preparation/result identity and hashes, and validates readback. Research includes actual experiment CSVs, cleaning/preparation audits, feature dictionary, six diagnostic figures and a narrative. Public output uses allowlisted JSON dictionaries, aggregate history, long-form metrics, backtests, forecasts, descriptive insights and explained synthetic rankings. It omits raw sales/events, contact fields, private audit rows and all model binaries. Real/mixed inputs receive private research output only.
- Public validation checks ZIP limits/path safety/membership, duplicate paths/JSON keys, checksums, supported version/type/provenance, schemas, IDs/references, common metric populations, exact issue times/date horizons, finite values, null/refusal conventions, history states and unsafe/private fields. JSON Schema and TypeScript/Zod forecast/metric records were added alongside a deliberate computed 37,631-byte sanitized ZIP fixture. Browser record compatibility tests use that same Python-produced fixture and recompute every file hash. Full atomic browser ZIP import and dashboards remain Phase 6.
- Added `COLAB_RUN_GUIDE.md`, `EXPORT_BUNDLES.md`, updated README/capability reporting, and reproducible `build_notebook.py`, `check_notebook.py`, `build_result_schema.py`, `verify_phase5_artifacts.py` helpers. The source archive is rebuilt after runtime-source or included-guide changes; always use a matching notebook/ZIP pair.

### Commands actually run and evidence

- Installing notebook verification extras with `python -m pip install -e ".[notebook]"` initially failed because sandbox networking was blocked (WinError 10013). The approved escalated retry succeeded. This installed local verification tooling; it was not a fresh Google Colab dependency installation.
- Export smoke fitting used actual seasonal tiny inputs, all scopes, four-tree verification settings and both real estimator families plus Random Forest/baselines. Both result ZIPs validated. Subsequent unit tests trained their own small experiment, compared exported values exactly, exercised private-only real/mixed routing using relabeled synthetic test copies, and rejected mismatched inputs before writing. These routing tests are not studies using real customer data.
- The first nbclient attempt encountered restricted default IPython directories. Workspace-local Jupyter/IPython directories and the check helper resolved that; no global kernel registration or user configuration was changed. Windows Jupyter emitted a local TCP transport warning; it did not fail execution.
- `python scripts/build_colab_source.py --update-notebook`: final source contains 54 entries, 103,133 bytes, SHA-256 `5826d06162615b988ba97a03b71bc0000b8266d4bf57076ec53f510710efe67d`. Root notebook is 19,386 bytes, SHA-256 `a310f8872bdc6920e4e44242fea07bbfe2123f13ffa7384bcd9125a039f7183d`; the handoff copy is byte-identical.
- `python scripts/check_notebook.py --work artifacts/colab/release_kernel_check`: **20/20 code cells passed in a fresh local Jupyter kernel**, importing the extracted, verified source. Default 64-tree/two-thread/12-origin experiment actually trained. Dependency installation was explicitly skipped and installed versions checked against pins. Thus this verifies source bootstrap, CPU computation, rendering and export, but does not verify clean package installation in Google's runtime.
- `python scripts/verify_phase5_artifacts.py`: both final ZIPs validated; **336 forecast records and 192 long-form metric records** match private research CSV values within 1e-12. Six PNGs are present, and output/source provenance agrees. All eight original Phase 2 input hashes and the original legacy notebook hash remain unchanged. Machine-readable evidence is `artifacts/phase5_verification.json`.
- `python -m pytest -q`: final full regression suite passed **150 tests**. One new guard initially failed only because its expected error message excluded Windows zipfile's path normalization/membership rejection; the archive was refused correctly. The assertion was corrected to accept either safe rejection. JSON Schema validation exercised the actual manifest plus every forecast/metric record. After a final figure-label correction (natural area/category labels and source-kind-appropriate private plot titles), `pytest tests/test_exports.py -q` passed **29 tests** and the final matching notebook/source pair was rebuilt and executed again successfully.
- `npm run test` and `npm run build` first failed because sandbox access prevented esbuild reading the project path. Approved retries passed: **4 Vitest tests in 2 files**, TypeScript checking and Vite production build. No browser result-import success is claimed; no Phase 6 UI was implemented here. A Node experimental localStorage warning was nonfatal.
- `python -m bale_ml info`: phase 5, training and result exports available, Python 3.12.6, NumPy 2.5.4, pandas 2.3.3, scikit-learn 1.9.1, LightGBM 4.7.0, XGBoost 3.4.1, matplotlib 3.11.2. `git ... diff --check` passed for tracked changes; all new Python files were also exercised through the tests or notebook/build helpers.

### Computed final notebook output

The default tiny run published 324 daily forecasts and withheld 12. Validation selected XGBoost A1 for area/category and store/category (MAE 2.6490526403541916 in each scope), and LightGBM A2 for store/product (MAE 1.2603230509107646). These are measured synthetic verification results, not real-world effectiveness claims. The final test remained separate from selection. Full per-method validation/test values, bias, WAPE and counts are in both exports; training-calendar coverage exposes omitted seasonal target periods.

Files from the final kernel run are under `artifacts/colab/release_kernel_check/source/artifacts/run_20261214_090236_581332/exports/`:

| File | Bytes | SHA-256 |
|---|---:|---|
| research_bundle.zip | 784,796 | `d1c2ccdbbc7b605dc5d3630997c45c0459c0e543bbac5f1472e9eb63d1e36f3e` |
| website_demo_bundle.zip | 68,359 | `529e33507671c3917ced10a433e2ce448226010e71e118564c11304be101ea04` |

The executed evidence notebook is `artifacts/colab/release_kernel_check/executed.ipynb`; root notebook outputs are intentionally cleared. Both private output and executed research evidence remain ignored by Git. The small public fixture is explicitly permitted under `fixtures/exports/`.

### Handoff and gate

The user can now open `Bale_Product_Demand_Forecasting_v2.ipynb` in Google Colab, select a Python 3.12+ CPU runtime, Run all, upload the matching `artifacts/colab/bale_ml_source.zip`, review the generated tiny experiment, then download the two ZIPs. No separate dataset upload is needed for default generation. For larger runs change configuration to standard; no standard retraining was repeated in Phase 5. Read the run guide before uploading custom inputs.

Phase 5 gate: **PASS for accessible local checks** (fresh kernel, trusted source extraction, rendered notebook execution, actual training, separate validated exports and Python/TypeScript record compatibility). **UNVERIFIED:** clean remote dependency installation, Google's actual Colab execution and download behavior. Website ZIP import, role-specific charts, browser data parity and browser downloads remain Phase 6/7 work. A source ZIP or raw data import does not train models in a browser. No calibrated uncertainty intervals, FastAPI or production Bale integration were added.

### Phase 5 correction — preloaded Colab NumPy restart loop

The user's first actual Colab run exposed a setup defect that the dependency-install-skipped local notebook check did not cover: the first cell rejected an already-loaded incompatible NumPy **before** pip could install the required version. Restarting therefore repeated the same error. The earlier advice to restart alone did not resolve it.

Dependency setup now lives in the standard-library-only trusted bootstrap helper. It snapshots live module versions and installed versions, installs the pinned reviewed package first, verifies the resulting installed versions, then requests a session restart only if an already-loaded library is stale. It checks live `__version__`, so updated on-disk metadata cannot conceal old in-memory NumPy. After a session restart loads the installed version, setup proceeds. A pip failure propagates without falsely claiming installation succeeded; test-only skip-install still refuses an incompatible environment. The guidance explicitly distinguishes Restart session from disconnect/delete runtime, which would discard the installation.

Five regression tests simulate preloaded-old NumPy, successful installation followed by restart, stale memory despite correct on-disk metadata, a clean kernel, skip-install rejection and pip failure. The notebook generator calls the tested helper; the root notebook and matching source ZIP were regenerated. The new source ZIP SHA-256 is `46b9ea1432b467abda4bb5eee0471aaf4b5eeca8e961cb5b5987326dfe054b11`, superseding the earlier handoff hash above. Both files must be replaced together in Colab. No model, dataset, evaluation or website schema logic changed. Fresh local execution evidence for this correction is under `artifacts/colab/numpy_restart_fix/`; remote pip installation and a successful restarted Google Colab run still require verification there.

Correction verification: `pytest tests/test_colab_bootstrap.py -q` passed 5 tests; full `pytest -q` passed **155 tests**. `check_notebook.py --work artifacts/colab/numpy_restart_fix` passed **20/20 executable cells** in a fresh local kernel with existing pinned dependencies (installation skipped). `verify_phase5_artifacts.py --work artifacts/colab/numpy_restart_fix` validated both new ZIPs, all 336 forecast records and 192 metric records against private results, and legacy/original-input preservation. The rebuilt source is 104,225 bytes; root notebook is 18,344 bytes, SHA-256 `a726dd1008945cf90de9b46fda37cbef8049a4ca4231458d34386e2c45c510a4`. Updated artifact digests are recorded in `artifacts/phase5_verification.json`.

## Phase 6 — static research, store and customer simulation

Date: 2026-12-14. Continued on `revised_ml` at unchanged baseline HEAD `2feb3fdcef4dc34bcdb35bda7f88a12b633e0a85`. Existing uncommitted/untracked work was preserved; no branch change, commit, push, reset or destructive cleanup occurred. No Python ML, model-selection, dataset-generation or export-schema implementation changed in this phase. The corrected Phase 5 notebook/source pair was deliberately left intact, with source SHA-256 `46b9ea1432b467abda4bb5eee0471aaf4b5eeca8e961cb5b5987326dfe054b11`. The source archive is a frozen Phase 5 handoff; current frontend documentation can be newer than the guides inside that snapshot. No new source upload is needed just to use the website.

### Implemented behavior

- Replaced the active foundation routes with a local import page, home/methodology pages, seven research sections, optional store/customer profile routes, and the existing controlled unknown-route view. The synthetic notice remains visible at the top, including while scrolling. App-level run/perspective selectors and a searchable natural-name store selector use imported dictionaries. Run selection is distinct from role simulation; no authentication claim is made.
- Implemented `ForecastDataSource` and `ImportedBundleDataSource`, with up to five in-memory runs, idempotent identical import, explicit rejection of conflicting content sharing a run ID, removal, profile-scoped queries and atomic activation. Failed validation retains the previous run. No selected file is uploaded externally or persisted; refresh clears runs/previews.
- ZIP validation examines central/local headers before JSZip normalization or decompression: compressed/expanded/entry/file-count limits, safe allowlisted names, duplicate entries, supported compression, no encryption/multipart/ZIP64/symlink entries, local-header consistency and non-overlap. Streaming expansion is stopped beyond declared size. CRC-32 and SHA-256/byte declarations are checked. Strict UTF-8/JSON parsing rejects duplicate/poison keys, excessive nesting, nonfinite values, unsafe HTML and private fields. Zod schemas and relational checks cover all required and optional records, dictionaries, foreign keys, units, exact issue times/horizons, seven-day group completeness, null/refusal semantics, common metric populations, selected-model evidence, history states, calendar knowledge, geographic percentages and ablation parity.
- Research views display source/issue/export dates, source revision and dirty state, budget/seed, actual fold dates, frozen selections, comparison runs, table cleaning counts, coverage/refusals, stage-separated error metrics, chronological scored actual/predicted curves and daily MAE, feature ablations/dictionary, positive seasonal training counts, geographic comparison charts/tables and overlapping configured global periods. Local campaigns retain scoped calendar labels. No coordinate map, causal seasonal uplift, calibrated interval or browser retraining is fabricated.
- Store views default to the first imported store, preserve invalid explicit IDs as errors, and use only that store's forecasts for category/variant rankings, daily details, filtered exports and product history/prediction curves. Category, product/variant, day and publication-status filters are available. Partial/withheld totals stay null. Category totals are independent of product estimates. Separate area observations and matching calendar context are explicitly labeled. Inventory remains unavailable without evidence.
- Customer views default to the first supplied fictional profile and show only its rule-based rankings, explanation reasons, stock status as provided, same-area observed trends and nearby catalog listings. A catalog listing is not stock/opening-hours evidence. Runs without customer profiles have honest empty states.
- Raw CSV/canonical-input ZIP inspection is a different widget: columns, quoted-record counts and five truncated preview rows, never model results. It uses stricter preview budgets, rejects unsafe entries and duplicate/empty headers, and can be cleared independently. It is not a substitute for source validation/cleaning in Python.
- Added accessible paginated tables alongside canvas charts, responsive layouts, keyboard controls, chart PNG downloads, exact-value filtered CSV/JSON with run/source/filters, spreadsheet-formula protection for text, and escaped/script-free printable HTML reports. Rounding affects display only. Printable reports can be opened locally and printed to PDF.

### Computed fixtures and actual verification

The existing seasonal tiny fixture remains unchanged: 37,631 bytes, SHA-256 `cb5fea5ff727d106c0572972095467cd0759a2d721cb11414906bb55f0aa4fb3`, run `20261214T003739Z_702b29fd`. Its byte-identical copy under `website/public/examples/` is loaded only by the explicit example button; the ZIP exception in `.gitignore` is deliberate and synthetic-only.

For a second genuine run, the package generated `artifacts/inputs/phase6_ordinary_tiny.zip`, trained ordinary-commerce tiny with seed 42, four trees, one thread, three training origins and the fixed 2026-11-30 issue, then exported via `export_bundles` with seven history days. Private outputs remain ignored under `artifacts/exports/phase6_ordinary/`. Its sanitized `fixtures/exports/ordinary_commerce_bundle.zip` is 32,196 bytes, SHA-256 `ed990d44e712d2eaf5749b130d9d47eced50ab29d649aa8b6427c06536123ba8`, run `20261214T042830Z_21230769`. Both fixtures were independently read back through the Python validator. These related synthetic verification runs are not independent scientific trials or real-business performance evidence.

Commands/checks actually run:

- `npm run ...` initially hit this Windows shell's script policy for `npm.ps1`; `npm.cmd` used the installed command shim without changing system policy. Sandboxed Vitest/Vite/Playwright then hit esbuild path access restrictions; approved escalated retries ran successfully. The first example import path was outside Vite's allowed root; a deliberate sanitized public asset copy resolved it. JSZip's runtime streaming API is absent from its object typings; a narrow typed adapter documents the versioned API used, rather than disabling TypeScript checking.
- `npm.cmd run typecheck` passed. `npm.cmd run test` passed **32 Vitest tests in 3 files**. Coverage includes computed-value identity, checksums and CRC, unsafe/duplicate paths, JSON duplicate/private keys, malformed/negative/null/time/reference records even with recomputed hashes, metric populations and selection evidence, atomic/idempotent runs, store/customer query isolation, exact numeric CSVs/formula escaping, multiline CSV counting and raw-versus-result separation.
- `npm.cmd run build` passed TypeScript and Vite production output. Nonfatal advisories: Zod dependency comment annotations, Node experimental localStorage, and the ECharts-containing chunk size (approximately 953 kB minified / 319 kB gzip). No library/dependency installation or global execution-policy change was performed in Phase 6.
- Initial browser tests exposed ambiguous test locators for the two Overview links and store-category label; these selectors were scoped to their navigation/combobox. The full notebook-export check then found a real first-visit bug: Vue Router provides an empty string for absent optional profile IDs. Store/customer selectors now fall back only for absent/empty IDs, while invalid explicit IDs remain controlled errors. Browser regression assertions cover the first default profiles as well as switching them.
- Final `npm.cmd run test:e2e` passed **4 Chromium tests** against the production preview, without a Python server. Tests imported the actual seasonal and ordinary fixtures, checked algorithm-table values against ZIP records, rendered research routes/charts, switched two stores/two customers, checked scoped recommendations, verified stage/run-dependent values, downloaded filtered CSV/JSON/HTML, rejected both a checksum corruption and a recomputed-hash invalid-store record without changing the active run, and kept raw inspection separate.
- The fourth browser check imported the full locally executed notebook export (68,366 bytes, run `20261214T035715Z_4a6e5352` from the NumPy-fix execution). It verified three exact first-day product predictions in the visible store table and rendered store history/category charts. This check actually ran locally; in a checkout lacking executed-notebook artifacts it explicitly skips, while portable computed fixture tests still run.
- Desktop and 390-pixel mobile store/customer screenshots were captured under ignored `website/test-results/`. Customer mobile layout was visually inspected; browser assertions verified no document-width overflow in both profile views and no page JavaScript errors in the main role workflow.
- `python scripts/verify_phase6_artifacts.py` passed: all **5 downloaded CSV rows** and **5 downloaded JSON records** match their computed source predictions and selected store, printable HTML contains the correct run/notice with no script, four screenshots have valid PNG signatures, both Python fixture validators pass, and the example copy matches its source. It also confirmed the notebook/source pin, legacy notebook and original eight input ZIPs remain unchanged. Detailed hashes/evidence are in `artifacts/phase6_verification.json`.

The Python suite was not repeated for frontend-only changes; its previous **155 passed** result remains historical. New ordinary generation/training/export and both public fixture readbacks actually ran in this phase. The new manual verification helper checks browser output without creating a backend dependency.

### Launch, acceptance and remaining boundaries

See `docs/WEBSITE_RUN_GUIDE.md`: from `website/`, use `npm.cmd run dev` on Windows, open the printed localhost URL, choose Import, select the Colab-produced **website_demo_bundle.zip**, then explore research/store/customer views and local exports. The private research ZIP, source ZIP and raw input ZIP are separate contracts. Production assets are under `website/dist/` and require static HTTP serving; HTTPS/localhost supplies browser SHA-256. The guide covers limits, exact filtering semantics, comparison caveats and repeatable checks.

Phase 6 gate: **PASS for local production-build/Chromium import, role charts, profile isolation, computed value/download parity, rejection behavior and responsive checks**. No remote hosting, Firefox/WebKit, physical-device test or successful Google-hosted training/download is claimed. The NumPy installation/restart fix still needs confirmation in the user's Colab runtime. Phase 7 remains consolidated end-to-end/regression/documentation acceptance; no FastAPI or production Bale integration was added.

## Store Owner Demand Intelligence revision — 19 December 2026

Implemented incrementally on `feature/intelligence_v2`, based on `71edfc8d22ccc822b1d9126450dfa23395be7546`. The initial working tree was clean. Changes remain uncommitted; no reset, deletion, branch replacement, commit, push or history rewrite was performed. Original input fixtures, both original computed result fixtures, their original public example and the legacy notebook were programmatically confirmed unchanged. Historical reports above remain historical evidence.

### Revision gates and requirement status

| Gate | Executed result |
|---|---|
| R0 audit/instructions | PASS: reconciled historical rebuild instructions with incremental SO scope; updated master, agent instructions and guides |
| R1 recorded-sales/buyer analytics | PASS: independent ledgers verify censoring, overlaps, annual growth, assortment changes, distinct orders, missing/late delivery evidence; all four generator profiles remain tested |
| R2 trained-model selection | PASS: three trained algorithms and baselines execute on common chronological keys; trained selection and separate baseline evidence freeze before final test |
| R3 export/schema/import | PASS: v2 readback, JSON Schema and browser checks; original v1 imports preserved; corrupted records/geometry rejected even with recomputed hashes |
| R4 notebook/website | PASS locally: 24 code cells in a fresh kernel, matching source ZIP, research/website ZIPs, Overview/Seasonal Demand/Geographic Sales and verified map |
| R5 end-to-end | PASS locally: final notebook ZIP imported in Chromium; exact forecast, history, seasonal, product-filtered buyer quantity/order and CSV parity; store switching and 390-pixel mobile map verified |

| Requirement | Status and delivered behavior |
|---|---|
| SO-01 | Implemented/locally verified: store product-variant rankings by historical event/year, quantities, coverage, comparable growth, chart/table |
| SO-02 | Implemented/locally verified: category event/year rankings, overlapping periods, daily observations and cross-year comparison table |
| SO-03 | Implemented/locally verified: full-source-period date filters, product/category best sellers and trends; recorded totals separate from model targets and future estimates |
| SO-04 | Implemented/locally verified: buyer-delivery rankings, independent distinct-order scopes, category/product/date filters, known/unknown coverage and public-boundary map; no geographic future forecast |
| SO-05 | Implemented/locally verified: daily seven-day product/category model outputs, calendar context and actual seasonal-feature-use flags, forecast charts, explicit out-of-horizon message |
| SO-06 | Implemented/locally verified: separate overall store product/category rankings, exact exported seven-day totals, daily details and unavailable totals/ranks for withheld dates |

### Changes and compatibility

- New reusable `src/bale_ml/insights/store_owner.py` reports accepted recorded sales without changing leakage-safe target eligibility. Category growth additionally requires comparable product assortment. `cleaning/snapshot.py` quarantines order IDs reused across completion dates and checks buyer knowledge against the latest completed line.
- Input schema remains `bale-ml-input-v2`; no new required column. Generator v2.1.0 retains four profiles and adds geographic-profile delivery mappings independently of personal interaction telemetry. Existing generated source archives were preserved.
- `forecasting/engine.py` selects only trained candidates for publication. Baselines remain comparisons and warnings, not hidden evidence. Missing/stockout/insufficient targets retain refusals; no frontend multiplier or extra horizon was introduced.
- Website result 2.0.0 adds full-period store history/seasonal summaries, buyer daily aggregates, forecast context/rankings and attributed GeoJSON. Python `exports/store_validation.py`, archive/version handling, JSON Schema, TypeScript/Zod schemas/importer and scoped data-source methods changed together. V1 results retain original views and show unavailable messages for new reporting.
- `geography/` contains the pinned public 40-barangay Panabo asset and source license. PSGC joins replace label guesses; original asset bytes are protected from Git newline conversion. ECharts renders local polygons without remote tiles; unknown delivery and unmapped areas remain distinct.
- Existing store workspace/URLs were retained with seasonal/geographic routes and `StoreIntelligence.vue`. Researcher/customer views, comparison/import/export flows and simulation notices remain. Map accessibility descriptions explicitly distinguish unavailable observations from zero.
- Notebook authoring, source-pack builder, root notebook and matching Colab handoff were updated. Sections 19A–19D explain SO reporting through reusable modules. Private research includes the new reports even for real inputs; public website bundles remain synthetic-only.
- Added computed example builder, artifact verifier, Python reporting tests, frontend contract/semantic tests and browser parity checks. Governing docs, input/ML/export/website guides, README and revision contract were updated; detailed field semantics and commands are in `docs/STORE_OWNER_REVISION.md`.

### Computed artifacts and measured results

The new portable `fixtures/exports/store_intelligence_bundle.zip` and byte-identical public example are **543,057 bytes**, SHA-256 `d8e3ea0c5f681a89625aa37ed6512555bafeb61173ae7a14466da00cebe51869`, run `20261219T114601Z_20636ed1`. They were generated and trained through actual package code with a small four-store catalog, 2024-01-01–2026-11-30 source history, four trees, one thread and three training origins. They contain **42,600** store historical rows, **690** seasonal summaries and **46,252** buyer aggregate rows. This is functional evidence, not a full-budget annual forecasting study.

The final matching source ZIP is `artifacts/colab/bale_ml_source.zip`, SHA-256 `2912ea791e99b2fa33e1d5269a7dda060e1c8e4510f7605b706f8c5f74d2c52c`, with 61 files including geometry and its license. The notebook alongside it is byte-identical to the root notebook. Fresh local execution is under `artifacts/so_revision_notebook_final/`; its real website ZIP is **118,998 bytes**, SHA-256 `4f7b6df61f31568c277fbe86e9e5151a6c788f1bbbd2447329471e121ddd091c`, run `20261219T120546Z_b9b6b949`. It contains 3,600 historical rows, 324 published and 12 withheld daily forecasts. It used the notebook's 90-day tiny input, 64 trees, two threads and 12 training origins.

| Scope | Selected trained model/ablation | Validation MAE | Held-out MAE | Held-out RMSE | Held-out WAPE |
|---|---|---:|---:|---:|---:|
| area/category | XGBoost A1 | 2.649053 | 2.898359 | 4.041271 | 33.229594% |
| store/category | XGBoost A1 | 2.649053 | 2.898359 | 4.041271 | 33.229594% |
| store/product | LightGBM A2 | 1.260323 | 1.238281 | 1.783304 | 56.787402% |

These are computed synthetic, eligibility-conditional results. Equal area/store category scores reflect this small catalog's composition, not independent replications. The full metric files preserve baseline scores, bias, sample counts, scored-key hashes and stage labels. No universal winning algorithm, real-business accuracy or learned annual Christmas response is claimed. Calendar/seasonal training coverage remains explicit.

### Commands actually executed and verification

- `.\.venv\Scripts\python.exe -m pytest -q`: final **170 passed** in 102.92 seconds. Focused preparation/generator, reporting/export and later reporting/schema runs also passed during implementation.
- `npm.cmd run test`: final **42 passed in 4 files**. New tests cover multi-year v2 import, store/date/event isolation, incomplete recorded subtotals, full-horizon rankings, unknown buyer geography and corruption with recomputed hashes; original v1 tests remain.
- `npm.cmd run build`: final TypeScript/Vite production build passed. Nonfatal Zod comment annotations and ECharts-containing chunk-size advisory remain (approximately 1,076 kB minified / 357 kB gzip). No dependency installation or global execution-policy/Git-configuration change was made.
- `npm.cmd run test:e2e`: final **6 Chromium tests passed**, with **no skips in this environment**. They exercised both original runs, the new multi-year example and the final fresh-kernel notebook ZIP, role/store/customer switching, historical/year filters, applied calendar context, exact raw forecast values, buyer product filtering, order counts, downloads, malformed bundles, mobile layout and no page JavaScript errors. Portable checkouts lacking local notebook artifacts explicitly skip the two local-artifact cases; computed-fixture cases remain portable.
- `python scripts/build_intelligence_example.py --output artifacts/store_intelligence_revision --fixture fixtures/exports/store_intelligence_bundle.zip`: generated, trained, exported and validated the new actual example. Private input/research output stayed ignored. Its public copy was added without replacing the original example.
- `python scripts/build_result_schema.py`: emitted v1 and v2 schemas. JSON Schema checks ran successfully for the v2 manifest, history, buyer records, forecast insights and geometry.
- `python scripts/build_notebook.py`, then `python scripts/build_colab_source.py --update-notebook`: rebuilt the notebook and matching reviewed source. After final documentation/license packaging changes, the source pin was refreshed.
- `python scripts/check_notebook.py --work artifacts/so_revision_notebook_final`: **24 code cells passed in a fresh local kernel**. Existing pinned dependencies were checked; pip installation was intentionally skipped by the local verification helper. Both output ZIPs were validated. Earlier local execution under `artifacts/so_revision_notebook` also passed.
- `python scripts/verify_store_owner_artifacts.py`: **PASS** for source pin/resource inclusion, root/handoff notebook equality, executed-cell completeness, private/public ZIP validation, v1 compatibility, example-copy parity, original fixture/legacy preservation and **all 5 downloaded product-filtered CSV rows** against independently grouped source aggregates. Structured evidence is `artifacts/store_owner_revision_verification.json`.
- The 390-pixel buyer map screenshot under ignored browser test results was visually inspected. The map, controls and table fit the viewport; the persistent synthetic notice remains visible.
- `git diff --check`: passed; Windows LF/CRLF advisories were nonfatal. Initial Git inspection used a command-scoped safe-directory setting because the sandbox user differs from the repository owner; no global setting was changed.

Initial frontend checks exposed a tooltip spread type error, a map fingerprint computed with Windows' default encoding rather than UTF-8, and an overly exact cross-language floating-point sum assertion. These were corrected: imported v2 ranking totals are displayed verbatim, derived sums use numerical tolerance, and geometry verification retains a canonical UTF-8 fingerprint. Browser iterations exposed ECharts replacing the accessible map description with NaN labels for unmapped areas, plus two exact-label test locators; explicit descriptions and role-based selectors resolved them. Final passing results above supersede those failed iterations, which are not concealed as passes.

### Remaining verification and limitations

Google-hosted Colab dependency installation, upload/restart prompts and downloads remain **NOT VERIFIED**. Local fresh-kernel execution and exact notebook-export-to-browser parity passed. Firefox/WebKit, physical-device testing, hosting deployment and a new full-budget standard/extended-catalog research benchmark were not run. The four-profile tiny regression suite and multi-year small-catalog functional run passed.

Historical sales remain coverage-qualified subtotals; unknown buyer areas are not estimated. Geographic future forecasting, calibrated intervals, latent unmet demand, production authentication, FastAPI and production Bale integration remain outside scope. Large exports retain explicit archive budgets and fail rather than silently truncate history. Sources with no matching PSGC shapes retain known-area tables without invented map locations. Trained-only publication can underperform a baseline, which remains reported.

For the concrete handoff, upload the notebook and source ZIP together from `artifacts/colab` to a fresh Colab CPU runtime; run and download private research and synthetic website ZIPs separately. From `website/`, launch `npm.cmd run dev`, import the website ZIP or choose **Open store intelligence example**, select a store and explore Overview, Seasonal Demand and Geographic Sales. Browser imports do not retrain models.
