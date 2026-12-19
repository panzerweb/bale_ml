# Testing, Acceptance Criteria and Definition of Done

**Current revision:** additionally verify SO-01–SO-06, v1/v2 compatibility, trained-only publication with stronger-baseline warnings, multi-year historical math, buyer order counts/coverage, sourced map and exact browser/export parity. Follow R0–R5 in [STORE_OWNER_REVISION.md](STORE_OWNER_REVISION.md).

The project is complete only when a generated synthetic input can be processed in Colab/Python and the **actual exported values** can be imported, explored and exported by the Vue website. A visually functioning UI alone is **not** acceptance.

## 1. Python/data correctness tests

| Test group | Required assertions |
|---|---|
| Input manifest | Required files and columns present; checksum verification; safe ZIP paths, size/file-count controls; schema-version rejection |
| Deterministic generation | Same `seed + config + version` produces equal rows/digests; different profiles have documented differences |
| Natural naming | Display labels contain no `Demo-`, `Mock`, `Store-Demo`, fake numbered placeholder suffixes; geographic spellings match curated registry |
| Synthetic disclosure | Manifest, notebook, report and website always clearly identify source type |
| Foreign keys | Completed transaction IDs map to stores/products/categories/areas; product-offering effective dates respected |
| Cleaning | Exact duplicates removed once; conflicts quarantined; cancelled/voided excluded; invalid quantities quarantined; aliases normalize safely |
| Temporal | `known_at` after issue time never enters historical features or training snapshot; no target leakage in lag calculations |
| Coverage | Report missing/partial, closure, offering inactive and stockout not misclassified as true zero |
| Geography | Store-origin and buyer/delivery geography are not merged; area groupings match contributing stores |
| Seasonal calendar | Event flags overlap correctly; Halloween Oct 31, Undas Nov 1–2; event effective knowledge timing honored |
| Buying behavior | Only prior known event aggregates enter features; missing optional user events disables A3 cleanly |
| Folds | No future observations in training; same scoring keys per candidate; last test left untouched for selection |
| Metrics | MAE/RMSE/WAPE/bias formulas correct; WAPE of zero actual sum is null/NA; row counts correct |
| Models | All three algorithms plus baselines execute on tiny fixture; deterministic within documented tolerance; no negative published forecast units |
| Publication | Missing/unknown/stockout/insufficient history leads to explicit refusal or documented fallback; no invented confident values |
| Reconciliation | Category vs product totals either consistent or declared independent; units stable |
| Ablation | A0/A1/A2 (A3 when available) use identical eligible rows and report both improvements and worsening |
| Private/public split | No real personal record, raw transaction, private quarantine or unsafe model binary in website ZIP |

## 2. Colab notebook acceptance

A *fresh* Colab runtime (CPU only) should:
1. Load the notebook from GitHub or upload, then obtain matching repo source (clone/check out a verified revision or upload a source archive).
2. Install the package and compatible pinned dependencies without manual editing of local absolute paths.
3. Accept a canonical input ZIP through a simple upload step **or** deterministically generate a tiny sample.
4. Run the entire pipeline with instructive chapter outputs for cleaning, feature engineering, training, evaluation, ablation, forecasts and export.
5. Produce verifiable `research_bundle.zip` and `website_demo_bundle.zip` with checksums, run metadata, source provenance and forecast status.
6. Show readable caveats about synthetic data and actual forecast target.

If direct Colab execution is impossible from Codex's runtime, verify headless notebook tests locally where possible and mark Colab execution **NOT VERIFIED**, with precise instructions for user verification. Do not claim that upload/Colab execution has happened unless it has.

## 3. Website unit and browser tests

| Page/flow | Required proof |
|---|---|
| Import | Valid ZIP accepted, invalid ZIP rejected without crashing; checksums enforced |
| Source inspector | Raw CSV/ZIP preview is clearly separate from model results and never launches training |
| Researcher metrics | Values and sample counts match imported files for each scope/run |
| Geographic trends | Correct city/barangay labels; no fabricated coordinates; correct store-origin basis |
| Seasonal | Event overlap visualization, correct calendar dates and provenance; no simulated forecast recalculation in browser |
| Store switch | Choosing `Tindahan ni Aling Nena` changes to its own product and category rows and never silently mixes another store |
| Customer switch | Choosing `Mika` yields only that synthetic profile's ranked products and explanation reasons |
| Exports | Filtered CSV/JSON values, run ID and source kind match active run; no misleading 'real data' designation |
| Responsive | No critical overflow at mobile and desktop viewports; keyboard access to controls |
| No backend | Site builds and demonstrates from static files only; no FastAPI/production Bale dependency |

## 4. End-to-end golden scenario

1. Generate `ordinary_commerce` `tiny` synthetic input using fixed seed.
2. Run cleaning/feature/model pipeline through actual Python implementation and produce a website ZIP.
3. Import that ZIP through frontend importer; compare at least three specific forecast rows/metrics using actual programmatic assertions (no copied/static screenshot numbers).
4. Switch to a second imported run from `seasonal_behavior`; verify run-dependent charts update and synthetic notice remains visible.
5. Select two store profiles, check changing product/category predictions. Select two synthetic customers and check recommendation scope and reasons.
6. Download filtered CSV and verify values match imported payload and include provenance.
7. Corrupt checksum and one forecast record separately; ensure controlled rejection.
8. Execute tests/build and record outcomes in implementation report.

## 5. Suggested developer commands (to be implemented in repo)

```bash
python -m pip install -e '.[dev]'
python -m pytest -q
python scripts/generate_synthetic_data.py --profile ordinary_commerce --size tiny --seed 42 --output artifacts/inputs/ordinary_tiny.zip
python scripts/verify_export_bundle.py artifacts/runs/<run_id>/website_demo_bundle.zip
cd website
npm ci
npm run typecheck
npm run test
npm run build
npm run test:e2e
```

PowerShell equivalent for Python editable dev install may use `python -m pip install -e ".[dev]"`. Commands are **intended project interfaces**, not claims they already exist. Codex should implement/document exact working names, and should not assume every CI environment can run full browser automation.

## 6. Definition of Done — checklist

- [ ] New feature branch created safely; old history recoverable; legacy audit documented.
- [ ] One Colab-first notebook at repository root; no duplicate ML implementation in cells.
- [ ] Reusable importable Python package and CPU-compatible dependency list.
- [ ] Four documented deterministic synthetic scenarios; date periods, seeds, stores, product categories and corrupted data cases reproducible.
- [ ] Natural names for displayed stores/geography/products, and inescapable synthetic provenance metadata/UI.
- [ ] All targets, units, area semantics, stockout/coverage caveats defined.
- [ ] Leakage-safe cleaning, feature engineering, baselines, time-based validation/final test, model comparison and ablations.
- [ ] Actual 7-day product and category forecasts, statuses and coverage; no missing-data fabrications.
- [ ] Private research ZIP and browser-safe website ZIP, checksum/schema validated by Python and frontend.
- [ ] Vue researcher/store/customer demo works offline from imported results without FastAPI.
- [ ] Tests pass; unsupported validation is explicitly marked unverified.
- [ ] README, handoff instructions, generated output examples and final implementation report are complete.
- [ ] No production API integration, no real data published, no unsupported claims about actual Panabo demand.

## 7. Reporting discipline

`docs/IMPLEMENTATION_REPORT.md` must contain exact *commands run*, results, failure logs if any, source commit/branch, data generator settings, actual row counts, supported versions, output artifacts and limitations. A checkbox in an implementation plan is not evidence that the behavior works.
