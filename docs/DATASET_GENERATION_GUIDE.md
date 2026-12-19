# Synthetic dataset generation — Phase 2

**Generator v2.1.0:** four profiles and required input schemas remain. `geographic_patterns` now generates partial online delivery-area evidence without customer telemetry; other missing buyer areas remain unknown. Preserve previous archives by choosing new output paths. A small-catalog multi-year example is reproducible through `scripts/build_intelligence_example.py`; see [STORE_OWNER_REVISION.md](STORE_OWNER_REVISION.md).

**Synthetic / Simulated Data — Not Actual Store Sales. `data_kind: synthetic`.**

The generated rows are source inputs, not trained predictions. Their apparent patterns are assumptions for research and code testing, not measured Panabo sales. All shop names are fictional; any resemblance to an operating business is coincidental. Customer profiles contain fictional first names, technical IDs and preference weights, not contact details or household locations.

## Generate and verify

Activate the existing environment and install `python -m pip install -e ".[dev]"` if needed. From the repository root:

```powershell
python scripts/generate_synthetic_data.py --profile ordinary_commerce --size tiny --seed 42 --output artifacts/inputs/ordinary_commerce_tiny.zip
python scripts/generate_synthetic_data.py --profile reporting_challenges --size tiny --seed 42 --output artifacts/inputs/reporting_challenges_tiny.zip
python scripts/generate_synthetic_data.py --profile geographic_patterns --size tiny --seed 42 --output artifacts/inputs/geographic_patterns_tiny.zip
python scripts/generate_synthetic_data.py --profile seasonal_behavior --size tiny --seed 42 --output artifacts/inputs/seasonal_behavior_tiny.zip
python scripts/verify_input_bundle.py artifacts/inputs/ordinary_commerce_tiny.zip --generated
```

Equivalent installed interfaces are `bale-ml generate ...` and `bale-ml verify-input ...`, or `python -m bale_ml ...`. No command trains models yet. `verify-input` checks envelope/hashes/CSV shape; `--generated` additionally checks generated semantic integrity, reviewed geography and exact declared mutation counts. Accepting a dirty source envelope does not mean its rows are clean or safe to include in targets. Phase 3 must quarantine/exclude invalid observations independently.

For a full seasonal research input, change `--size tiny` to `--size standard`, use a distinct output filename, and optionally state `--start-date 2024-01-01 --end-date 2026-11-30` explicitly. All four standard profiles default to those same dates. Tiny defaults to 90 days ending 2026-11-30 (2026-09-02 onward). Tiny inputs cannot validate annual seasonality. Historical end dates after the actual Manila current date are refused; ranges longer than five years are also refused. Extremely short reporting-challenges inputs with fewer than 36 observed lines are refused rather than silently omitting required mutations.

The curated catalog begins on 2020-01-01, so earlier source dates are refused. Unit labels count the sellable variant: a two-piece set is one `set`, a five-kilogram rice bag is one `bag`, and no physical-content conversion is inferred. Synthetic prices are assumptions rather than current quotations.

| Size | Stores | Areas | Catalog products/variants | Offerings per store | Intended use |
|---|---:|---:|---:|---:|---|
| tiny | 4 | 4 | 48 | 8 | Fast correctness and later notebook smoke tests |
| standard | 32 | 10 | 120 | 12 | Multi-year CPU research inputs |
| extended | 80 | 16 | 120 | 12 | Optional scalability; more stores/rows, same product catalog |

There are 12 categories. Every product has one stable sellable variant in this generator version; the contracts support richer variant catalogs. Stores carry two coherent categories, not the entire catalog. Extended mode deliberately expands stores/areas rather than adding more products; specification sizes are illustrative. Actual rows and effective-date exclusions are recorded per run. Seasonal interactions can be numerous, so allow memory/time for standard or extended inputs.

## Four related experiments

| Profile | Source-generating behavior | Optional tables |
|---|---|---|
| `ordinary_commerce` | Poisson sale units with store scale, weekday/month variation, modest trend, active offerings and some Sunday closures | None |
| `reporting_challenges` | Same latent draws; category stockouts, missing reports/rows, partial rows, unknown coverage, delayed coverage; deliberate shuffled raw-row defects | Sparse stockout inventory facts |
| `geographic_patterns` | Same latent draws and catalog; category mix multiplied by store-origin area, retaining store scale, assortments and changing active periods | None; store-origin already belongs to each store |
| `seasonal_behavior` | Configured overlapping events, category-specific uplift/decrease, store campaigns, a persistent beverage shift, one configured event with no uplift | Promotions, interaction signals, buyer areas, fictional customers |

The common latent process is disclosed in every report. Catalog IDs, assortments and store identities match across profiles of equal size/dates. Category quantities count packages/items; rice bags are not converted to kilograms. Category totals can mix sellable units and must disclose that limitation. Prices are PHP, with pack/store variation and known scheduled discounts. Zero sales arise naturally; there is no forced positive-sales floor.

All generated profiles include the strongly recommended `product_offerings.csv`. The general v2 envelope permits its absence for external sources; Phase 3 must then withhold unsupported product-level zeros rather than inventing assortment evidence. The optional-table column above lists scenario-specific additions beyond that common offerings table.

