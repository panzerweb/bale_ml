# Bale ML Research & Simulation Lab

**Store Owner revision:** v2 exports add historical event/year rankings, full-period store history, buyer-delivery barangay sales with a public-boundary map, and seven-day trained-model forecasts. Original v1 imports and researcher/customer views remain. See [revision contract and commands](docs/STORE_OWNER_REVISION.md); Google-hosted Colab execution remains unverified.

Synthetic / Simulated Data — Not Actual Store Sales. `data_kind: synthetic`.

The operational target is recorded completed-sales units for the next seven calendar days, at area/category, store/category and store/product levels. Missing reporting and stockouts do not prove zero demand. Recommendations are a separate explainable rule-based ranking feature.

## Local development

Use Python 3.11+ and Node 20.19+ or 22.12+ (Node 22 LTS or newer recommended). From the repository root, activate your existing virtual environment or create one, then run:

```powershell
python -m pip install -e ".[dev]"
python -m bale_ml info
python -m pytest -q
cd website
npm ci
npm run test
npm run build
npm run dev
```

On initial dependency setup without a lockfile, use `npm install`; the repository lockfile supports subsequent `npm ci`. The `bale-ml info` installed command is equivalent to `python -m bale_ml info`. It reports installed versions and contract identifiers, not forecasts.

`npm run build` includes TypeScript checks and produces `website/dist/`. `npm run preview` serves that build locally. Hash routing and relative assets support static hosting without API endpoints or route rewrites. A static HTTP server is still required; opening `index.html` directly with `file://` is not a supported workflow. No Python server, credentials or database are needed by the site.

Browser smoke check (after building):

```powershell
npx playwright install chromium
npm run test:e2e
```

## Architecture and current limits

- `src/bale_ml` is the single Python implementation location. Typed experiment settings reject naive issue timestamps, unsupported horizons and invalid scope selections. Issue-time preparation, CPU models/baselines, chronological evaluation, ablations, refusals and separate private/public result ZIP exports are implemented.
- The website uses Vue, TypeScript, Vite, Tailwind, Pinia, Router, ECharts, Zod and JSZip. It validates ZIP headers, streaming expansion, CRC/SHA-256, schemas, identities, dates, values and privacy before activating a run. Research dashboards, store-only forecasts/history, a verified buyer-area polygon map, synthetic customer rankings, separate raw-source inspection and local exports are available.
- `Bale_Product_Demand_Forecasting_v2.ipynb` provides 22 readable chapters, a pinned source upload/bootstrap, CPU installation, generation/input upload, training, diagnostics, forecasts, narrative and validated downloads. The legacy notebook remains unchanged as reference.
- Generated data, archives, private records, environments and model binaries are ignored. Deliberate tiny sanitized CSV/ZIP fixtures are allowed, including the explicitly selected website example. Private research ZIPs remain excluded.

## Generate synthetic inputs

```powershell
python scripts/generate_synthetic_data.py --profile ordinary_commerce --size tiny --seed 42 --output artifacts/inputs/ordinary_commerce_tiny.zip
python scripts/verify_input_bundle.py artifacts/inputs/ordinary_commerce_tiny.zip --generated
```

Profiles: `ordinary_commerce`, `reporting_challenges`, `geographic_patterns`, and `seasonal_behavior`. Use `--size standard` for the common 2024-01-01 through 2026-11-30 multi-year period; tiny mode defaults to 90 days. `--start-date` and `--end-date` override dates. Existing identical output is a replay; `--overwrite` is required to replace differing content. The installed CLI also provides `bale-ml generate` and `bale-ml verify-input`.

All four profiles have generated tiny and standard input ZIPs under ignored `artifacts/inputs/`. They use fictional shops and source-verified place identities without coordinates. The reporting profile includes intentional defects and a separate private test oracle; accepting its input envelope does not clean the rows. See the [dataset generation guide](docs/DATASET_GENERATION_GUIDE.md) for commands, assumptions, checksums, limits and reproducibility details. The tiny text fixture is in `fixtures/input_v2/`.

## Prepare observations and features

