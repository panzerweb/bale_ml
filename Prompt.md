# Codex Master Prompt — Bale ML Research & Simulation Lab

**Read this file first.** Continue the existing implementation incrementally on `feature/intelligence_v2`. The Store Owner Demand Intelligence revision below supersedes historical reset, deletion, rebuild and scaffold instructions. Preserve working code, fixtures, history and unrelated researcher/customer functionality. Complete accessible implementation and verification; record external blockers honestly.

## Current revision — SO-01 through SO-06

Implement store-scoped historical seasonal product/category rankings by event occurrence and year, general historical date-range rankings, historical buyer-delivery barangay sales with distinct completed-order counts and unknown-area coverage, and a verified public-boundary map. Preserve overlapping events and distinguish recorded sales from nullable ML targets: partial reporting/stockouts retain accepted recorded subtotals with warnings; growth requires comparable complete periods.

Publish seven-day product/category forecasts from the best **trained ML candidate**, selected by validation MAE only. Retain baseline comparisons and disclose baseline superiority without switching using final-test outcomes. Export daily event context separately from features actually used by the winning ablation. No frontend forecast multipliers or forecasts outside days 1–7.

Keep real inputs and research exports private; website exports remain synthetic-only. Website result version 2.0.0 adds full-period bounded historical reporting, seasonal occurrences, buyer aggregates and sourced geometry; retain 1.0.0 import with honest unavailable states. Input `bale-ml-input-v2` remains a separate version. Keep all four scenarios and natural labels. No FastAPI or production integration.

Revision gates: R0 audit/docs → R1 historical/buyer analytics and deterministic fixtures → R2 trained-model selection → R3 versioned exports/validators → R4 notebook/source handoff and website → R5 end-to-end verification/report. Original phases below describe historical foundations, not authorization to reset or recreate the current repository.

> **Research objective:** Forecast product demand using machine-learning models that analyze geographic sales trends, seasonal events, and user buying behavior, producing appropriate store-level demand insights and customer-facing discovery insights.
>
> **Operational target:** Forecast **recorded completed-sales units** for the next seven calendar days. Do not claim to estimate all unmet market demand without stockout and availability evidence. Customer recommendations are a separate, explainable ranking feature unless independently evaluated as personalized numerical predictions.

## 0. Scope, boundaries, and authority

**Build now:** (1) reusable Python ML package, (2) a root-level `.ipynb` notebook designed primarily for **Google Colab**, (3) deterministic realistic-looking *synthetic* data generator and input contracts, (4) reproducible training/evaluation/forecast/export, (5) a static **Vue 3 + TypeScript + Vite + Tailwind CSS** simulation website with researcher, store-owner, and synthetic-customer perspectives, (6) tests, guides, and a verified Colab → ZIP → website demo.

**Do not build now:** FastAPI services/endpoints, production authentication, Bale Flutter/main-backend integration, Celery workers, a remote database, real payments, production deployment, or browser-side execution of Python models. Future FastAPI design is documentation only.

**The website** reads notebook-generated **result bundles**. It does not train models. Raw CSV/ZIP import is for local dataset inspection, not an ML retraining action. The root notebook remains version-controlled now; local execution can be supported but Google Colab is the primary training runner. The future FastAPI service will reuse `src/bale_ml`, **not run notebook cells**.

**Documentation precedence for current implementation** (highest first):
1. `Prompt.md` (this file) and `AGENTS.md` (entry-point reminder).
2. `docs/01_IMPLEMENTATION_PHASES.md` through `docs/08_FUTURE_FASTAPI.md` (specialized contracts).
3. `docs/reference/BALE_ML_NOTEBOOK_REVISION_SPEC.md` (detailed ML methodology) and `docs/reference/BALE_ML_MONOREPO_MASTER_PLAN.md` (prior architectural plan).
4. Existing legacy `Bale_Backend_Demo_Colab.ipynb` on the original branch, as reference, **not** the final architecture.

If older documents conflict with these instructions, preserve the research intent, follow the current file hierarchy, and document your resolution in the implementation report. Never silently discard working cleaning, reporting, backtesting, or forecasting safeguards from the legacy notebook.

## 1. Historical foundation instructions (superseded by current revision)