Every clean sale maps to an active offering and catalog unit/category. Coverage covers each store's two categories on every date except intentional missing reports. Dates before store participation, scheduled closures, partial/unknown reports and stockouts remain explicit separate states. Sparse inventory contains only known stockout facts; absence of an inventory row is not an inferred positive stock balance. Clean complete/open/available coverage plus active offerings provides evidence for zero observations, subject to Phase 3's panel policy.

The reporting profile uses 4–20 disjoint selected source rows per mutation kind (depending on observed size): exact duplicate copies, conflicting duplicate copies, cancellations, voids, invalid quantities including zero/negative/nonfinite values, missing product keys, unknown statuses, reviewed aliases, and late transaction timestamps. Duplicate copies increase raw row counts. Every raw row is then shuffled with a separate random stream. Coverage defects and omitted rows have their own counts; do not confuse coverage mutations with row-cleaning counts.

## Seasons, behavior and geography

Calendar rows resolve each year explicitly: Ber Months Sep–Dec, Christmas Shopping December, Valentine's Shopping Feb 1–14, Halloween Oct 31 and Undas Nov 1–2. Definitions overlap and have prior `known_at` times. The next year's definitions are supplied for known-ahead forecasting. Store campaigns have separate scope and known-ahead dates. These are application-defined periods, not declarations of official public holidays. Back-to-school is omitted until verified year-specific dates are configured.

Seasonal multipliers are recorded assumptions, not evidence of causal uplift. Christmas increases snacks/gifts, decreases school supplies, and leaves some categories unchanged. The configured Community Market Day has no uplift. Seasonal telemetry covers only a subset of online sales; event chains may omit a view, and additional browse/cart pairs need not convert. Purchase signals link exactly once to existing sale items and must never add another target quantity. Buyer/delivery area is a separate order table and may differ from store-origin geography.

Area names and ten-digit codes were checked on 2026-12-13 against [PSA's Panabo barangay registry](https://psa.gov.ph/classification/psgc/barangays/1102315000), whose displayed table is labeled 31 July 2025. The [city barangay page](https://panabocity.gov.ph/barangays/) was also consulted; PSA supplies the code/name mapping. A curated subset is shipped in the package, with source URL and check date in each area row. No coordinates, real seller identities or sales statistics were copied. No network requests are required during generation. Maps remain deferred.

## Determinism, timestamps and private oracle

Same seed, normalized configuration, generator code and NumPy/zlib environment reproduce the complete ZIP bytes. Payload order, JSON sorting, CSV line endings and ZIP metadata are fixed. Separate RNG streams keep behavior and corruption from changing the common latent sales draws. Different NumPy or compression implementations can change the archive; the manifest records NumPy and generator code/version, while file digests validate the actual payloads.

The illustrative input manifest's `generated_at_utc` is optional. To reconcile byte-for-byte replay with truthful creation times, this implementation omits wall-clock creation time from canonical dataset bytes. An adjacent `*.receipt.json` records the **actual UTC creation time and ZIP SHA-256**; the manifest declares `wall_clock_provenance: external_generation_receipt`. It does not label a fixed or historical timestamp as the actual generation time. Receipts may differ between replays; dataset ZIPs do not.

Reporting-challenges generation additionally writes `<output_stem>_private_truth/`, containing realized sales before reporting/status mutations and a row-level mutation ledger. These are private **test oracles only**, excluded from the training ZIP and not referenced as features. Only aggregated counts are in `generation_report.json`. Never upload the oracle as training data or publish it as a website bundle. Generated files live under ignored `artifacts/` by default.

Existing identical ZIPs are accepted as deterministic replay. Replacing different content requires `--overwrite`. Source ZIPs remain canonical inputs, not `research_bundle.zip` or `website_demo_bundle.zip`. Full fresh-Colab setup and trained ZIP exports remain Phase 5 work; local evaluated training is now available through Phase 4.

Phase 4 update: local training now exists through the package/CLI and installed-package notebook preview; full Colab setup/exports still require Phase 5. Generator v2.0.2 declares normal offerings until 365 days beyond the observation end, keeping intentional early discontinuations. This is known future catalog metadata, not future actual sales. Original v2.0.1 inputs are preserved and remain valid historical inputs, but their ordinary offering end dates explicitly prohibit continuation forecasts. Generate a new `*_forecast_ready.zip` rather than silently changing an existing input. See [training/evaluation](TRAINING_AND_EVALUATION_GUIDE.md).

## Validation boundary

The reader never extracts archive paths or loads Python/model code. It allows only known flat CSV/JSON entries, rejects duplicate/path-traversal/binary/encrypted/symlink entries, checks exact manifest membership and SHA-256, rejects malformed CSV/JSON and unsupported input versions, and enforces 128 MiB compressed / 512 MiB total uncompressed / 256 MiB per entry / 2 MiB JSON limits. Up to 15 known entries are allowed. Breaking input changes require a new version and explicit migration; the current reader accepts exactly `bale-ml-input-v2`.

The machine-readable manifest shape is [input-manifest-v2.schema.json](schemas/input-manifest-v2.schema.json). Typed table headers and Python validation implement the current contract; no claim is made that a general JSON Schema validator was run. The checked-in text fixture is intentionally only three days and cannot support evaluated modeling.
