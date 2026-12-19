# Phase 0 legacy audit

Audit date: 2026-12-13. Method: static inspection of notebook JSON and source; no notebook cells or serialized models executed.

## Preservation and authority

The user explicitly selected the existing `revised_ml` branch, overriding the instruction to create another branch. Baseline commit: `2feb3fdcef4dc34bcdb35bda7f88a12b633e0a85`. The tracked baseline contains `.gitignore` and `Bale_Backend_Demo_Colab.ipynb`. Instructions and `docs/` were already untracked and must be retained. No reset or deletion is necessary.

Notebook SHA-256: `8c9d0d3cdff4bec8a993f23c1ba6825fa3496d38df1c8b60a54c61f50ed7b153`.

Current contracts take precedence over older references: implement the static website, defer FastAPI, use a reusable package, and reserve final test outcomes for reporting. The user selected notebook plus uploaded source ZIP for Colab, without requiring GitHub access.

## Reusable logic and required review

| Component | Existing behavior found in source | Migration requirement |
|---|---|---|
| Input ZIP | Exact member allowlist, total decompressed-size check, synthetic manifest and SHA-256 verification | Adopt `bale-ml-input-v2`; add contract-level archive limits and schema checks |
| Cleaning | Unicode/whitespace normalization, reviewed aliases, explicit timestamp parsing, positive finite quantities, cancellation exclusion, duplicate removal and conflict quarantine | Preserve safeguards; validate effective catalog/offering mappings and exercise dirty scenarios |
| Time | Event and knowledge timestamps; issuance-aware panel construction | Prove all tables/features respect `known_at`, including late coverage and corrections |
| Coverage | Reporting, participation, operating and availability states; fixed cohorts and eligibility refusals | Preserve unknown observations; review closure handling against current separate-state contract; implement product-level coverage |
| Features | Shifted historical lags, rolling statistics, calendar inputs, area/store/category identities | Move to package; add explicit seasonal, geographic historical and optional behavior families |
| Forecasting | Random Forest, XGBoost, LightGBM, two weekday baselines; recursive seven-day prediction | Keep comparable scored keys and fold-local preprocessing; document recursive error propagation |
| Evaluation | Historical issuance windows, validation ranking, later finalist comparison, metric and refusal exports | Remove final-score-driven fallback selection; select solely on validation and report untouched test once |
| Publication | Eligibility/status handling, independent area/category and store/category models | Add store/product/variant forecasts; disclose independent totals or reconcile explicitly |
| Reporting | Plain-language summaries, diagnostic figures, map/store preview, unit-mix caveats | Preserve readable explanations, natural labels and synthetic disclosure; never infer causal uplift from importance |
| Export | CSV/JSON audits, source hashes, dependency versions, seven-day sequence checks, trusted model reload parity | Split private research ZIP from synthetic-only browser-safe ZIP; update schema and frontend together |

## Limitations and incompatibilities

- The 33-cell notebook combines implementation and orchestration through shared globals. Embedded generators reference synchronization scripts absent from the current tracked tree.
- Its configured first upload expects `Bale_Backend_Demo_Inputs.zip` and `backend-catalog-synthetic-v1`, not the new input contract. That input ZIP is not supplied in the current project file inventory.
- Dependency installation checks missing modules; it does not establish that already-installed versions satisfy declared ranges. Future setup must validate compatibility and record actual versions.
- Current targets are area/category and store/category, not product-level forecasts. Seasonal and behavioral ablations and the four current scenario profiles are not implemented by this legacy workflow.
- `evaluate_scope` can replace a learned winner with a baseline using final-check MAE. Those final scores cannot be described as an independent untouched test after selection.
- Embedded synthetic generation includes a rotating sale floor and legacy technical/display markers. These are assumptions for usability, not evidence of commerce realism. Geographic reference snapshots and any illustrative coordinates require fresh source verification before reuse.
- Current-state status/catalog mappings do not reconstruct all historical corrections. Strict as-of behavior needs tests rather than assumptions.
- `joblib.load` appears in trusted reload paths. Never run it against arbitrary uploaded models. The legacy result ZIP mixes private audit/model content and is unsuitable for website import.
- Existing notebook descriptions and stored outputs are historical material only. No current model scores, training duration, dataset counts, reload parity or Colab success have been reproduced in this audit.

## Migration order

Phase 1 establishes package/frontend foundations and exclusions. Phase 2 implements deterministic linked input scenarios. Phases 3–4 migrate and test cleaning, panels, features and chronological evaluation. Phase 5 provides a new root notebook, matching source ZIP, generated inputs and validated research/website exports. Phases 6–7 verify the static website and value parity. Keep the legacy notebook unchanged until the replacement is reviewable.