1. Inspect `git status`, current branch, remote, and tracked files. **Never destroy uncommitted work.** If dirty, preserve or report blockers before destructive operations.
2. Inspect the existing notebook, tests and example results **before** deleting tracked legacy files. Write `docs/LEGACY_AUDIT.md` summarizing reusable logic and known limitations.
3. Create a new branch, suggested `feat/ml-lab-v2`, from the confirmed base branch. Preserve `.git`, commit history and old branches. Do not force-push or rewrite history.
4. On the new branch only, remove obsolete tracked project content after inspection, keeping/restoring this documentation pack. `git rm -r -- .` is allowed **only** after verifying the branch and which files are tracked; **never** run `git clean -fdx` or delete `.git`.
5. Initialize the monorepo and a comprehensive `.gitignore`; do not commit private records, large generated CSVs, trained binary artifacts or ZIPs except deliberate tiny sanitized fixtures.
6. If permission or repository state makes a destructive action unsafe, continue with non-destructive implementation and report the exact blocker; do not pretend a reset occurred.

Do not assume the default branch is `main`. Preserve the legacy notebook in Git history; optionally copy it to a temporary migration location outside the files being reset.

## 2. Read these files in order before coding

- `docs/00_READ_ME_FIRST.md` — index and completion scope.
- `docs/01_IMPLEMENTATION_PHASES.md` — **phase order, deliverables and exit gates**.
- `docs/02_SYNTHETIC_DATASETS.md` — **four scenario generators**, natural labels and provenance rules.
- `docs/03_DATA_CONTRACTS.md` — input schemas, validation, identity, time and availability.
- `docs/04_ML_ENGINE_AND_NOTEBOOK.md` — clean, feature engineering, train, evaluate, forecast.
- `docs/05_SIMULATION_WEBSITE.md` — route structure, research dashboards, role switcher and visualization UX.
- `docs/06_EXPORT_AND_IMPORT_CONTRACT.md` — exact website bundle boundary and validation.
- `docs/07_TEST_PLAN_AND_DONE.md` — repeatable verification and final acceptance.
- `docs/08_FUTURE_FASTAPI.md` — **design only**; do not implement its server code.
- The two detailed legacy design references under `docs/reference/`.

## 3. Non-negotiable dataset and naming policy

**The contents must look like natural local commerce—not placeholders.** In human-readable geography/store/product/category labels, do **not** prepend/append `Demo`, `Fake`, `Mock`, `Sample`, `Test`, `Synthetic`, numbered placeholder tags, or artificial strings such as `Store-Demo-1` and `Demo-Sanfrancisco`.

Use **real verified geographic names** such as **Panabo City**, **San Francisco**, **Gredu**, **New Pandan**, **Cagangohan**, and **New Visayas**, with stable geographic IDs and verified registry spelling. Use **plausible fictional shop names** such as **Tindahan ni Aling Nena**, **Pandan Family Grocery**, **Gredu Home Essentials**, **Mang Kiko's Hardware**, and **Luna's Bakehouse**. Use natural product descriptions with pack sizes/units and real local currency (PHP). Never invent customer street addresses or personal contact details.

Names may look real, but **provenance must never be hidden**: every input manifest, output manifest, notebook summary, research report and website header must clearly indicate `data_kind: synthetic` and **Synthetic / Simulated Data — Not Actual Store Sales**. Synthetic IDs and filenames may carry technical provenance tags; the restriction applies to display names, not metadata. Never attribute fabricated sales to a named real operating business or suggest real-business participation; a real landmark such as **Gaisano Mall of Panabo** may be used as a verified *location label* only, not as an implied synthetic seller with invented turnover. See `docs/02_SYNTHETIC_DATASETS.md`.

## 4. Architecture and technology

```text
bale_ml/
├── Prompt.md / AGENTS.md / README.md
├── Bale_Product_Demand_Forecasting_v2.ipynb     # PRIMARY Colab runner, root
├── pyproject.toml / requirements-colab.txt
├── src/bale_ml/                               # ONLY Python implementation
│   ├── contracts/ ingestion/ cleaning/ panels/ features/
│   ├── forecasting/ evaluation/ personalization/ exports/
│   └── pipeline.py
├── scripts/generate_synthetic_data.py
├── fixtures/                                 # tiny deterministic inputs
├── tests/                                    # pytest
├── website/                                  # Vue 3/TS/Vite/Tailwind/Pinia/Router
│   ├── src/ / public/ / tests/ / package.json
├── docs/                                     # contracts, guides, reports, references
└── artifacts/                                # GENERATED; .gitignored
```

Use Python, pandas, NumPy, scikit-learn, LightGBM, XGBoost, pytest, Pydantic or equivalent, and matplotlib. For the website use Vue Router, Pinia, Apache ECharts, Leaflet (only when coordinates are verified), Zod, JSZip, Vitest and at least one browser smoke test. Prefer CPU-compatible, version-recorded dependencies. Do not assume availability of a GPU or cloud secrets.

## 5. Mandatory implementation phases and exit gates

Follow `docs/01_IMPLEMENTATION_PHASES.md` literally; summarize each gate in an implementation log. **Build all current-scope phases in sequence.**

