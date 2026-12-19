# Future FastAPI ML Service — Architecture Only, No Implementation Now

## Why document it now?

The initial project is intentionally **Colab → exported results → Vue simulation website**. Later, the actual Bale backend may delegate machine-learning prediction/forecast retrieval to an independent FastAPI service. The current source structure should make that extension natural without shipping a premature server.

## Guiding principle

**`src/bale_ml` is the single Python source of ML truth.** The notebook imports it for experimentation. A future FastAPI application will import it for approved prediction/inference and read versioned models. It should **never execute the notebook's cells** or rely on the frontend's imported ZIP as the model engine.

## Future service flow (NOT CURRENT)

```text
Bale Flutter/Web (authenticated user)
      ↕
Bale main backend (authorizes customer/store access)
      ↕ authenticated service request
Bale ML FastAPI service (separate deploy)
      ↕
Versioned approved models + schema/feature code + trusted data source
      ↕
Forecast storage / scoring + fresh result API
```

**Important distinction:** Previously trained model binaries are not enough to generate useful new forecasts. The service must also obtain current transactions, inventory/coverage, store/catalog state, configured events, and historical features with the same preprocessing as training.

## Potential service responsibilities later

- Authenticated, authorized read-only forecast endpoints; store ownership checked server-side.
- Load trusted published model versions only; prohibit loading arbitrary user-uploaded pickle/joblib.
- Validate `input_schema_version`, `feature_version`, `model_version`, target units, issue cutoff and available features.
- Generate predictions and cache/store forecasts under `run_id`, issue time and scope; handle missing data and fallbacks.
- Keep training/retraining as separately scheduled jobs/workers rather than blocking requests.
- Audit model source, training data provenance, forecasting failures, drifts and publication approvals.
- Protect customers' real purchase histories, minimize retention, use aggregate-only analysis as appropriate.

## Proposed future folder (do **not** create service now)

```text
api/
├── pyproject.toml
└── app/
    ├── main.py
    ├── api/v1/routers/
    ├── dependencies/auth.py
    ├── services/model_loader.py
    ├── services/forecast_service.py
    ├── schemas/
    └── persistence/
```

Possible *design-only* endpoints:

```text
GET /api/v1/health
GET /api/v1/runs
GET /api/v1/runs/{run_id}/metrics
GET /api/v1/stores/{store_id}/category-forecasts?days=7
GET /api/v1/stores/{store_id}/product-forecasts?days=7
GET /api/v1/areas/{area_id}/trends
GET /api/v1/customers/me/recommendations
```

Do not promise exact endpoints, API contracts, authentication policies or live forecasts until design review and implementation. The first service could simply serve persisted, approved forecasts; live inference is a later decision.

## What to prepare now (documentation or interfaces only)

- Versioned input/export JSON schema and data class contracts, trained model metadata and feature registry.
- One pure Python `predict`/`forecast` orchestration path that receives **validated inputs** rather than Colab globals.
- Portable artifact format and safe trusted load path for Python-only use; do not put binaries in website ZIP.
- `ForecastDataSource` TypeScript interface so `ImportedBundleDataSource` can later be swapped for an authenticated API adapter.
- Stable forecast IDs and scope keys for store/category/product/area.
- Source revision, data cutoff, eligible reporting status and prediction limitation codes in every result.

## When FastAPI development should begin

Only after: (1) notebook results are scientifically evaluated and reproducible, (2) fixed export contracts pass Python/frontend tests, (3) the simulation website demonstrates correct data flow, and (4) a clear plan exists for real incoming transaction/coverage data and authorization. Until then, treat `api/` as a future idea and **do not scaffold a FastAPI app**, endpoint tests, Celery jobs or database migrations.