```powershell
python scripts/prepare_dataset.py artifacts/inputs/reporting_challenges_tiny.zip --issue-time 2026-11-30T23:59:59+08:00 --output artifacts/prepared/reporting_challenges_tiny
```

The installed equivalent is `bale-ml prepare`. Outputs are private audit, panel and raw-feature CSV/JSON files, not trained forecasts or website ZIPs. Future-known facts are filtered before cleaning; unknown, partial, closed, stockout and inactive observations remain missing rather than zero. See the [data preparation guide](docs/DATA_PREPARATION_GUIDE.md) for API examples, feature definitions, cohort rules and limitations. Rebuild snapshots separately for each historical issue date; do not slice final-cutoff features to simulate earlier knowledge.

## Train and evaluate locally

```powershell
python scripts/generate_synthetic_data.py --profile seasonal_behavior --size tiny --output artifacts/inputs/seasonal_behavior_tiny_forecast_ready.zip
python scripts/train_experiment.py artifacts/inputs/seasonal_behavior_tiny_forecast_ready.zip --issue-time 2026-11-30T23:59:59+08:00 --output artifacts/experiments/seasonal_tiny
```

The installed equivalent is `bale-ml train`. It compares Random Forest, XGBoost, LightGBM and two baselines on identical eligible scored keys, selects the best trained candidate using validation MAE, reports it alongside the fixed baseline on the held-out final week, then refits the frozen trained selection. Stronger baselines remain visible. Unknown or unsupported rows are withheld, not filled with invented zeros. Recommendations remain a separate rule-based ranking.

Use new `*_forecast_ready.zip` filenames to preserve previous inputs. Generator v2.0.2 declares ongoing normal offerings beyond the historical cutoff; original v2.0.1 ZIPs correctly retain explicit expirations and may yield withheld future forecasts. No old source ZIPs are silently extended. See the [training/evaluation guide](docs/TRAINING_AND_EVALUATION_GUIDE.md) for schedule, budgets, metrics, scope/coverage caveats and APIs. Outputs in `artifacts/experiments/` are private CSV/JSON research intermediates, not website result bundles.

## Colab handoff

Upload the notebook **and matching source ZIP**, without relying on GitHub access. Build the pair with `python scripts/build_colab_source.py --update-notebook`; the handoff files are together under `artifacts/colab/`. Open the notebook in Colab, select a CPU Python 3.12+ runtime and Run all. Supply `bale_ml_source.zip` at the source prompt. Default tiny synthetic generation needs no additional upload.

The notebook verifies the entire source SHA-256 before executing source or installing the pinned CPU dependencies. Download `research_bundle.zip` privately and the sanitized synthetic-only `website_demo_bundle.zip` separately. See the [Colab run guide](docs/COLAB_RUN_GUIDE.md) and [export contract guide](docs/EXPORT_BUNDLES.md). Local fresh-kernel execution used existing pinned dependencies; remote installation/execution and download prompts remain unverified. Tiny inputs check execution; multi-year inputs support scoped seasonal experiments. Browser CSV/ZIP inspection never trains models.

## Explore the simulation website

From `website/`, run `npm.cmd run dev` on Windows (`npm run dev` elsewhere), open the printed localhost URL, and choose **Import**. Import the `website_demo_bundle.zip` produced by Colab or choose **Open computed example**. Switch the researcher/store-owner/customer perspective and imported run; use filtered CSV/JSON, chart PNG or printable HTML downloads. Nothing is uploaded externally or persisted across reloads. Store/customer selectors are a public synthetic simulation, not authentication.

The [website run guide](docs/WEBSITE_RUN_GUIDE.md) explains launch/build commands, routes, result versus source import, filters and repeatable tests. Rebuild and upload the revised matching notebook/source pair to generate v2 intelligence outputs. Existing v1 results remain importable with unavailable states for the new reporting.

See [implementation report](docs/IMPLEMENTATION_REPORT.md) for actual verification and [legacy audit](docs/LEGACY_AUDIT.md) for migration findings. Continue incrementally on `feature/intelligence_v2`; preserve existing work. No FastAPI, production Bale integration or real account authentication is in scope.