| Phase | Main deliverable | Do not move on until… |
|---|---|---|
| 0 | Legacy audit and safe feature branch | Baseline preserved and destructive actions verified |
| 1 | Repository/Python/website foundations | Python import, frontend build, and minimal tests pass |
| 2 | Four deterministic synthetic dataset scenarios | All manifests, IDs, geography and integrity checks pass |
| 3 | Data cleaning, daily panels, feature engineering | Quarantine/coverage/leakage tests pass |
| 4 | Models, walk-forward evaluation, ablation, forecasts | Comparable scored keys, baselines, final holdout checks pass |
| 5 | Readable Colab notebook and two exports | Fresh-session Colab-compatible flow and ZIP validation pass |
| 6 | Static Vue simulation website | Generated ZIP loads and role-specific charts render |
| 7 | End-to-end verification and documentation | ZIP-to-website data parity and regression/smoke tests pass |

If external Colab execution or browser automation is unavailable in the environment, complete all accessible local checks and **explicitly report which Colab/browser checks remain unverified**; never manufacture a passing result.

## 6. ML rules that must be implemented, not merely documented

- Forecast three scopes: `area_category`, `store_category`, `store_product` (stable variant when supported), with **store owners seeing only their store's forecasts in the demo UI**.
- Historical features include sales lags and rolling windows; season/event features include overlapping definitions; geographic features distinguish **store-origin area** from buyer/delivery area; buying-behavior features use **historical aggregates only when supplied**.
- Do not treat missing/partial reporting, closures, or stockouts as true zero sales. Enforce `known_at <= issue_time` to prevent future leakage.
- Fit encoders and preprocessing only on training folds. Time-split by issue date; compare LightGBM, XGBoost, Random Forest, repeat-last-week and matching-weekday baselines on **identical eligible scored rows** for each task.
- Track MAE, RMSE, bias (`predicted - actual`), WAPE with zero-denominator handling, sample counts, group coverage, and baselines. Tune only with validation; leave the final chronological test untouched for reporting.
- Implement ablations A0 (lags/calendar), A1 (+seasons), A2 (+geography), A3 (+behavior if available). Never infer model improvement without measurements.
- Publish results with as-of time, source/provenance, prediction limitations, model and feature versions; reconcile category/product totals or mark independently estimated values.
- Customer-side insights may use transparent **rule-based recommendations** for synthetic customers. Do not misrepresent these as per-customer numerical ML forecasts or report forecast MAE for recommendation relevance.

## 7. Notebook ⇄ website contract

Colab receives one `bale-ml-input-v2` source ZIP or generates one reproducibly. It invokes `src/bale_ml`, trains/evaluates, then exports:

- `research_bundle.zip` — detailed private research records, metrics, audits, figures, model provenance; trusted model artifacts separate or in private subfolder only.
- `website_demo_bundle.zip` — **synthetic-only, sanitized, versioned JSON/CSV/GeoJSON ZIP**. No individual real-user history, raw private transactions or pickle/joblib files.

The Vue website opens a user-selected result ZIP locally (JSZip/File API), verifies its manifest/schema/checksums, and renders researcher / selected store / selected synthetic customer views. Website import/export works without a Python server. A separately labeled raw-source ZIP/CSV inspector shows only dataset structure and basic counts; it **does not train**.

## 8. Website pages and behaviors

Researcher: experiment/run selection; dataset profile and cleaning audit; algorithm leaderboard; per-scope metrics and error plots; feature ablations; season/event analysis; geographic trends; raw-source preview; reports/charts export.

Store owner: simulated store selector; own store's 7-day category and product/variant predictions; historical vs predicted charts; ranked high-demand products; seasonal annotations; stock alert only if inventory facts support it.

Customer: synthetic profile selector; geographic nearby trends; available products; explained personalized recommendations; no real identities.

Persistent top-level notice must identify **Synthetic data**; demo role switching is not authentication/security. Support import errors, missing-data panels, empty states, responsive layout, and accessible labels.

## 9. Required final artifacts and report

Deliver: root notebook, Python package, dataset generator and four documented scenarios, example small sanitized input/output, Vue website, `README.md`, developer instructions, versioned input/export schemas, tests, and `docs/IMPLEMENTATION_REPORT.md`.

The report must include: branch and commit/working-tree status; implemented items by phase; commands actually run with outcomes; dataset fixtures/record counts; selected models and real computed metrics if evaluated; output filenames; privacy/provenance checks; known limitations; exact steps for **Google Colab → exported ZIP → website import → dashboard/export**. State unverified steps truthfully.

**Do not stop with a skeleton, do not fabricate scores or output files, do not add FastAPI, and do not change Bale's production application.**
