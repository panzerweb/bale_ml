# Development workflow

Current work is the incremental Store Owner revision on `feature/intelligence_v2`. Do not repeat old scaffold/reset steps. Follow the R0–R5 gates and exact commands in [STORE_OWNER_REVISION.md](STORE_OWNER_REVISION.md); preserve historical reports and fixtures.

Continue on `revised_ml`, as explicitly selected by the user. Read `Prompt.md` and the ordered specifications before implementation. Keep the legacy notebook unchanged until a verified replacement exists; preserve all unrelated work.

## Foundations

Install the Python package editable with `python -m pip install -e ".[dev]"`. Run `python -m pytest -q` and `python -m bale_ml info` from the root. Do not use test-only `sys.path` modifications to conceal installation failures. Configuration requires an aware issue timestamp; the modeling calendar is Asia/Manila and the horizon is seven days.

In `website`, use `npm ci`, `npm run test` and `npm run build`. The build includes `npm run typecheck`. For browser verification, build first, install Chromium with `npx playwright install chromium`, then run `npm run test:e2e`. The test starts and stops its own preview server on port 4173. Node dependency versions are recorded in the lockfile; Python compatibility ranges and installed versions are available through package metadata and the diagnostic command.

The shell currently renders empty states. Add strict import validation before activating any imported run in Phase 6. Keep forecast result import distinct from raw-data inspection, retain synthetic disclosure on every route, and do not add fabricated chart values. Demo role navigation is not authorization. Install Leaflet only when geographic coordinates have been verified.

## Later phases

Keep generator, ingestion, cleaning, panels, features, forecasting, evaluation, recommendations and export logic under `src/bale_ml`. The notebook orchestrates those modules; do not copy implementations into cells. CLI commands are `info`, `generate`, `verify-input`, `prepare` and `train`. Preparation delegates to `pipeline.prepare_data`; evaluated training delegates to `pipeline.run_experiment`. Private experiment writing is separate from Phase 5 research/website ZIP exports. See `DATA_PREPARATION_GUIDE.md` and `TRAINING_AND_EVALUATION_GUIDE.md` for policies and APIs.

Never engineer earlier fold features by slicing final-cutoff panels: late transactions, coverage, catalogs, offerings, events and behavior must each be filtered at that earlier issuance before deduplication or aggregation. Learned encoders/imputers belong inside the Phase 4 training fold. Historical missing targets and features stay missing; `recorded_units` audit subtotals cannot stand in for complete observations. Treat area cohort IDs and product unit definitions as part of evaluation eligibility. Invalid unlocatable facts can globally refuse numerical targets; do not override that signal to obtain a score.

Selection accepts validation metrics only and is frozen before final-test scoring. Preserve key equality and actual target equality across methods/ablations, along with fit-audit label cutoffs. The deployment refit may use now-known test dates only after selection/test reporting. Do not extend expired source offerings to produce forecasts: use documented source schedules (new synthetic generator v2.0.2 does this explicitly) and retain withheld/null rows for unsupported dates. Candidate failures must fail the run rather than silently dropping a method from the leaderboard.

The agreed Colab source transport is an uploaded source ZIP. Phase 5 must package only required source/configuration, not `.venv`, `.codex`, private data, node modules, generated models or Git internals. Validate paths before extracting uploaded ZIPs. Never run arbitrary uploaded Python or deserialize untrusted model files.

Record actual commands, failures, dataset counts, computed metrics and verification limits in `IMPLEMENTATION_REPORT.md` after each gate. Do not advance to Phase 2 until installation, Python tests, frontend tests and production build pass. No FastAPI or production Bale integration is in current scope.
