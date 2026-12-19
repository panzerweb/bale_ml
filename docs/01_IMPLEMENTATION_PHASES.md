# Implementation Phases — Build Sequentially, Verify Each Gate

**Current revision:** foundations below already exist. Do not reset or rebuild. Follow R0–R5 in [STORE_OWNER_REVISION.md](STORE_OWNER_REVISION.md), recording new evidence separately.

**Implementation style:** Codex should attempt the entire current-scope project in one coordinated run, but implement **sequential phases**, check working behavior, and log results. A phase is complete only when its concrete acceptance conditions pass. No need for FastAPI or Bale production integration.

## Phase 0 — Source audit, safety, new Git branch

**Actions**
1. Inspect `git status`, remotes, default branch, existing notebooks, packages, tests, datasets, previous runs. Preserve uncommitted edits first.
2. Read the legacy notebook's cleaning, coverage, backtesting, outputs and old synthetic generator; identify migratable logic and fragile assumptions.
3. Record known baseline results *as historical reference*, without relabeling them as new experimental results.
4. Create new branch `feat/ml-lab-v2` or confirm the user-selected alternative; **do not modify/delete other branches**.
5. Remove legacy tracked files on that branch **only after** inspecting the deletion list. Copy new instruction documents and build the new structure. Never delete `.git`, force-push, or use `git clean -fdx`.

**Deliverables:** `docs/LEGACY_AUDIT.md`, confirmed feature branch, fresh tree scaffold.

**Gate:** safe Git state; relevant legacy lessons documented; source/history recoverable.

## Phase 1 — Monorepo foundations

**Actions**
- Root `.ipynb` path reserved: `Bale_Product_Demand_Forecasting_v2.ipynb`.
- Add `pyproject.toml`, optional Colab constraints, proper `src/bale_ml` package, typed config and contract modules, CLI/script entry point and tests.
- Scaffold Vue 3 + TypeScript + Vite + Tailwind CSS + Pinia + Router + ECharts + Zod + JSZip. Add Leaflet only if map input has verified coordinates.
- Add `.gitignore` for `.venv`, `node_modules`, Colab downloads, raw real datasets, artifacts, joblib files, ZIP output and notebook checkpoints. Allow only intentionally sanitized tiny fixtures.
- Expose Python functions as importable modules; notebook becomes readable orchestration + exposition, not a second implementation.

**Gate:** editable Python install imports `bale_ml`; `pytest` smoke passes; `npm install`, `npm run build` pass; no server needed for static website.

## Phase 2 — Deterministic scenario dataset generation

**Actions**
- Implement generator `scripts/generate_synthetic_data.py` with `--profile`, `--seed`, `--start-date`, `--end-date`, `--output`, and `--size` where applicable.
- Support four standard scenarios in `02_SYNTHETIC_DATASETS.md`: ordinary commerce, messy reporting, geographic variation, seasonal/behavioral changes. Dates should align by default so comparisons can be interpreted fairly.
- Produce complete `bale-ml-input-v2` manifest ZIPs, source hashes and quality/provenance report. Keep synthetic output in `artifacts/` and reproducible commands in README.
- Maintain natural labels and plausible distributions; no fabricated sales attributed to a named real business.

**Gate:** deterministic replay with same seed; all FKs and quantities valid in clean scenario; dirty scenario mutations match documented counts; input schema verification passes; synthetic provenance explicit.

## Phase 3 — Data cleaning, observations and features

**Actions**
- Verify ZIP paths/hashes/schema. Parse timestamps to Manila-aware time; support `known_at` as knowledge boundary.
- Quarantine or exclude duplicate/conflicting/voided/cancelled/invalid lines; audit adjustments and attribution.
- Distinguish reporting missing, partial, closed, unavailable/out-of-stock, and complete true-zero days. Construct date-indexed daily panels by area/category, store/category and store/product/variant.
- Implement time-safe lag, rolling and recent-trend features; overlapping seasonal flags; historical geographic aggregate trends; historical behavior aggregate features, falling back cleanly when optional tables absent.
- Create a searchable feature dictionary and example rows in notebook with natural labels.

