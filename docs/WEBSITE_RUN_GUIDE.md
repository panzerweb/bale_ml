# Run the Phase 6 simulation website

**Store Owner revision:** import a v2 notebook result or choose **Open store intelligence example**. Store Overview includes historical date filters and independent product/category seven-day rankings. Seasonal Demand selects an event/year, compares eligible historical occurrences and labels the fixed upcoming horizon. Geographic Sales filters buyer-delivery sales and distinct orders by date/product/category, showing unknown coverage and a verified local polygon map. Original v1 results display unavailable messages for the new reporting. No map tiles/API/training server is required. See [STORE_OWNER_REVISION.md](STORE_OWNER_REVISION.md).

The site reads **computed synthetic results** from Colab. It does not run Python, train models, contact production Bale, or upload selected files. No backend or account credentials are required.

## Start locally

Use Node 20.19+ or 22.12+. From the repository root on Windows PowerShell:

```powershell
cd website
npm.cmd ci
npm.cmd run dev
```

If dependencies are already installed, skip `ci`. Open the local URL printed by Vite (normally `http://127.0.0.1:5173`). `npm.cmd` avoids PowerShell's script-execution policy affecting `npm.ps1`; on macOS/Linux use `npm` instead. Do not change global execution policies to run this project.

For a production build:

```powershell
npm.cmd run build
npm.cmd run preview
```

Serve `website/dist/` with a static HTTP server; hash routes and relative assets need no backend route rewrites. Use HTTPS when hosting remotely. Browser SHA-256 requires HTTPS or localhost. Opening `index.html` through `file://` is unsupported.

## Colab → result ZIP → views

1. Run the existing root notebook with its matching source ZIP; review the generated training/evaluation results. Remote Colab completion remains a separate user verification.
2. Download **website_demo_bundle.zip**. Keep **research_bundle.zip** private. The source package ZIP and input dataset ZIP are not result bundles.
3. Open **Import**, then choose the result ZIP under **Import forecast results**. Or choose **Open computed example** to use the bundled four-tree tiny seasonal verification run.
4. Wait for complete validation. A failure shows an error and preserves the last good run. An identical ZIP import is idempotent. A conflicting archive with the same run ID is rejected; remove the existing run explicitly if replacement is intended.
5. Choose **Research**. Review source/issue/export dates, validation choices, cleaning counts, model/baseline metrics, backtest curves and daily error, feature ablations/seasonal coverage, geographic trends, and overlapping event periods. Validation and final test stay separate. WAPE can be unavailable.
6. Choose **Store owner** and a store by name. The default is the first imported profile. Search or switch stores, then filter category, product/variant, day and publication status. View independent category estimates, variant rankings, date-aligned history/forecasts and explicit refusals. The product filter affects product rows; category estimates remain separate. Context tables are explicitly labeled area observations. No stock alerts are inferred from a catalog listing.
7. Choose **Customer**, then a fictional profile. The first profile is selected by default when supplied. Rankings show only that customer's rule-based recommendations and reasons. Nearby listings/trends use its barangay; unknown stock remains unknown. Runs without customers show an honest empty state.
8. Download filtered CSV/JSON or a chart PNG. Research pages also provide a script-free printable HTML report; open that download and use the browser's Print → Save as PDF. CSV/JSON retains original numbers, nulls, run IDs, synthetic notice, issue date and active filters. Display rounding does not change stored/exported estimates.
9. Import another run to switch active results or select a comparison run in the research overview. Compare populations, periods and scales before interpreting errors. Related synthetic profiles are not independent real-world trials.

The separate **Inspect raw dataset** widget accepts a CSV or canonical `bale-ml-input-v2` source ZIP. It shows columns, record counts and up to five preview records, with fields truncated to 500 characters. Quoted multiline CSV rows count as one record. This is structure inspection, not complete source validation, cleaning or model training. Avoid real private records on shared computers. Clear the preview when finished.

## Limits and interpretation

- Runs and raw previews stay in memory; reload clears them. Up to five runs can be held. Profile selectors are not authentication or a privacy boundary.
- Results accept compressed ZIPs up to 128 MiB, total declared expansion up to 256 MiB, entry size up to 128 MiB and at most 22 documented files (18 for v1). Headers are checked before streaming decompression, which stops if actual expansion exceeds the declared size. Duplicate paths, traversal, binaries, scripts, symlinks, unsupported compression, CRC/hash failures, duplicate JSON keys, malformed values and invalid references are refused.
- Raw inspection is limited to 64 MiB ZIP expansion and 16 MiB per CSV. It is not a replacement for Python validation.
- Recorded sales are not latent unmet demand. Store-origin observations are not citywide population estimates or delivery geography. Unknown observations remain gaps; a zero-denominator percentage/WAPE is unavailable. Independently modeled scopes are not reconciled.
- Event overlaps are calendar facts, not changed predictions or causal uplift. Research timelines retain the last 90 source days; v2 store historical reporting covers the declared source period. Predictions always cover only seven future dates. Sparse supervised seasonal coverage is displayed.
- Buyer-delivery geography uses verified public Panabo polygons with PSGC joins, alongside tables and unknown-area totals. No household points or coordinates are invented. No calibrated confidence intervals or inventory warning system was added.
- The current static JavaScript bundle includes ECharts and triggers Vite's chunk-size advisory (about 953 kB minified / 319 kB gzip). Other browser engines, physical devices and remote hosting remain unverified. Desktop Chromium and 390-pixel mobile viewports were checked locally.

## Repeat checks

```powershell
npm.cmd run test
npm.cmd run build
npm.cmd run test:e2e
```

The Playwright suite starts/stops its own local production-preview server. Install its Chromium browser with `npx.cmd playwright install chromium` only if it is missing. Screenshots, downloaded verification files and traces are generated under ignored `website/test-results/`. The full-notebook browser check uses `artifacts/phase5_verification.json` when available; it explicitly skips when local execution artifacts are absent. Portable computed fixture checks remain active.
