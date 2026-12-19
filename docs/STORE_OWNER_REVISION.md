# Store Owner Demand Intelligence revision

Continue incrementally on `feature/intelligence_v2`. This supersedes historical reset, deletion, rebuild and scaffold instructions. Original phases 0–7 remain historical evidence; preserve unrelated functionality and original fixtures.

## Revision gates

R0 audit/instruction alignment → R1 historical and buyer reporting → R2 trained-model selection → R3 versioned exports/validators → R4 notebook/source handoff and website → R5 end-to-end verification/report. Gates require executed evidence; Google-hosted Colab remains unverified until actually run there.

## Reporting and ML semantics

- SO-01/02: store-specific product/variant and category rankings by event occurrence and year. Overlaps are independent analyses, never additive. Growth requires preceding-year windows of equal duration, complete observations and positive prior sales. Partial periods, unknown reporting, inactive offerings, closures and stockouts prevent complete comparisons.
- SO-03: full-source-period daily recorded subtotals support historical date filters, rankings and trends. The original 90-day nullable observation window remains separate. Accepted sales survive missing/partial reporting and stockouts; these subtotals are not complete demand observations. Zero accepted records on an unknown day does not establish zero demand.
- SO-04: buyer areas come only from visible validated order mappings, never store location or inferred residence. Missing/conflicting/late mappings are unknown. Distinct order counts are computed separately for each daily all/category/product filter; product counts cannot be summed to derive category orders. Transaction lines must share a completion date. No transaction IDs or customer records reach the website.
- SO-05/06: publish the best trained LightGBM/XGBoost/Random Forest candidate/ablation by validation MAE and existing deterministic tie priority. Retain baseline comparisons, and explicitly warn when a baseline has lower error. Freeze selection before final-test evaluation. Publication is days 1–7 only; a withheld day leaves the seven-day total and rank null. Category/product estimates remain independent.
- Calendar context is distinct from model input: only selected A1/A2/A3 uses seasonal features. A0 may win even on Christmas dates; do not claim a seasonal response. Historical event selection never extends the forecast horizon.
- Category and all-store units count sellable items/packages, never combined kilograms, litres, revenue or unconstrained customer demand. Variants retain their unit labels.

## Dataset and export compatibility

Input remains `bale-ml-input-v2`, with no new required columns. Generator v2.1.0 keeps all four scenarios and adds delivery mappings to `geographic_patterns` independently of interaction telemetry. Generate new archives rather than overwriting old ones. Standard history remains 2024-01-01 through 2026-11-30; 90-day tiny runs cannot validate annual seasonality. The new multi-year example uses a tiny catalog for functional checks, not research performance claims.

Website result **2.0.0** adds four required checksum-listed files alongside existing result files:

| File | Meaning |
|---|---|
| `insights/store_history.json` | Source bounds, daily recorded sales, seasonal occurrence summaries, policy and limitations |
| `insights/buyer_sales.json` | Daily store × all/category/product × known/unknown delivery-area quantities and distinct order counts |
| `insights/forecast_context.json` | `daily_context` event IDs/feature-use flags and `rankings` seven-day quantities |
| `geographic/buyer_areas.geojson` | Attributed Panabo polygons, optionally joined to input areas through PSGC |

Daily fields: store/scope/category/product/variant, date, recorded quantity, observation status and unit. Seasonal fields additionally identify event, year, period, expected/available/complete days, completeness, limitations and nullable comparison/growth. Buyer fields include nullable area, positive quantity and positive order count. Ranking fields include published-day count, nullable seven-day total and nullable rank; only complete eligible totals rank. Ties use category/variant IDs.

Python and browser validation enforce dates, FKs, units, unique keys, full daily series, seasonal/daily parity, known-plus-unknown reconciliation, calendar membership, trained selection and ranking/forecast parity, in addition to existing privacy/checksum/archive safeguards. Compact JSON preserves 128 MiB entry and 256 MiB total result budgets. Oversized exports fail; history is never silently truncated. Import retains 1.0.0 support with unavailable states for absent reporting. Private research now includes `store_owner_insights.json` for synthetic, real or mixed input; website export remains synthetic-only. Input, research, source and website versions are independent.

## Public map provenance

Pinned source: https://github.com/faeldon/philippines-json-maps/tree/c723de5be61a2445cb1494d4f8c00ec211a30601 . File `latest/geojson/municities/medres/bgysubmuns-municity-1102315000.0.01.json`, SHA-256 `4deb3dc5c5c613f5dbaf747fab314a6d20c18610db205b8a8caf0a0cc6ad510c`. The verbatim package asset contains 40 Panabo barangays, WGS84 longitude/latitude. Export retains geometry, removes unused properties and attaches area IDs by ten-digit PSGC; no fuzzy label matching or invented coordinates.

Credit NAMRIA and PSA through OCHA COD-AB, underlying boundaries [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/); conversion by faeldon/philippines-json-maps under MIT. Boundaries are indicative, not a legal survey. ECharts renders locally without map tiles. Gray means no mapped observation, not zero demand. Known areas without geometry remain in tables; unknown delivery totals stay separate.

## Reproduction

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/build_intelligence_example.py --output artifacts/new_intelligence_run --fixture fixtures/exports/new_intelligence_bundle.zip
.\.venv\Scripts\python.exe scripts/build_notebook.py
.\.venv\Scripts\python.exe scripts/build_colab_source.py --update-notebook
.\.venv\Scripts\python.exe scripts/check_notebook.py --work artifacts/new_notebook_check
cd website
npm.cmd run typecheck
npm.cmd run test
npm.cmd run build
npm.cmd run test:e2e
```

Use new artifact directories. Notebook sections 19A–19D explain historical, seasonal, buyer and upcoming rankings through reusable package logic. Upload the rebuilt notebook and matching source ZIP from `artifacts/colab` to a fresh CPU Colab session; source now includes pinned geometry. Download private research and synthetic website bundles separately. Only the website ZIP enables forecasts in the static site; source inspection never trains models.
