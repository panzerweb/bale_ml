# Documentation Index — Read After `Prompt.md`

The package, notebook and website already exist. Current work is the incremental [Store Owner revision](STORE_OWNER_REVISION.md); its R0–R5 gates and result v2 contract supersede historical reset/scaffold instructions. Preserve original implementation evidence.

## Reading order and what each file owns

| File | Primary responsibility |
|---|---|
| `../Prompt.md` | Root instruction to Codex; priorities, guardrails, scope and end-to-end task |
| `../AGENTS.md` | Codex entry-point reminder to read `Prompt.md` |
| `01_IMPLEMENTATION_PHASES.md` | Ordered milestones with exact exit gates |
| `02_SYNTHETIC_DATASETS.md` | Dataset generator, four scenarios, realistic naming/provenance requirements |
| `03_DATA_CONTRACTS.md` | Required/optional CSVs, IDs, timestamps, unit semantics |
| `04_ML_ENGINE_AND_NOTEBOOK.md` | Cleaning, features, models, ablation, backtesting and notebook chapters |
| `05_SIMULATION_WEBSITE.md` | Vue site architecture, pages, role-based demo interactions |
| `06_EXPORT_AND_IMPORT_CONTRACT.md` | ZIP manifests, import validation, privacy and schema compatibility |
| `07_TEST_PLAN_AND_DONE.md` | Correctness tests, browser smoke test, research validity checks |
| `08_FUTURE_FASTAPI.md` | Extension seams for a **later** API; no API implementation now |
| `reference/BALE_ML_NOTEBOOK_REVISION_SPEC.md` | Earlier, comprehensive notebook and experimental-method details |
| `reference/BALE_ML_MONOREPO_MASTER_PLAN.md` | Earlier, comprehensive repository and browser architecture |

The source notebook `Bale_Backend_Demo_Colab.ipynb` exists on the original repository branch or may be attached separately. Inspect before replacing; do not regard its existing model rankings as automatically transferable to the new experiments.

## Exactly what the user wants now

**A. Train:** Upload or generate realistic synthetic dataset bundles in Google Colab; clean, feature-engineer, compare LightGBM/XGBoost/Random Forest and simple baselines; forecast category and product units; export results.

**B. Simulate:** Import generated result bundles into a static website; navigate researcher, store-owner and customer demo perspectives; visualize geography, seasons, category/product forecasts, quality metrics, recommendations; export reports locally.

**C. Preserve future path:** Keep one reusable Python ML package and documented model/output contracts so an eventual FastAPI service can load trusted models. Do not create FastAPI now.

## Critical interpretation

The domain objective says “demand,” but transactions measure **recorded sales**. A product may be popular even when reported sales are low due to stockouts; report that limitation. Customer recommendations are separate from numeric per-user sales forecasts. A website's store/user role switch is a **simulation**, not secure real-account access.

## Consistent naming

In end-user visible **data records**, use local, natural labels: e.g., `San Francisco`, `Gredu`, `Pandan Family Grocery`, `Tindahan ni Aling Nena`, `Dried Banana Chips 100 g`. Do not add `Demo-`, `Mock-`, `Store-001` as names. IDs are opaque and may be machine-oriented. **Every dataset and UI must still disclose that the numbers are synthetic.**

## Independent references (not exact copies of real sales)

Panabo government barangay register: https://panabocity.gov.ph/barangays/ ; Philippine Statistics Authority barangay classification: https://psa.gov.ph/classification/psgc/barangays/1102315000 . These sources support natural real location spellings; they do not provide store transaction data.

Google Colab FAQ: https://research.google.com/colaboratory/faq.html ; scikit-learn time series split and leakage guidance: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html ; https://scikit-learn.org/stable/common_pitfalls.html .