**Gate:** unit tests covering deduplication, quarantine, alias mapping, true-zero semantics, missing coverage and no-future-leakage all pass.

## Phase 4 — Training, backtesting and forecast publication

**Actions**
- Compute repeat-last-week and four-matching-weekdays baselines, then LightGBM, XGBoost, Random Forest.
- Define 7-day forecast issue/cutoff logic; create expanding/rolling historical validation issue dates and a chronologically **untouched final test**.
- Compare **identical scored keys** within each scope; fit transformations per training fold only; report sample counts, seasonal and regular slices, MAE, RMSE, bias, WAPE and baseline improvement.
- Ablate A0 base → A1 seasons → A2 geography → A3 behavior (only when observed). Do not invent improvements if ineffective.
- Choose models using validation only; generate 7-day store/category, store/product and area/category forecasts; reconcile or disclose independent totals. Withhold unsupported forecasts with reason codes.
- Add optional explainable synthetic-customer recommendations as a separate ranking system.

**Gate:** no time leakage; model comparison uses identical rows and targets; untouched test remains untouched; baseline comparison and refusal cases verified.

## Phase 5 — Notebook and reproducible export

**Actions**
- Build educational notebook chapters in `04_ML_ENGINE_AND_NOTEBOOK.md`; clearly explain ML terms and show intermediate tables/plots.
- Fresh Colab setup: clone/check out designated source revision or upload a source archive, install requirements, select dataset ZIP or generator, run complete pipeline, export ZIPs and inspect report. No private credentials or hard-coded local Windows paths.
- Provide a small CPU-friendly default fixture and optional full scenario; do not require hardware acceleration.
- Produce `research_bundle.zip` (private) and `website_demo_bundle.zip` (sanitized synthetic-only), with checksum verification and export schema version.

**Gate:** local/headless notebook smoke test if possible; Colab compatibility checks; valid ZIPs; no real sensitive data or pickle/joblib in website ZIP. If Colab cannot be executed here, report that check as unverified.

## Phase 6 — Static simulation website

**Actions**
- Implement strict client ZIP import, persistent synthetic notice, run-selection and comparison, raw-source inspector, researcher dashboards, geography/seasonal charts, store-specific category/product forecasts, synthetic customer recommendations.
- Add a role/persona selector rather than fake production logins; use store/customer profiles defined by the imported bundle. Ensure selected store changes all seller charts and labels.
- Distinguish “predicted units” from historical actual units and unavailable results. Do not promise model retraining through browser file upload.
- Export accurate CSV/JSON tables and figures or browser print/PDF reports where supported.

**Gate:** real notebook-generated website ZIP loads; malformed/unsupported ZIP rejected; role and run switch update all dependent data; responsive and no uncaught errors.

## Phase 7 — End-to-end verification and completion report

**Actions**
- Recreate a deterministic scenario, run Python pipeline/notebook, export a website ZIP, import it into the website, compare dashboard numbers against ZIP values, switch demo stores/customers, export a report.
- Run full `pytest`; frontend typecheck, test, build; browser E2E smoke if environment supports it.
- Add `README.md`, usage instructions, environment/versions, contract version, reproducibility steps, known data/ML limitations, fake-account semantics, privacy boundaries and future FastAPI outline.
- Create `docs/IMPLEMENTATION_REPORT.md` listing **commands actually run**, pass/fail results, real source revision, and steps unverified due to environment.

**Gate:** deliverables exist, no FastAPI yet, no made-up metrics, no user-visible labels with demo/mock prefixes, provenance intact, reproducible commands documented.

## Suggested commit checkpoints

`chore: preserve legacy and scaffold ml lab` → `feat: add synthetic input generators` → `feat: add cleaning and leakage-safe feature engineering` → `feat: benchmark and forecast` → `feat: export research and website bundles` → `feat: add simulation dashboards` → `test: verify end-to-end simulation`.

Use commits only if local repository permissions and state allow; do not assert a commit was made unless Git confirms it.
