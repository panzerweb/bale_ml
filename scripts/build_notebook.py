"""Author the readable thin Colab runner; pin source afterward with build_colab_source.py."""
import json
from pathlib import Path

cells = []
def md(text):
    cells.append(dict(cell_type="markdown", id=f"chapter-{len(cells)}", metadata={}, source=text.splitlines(keepends=True)))
def code(text, name=None):
    cells.append(dict(cell_type="code", id=name or f"code-{len(cells)}", metadata={}, execution_count=None, outputs=[], source=text.strip().splitlines(keepends=True)))

md("""# 1. Bale: seven-day recorded-sales forecasting
**Synthetic / Simulated Data — Not Actual Store Sales.** Forecast completed-sales units for participating areas, stores and products. Missing reporting and stockouts are not zero demand. These experiments do not establish performance on real businesses.

## 2. Google Colab setup
Choose a CPU runtime with Python 3.12 or newer. Upload this notebook, then Run all and upload the matching `bale_ml_source.zip` when prompted. The pinned SHA-256 verifies the entire reviewed source before any uploaded Python executes. Never substitute unknown code or model binaries. If setup requests a restart, restart the session and Run all again. See `docs/COLAB_RUN_GUIDE.md` in the repository.
""")
code('''
import os, sys, hashlib, io, zipfile, importlib.util, subprocess
from pathlib import Path
EXPECTED_SOURCE_SHA256 = "PLACEHOLDER"
if sys.version_info < (3, 12):
    raise RuntimeError("Select a Python 3.12+ runtime")
source_path = os.environ.get("BALE_SOURCE_ZIP")
if source_path is None:
    from google.colab import files
    uploaded = files.upload()
    if len(uploaded) != 1:
        raise ValueError("Upload only the matching bale_ml_source.zip")
    source_bytes = next(iter(uploaded.values()))
else:
    source_bytes = Path(source_path).read_bytes()
if hashlib.sha256(source_bytes).hexdigest() != EXPECTED_SOURCE_SHA256:
    raise ValueError("Source checksum mismatch: use the ZIP shipped with this notebook")
with zipfile.ZipFile(io.BytesIO(source_bytes)) as z:
    helper_code = z.read("src/bale_ml/colab_bootstrap.py")
trusted = {"__name__": "verified_colab_bootstrap"}
exec(compile(helper_code, "verified_colab_bootstrap.py", "exec"), trusted)
SOURCE_ROOT = Path(os.environ.get("BALE_SOURCE_ROOT", str(Path.cwd()/"bale_source"/EXPECTED_SOURCE_SHA256[:16])))
trusted["unpack_source"](source_bytes, EXPECTED_SOURCE_SHA256, SOURCE_ROOT)
trusted["setup_dependencies"](SOURCE_ROOT, skip_install=os.environ.get("BALE_SKIP_INSTALL") == "1")
sys.path.insert(0, str(SOURCE_ROOT/"src"))
os.environ["MPLCONFIGDIR"] = str(SOURCE_ROOT/"artifacts"/"matplotlib")
import bale_ml
assert Path(bale_ml.__file__).resolve().is_relative_to(SOURCE_ROOT.resolve())
print("Verified source:", EXPECTED_SOURCE_SHA256, "Imported:", bale_ml.__file__)
''', "trusted-source-bootstrap")
md("""## 3. Dataset and experiment configuration
Start with `tiny` for a full CPU smoke experiment. Switch to `standard` for longer history and more stores. Choose any documented profile, or set `INPUT_MODE = 'upload'` for a canonical input ZIP. Uploaded input is parsed as data, never executed. The issue time is explicit and must match your intended source cutoff.
""")
code('''
from datetime import datetime
from bale_ml.synthetic import GenerationConfig, generate_bundle
from bale_ml.ingestion.input_bundle import validate_input_bundle
from bale_ml.contracts import ExperimentConfig
from bale_ml.forecasting.schedule import TrainingSettings, issue_schedule
from bale_ml.pipeline import prepare_data, run_experiment
from IPython.display import display, Markdown, Image
import pandas as pd
INPUT_MODE = "generate"
PROFILE = "seasonal_behavior"
SIZE = "tiny"
SEED = 42
ISSUE_TIME = "2026-11-30T23:59:59+08:00"
WORK = SOURCE_ROOT/"artifacts"/datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
WORK.mkdir(parents=True)
if INPUT_MODE == "generate":
    input_path = WORK/"input.zip"
    generation = generate_bundle(GenerationConfig(profile=PROFILE, size=SIZE, seed=SEED), input_path)
elif INPUT_MODE == "upload":
    from google.colab import files
    inputs = files.upload()
    if len(inputs) != 1:
        raise ValueError("Upload exactly one bale-ml-input-v2 ZIP")
    input_path = WORK/"input.zip"
    input_path.write_bytes(next(iter(inputs.values())))
else:
    raise ValueError("Choose generate or upload")
bundle = validate_input_bundle(input_path)
config = ExperimentConfig(issue_time=datetime.fromisoformat(ISSUE_TIME), seed=SEED)
settings = TrainingSettings(trees=64, threads=2, max_training_origins=12)
''')
md("## 4. Validated input and exploratory statistics\nThe input validator checks manifest hashes, schema, identities and references before preparation.")
code('''display(bundle.manifest)
display(pd.DataFrame([{"table": k, "rows": len(v)} for k, v in bundle.tables.items()]))''')
md("## 5. Cleaning and audit\nOnly completed eligible lines enter recorded-sales targets. As-of filtering precedes duplicate detection. Invalid or inconsistent records remain visible in quarantine; no silent filling of unknown sales.")
code('''prepared = prepare_data(config, bundle)
display(prepared.snapshot.audit)
display(prepared.snapshot.quarantine.head(10))''')
md("## 6. Reporting coverage\nObserved zero is explicit. Partial reporting, closures and stockouts retain separate statuses and missing targets.")
code('''for scope, panel in prepared.panels.items():
    print(scope)
    display(panel.observation_status.value_counts(dropna=False).to_frame("rows"))''')
md("## 7. Daily panels\nThree independently modeled scopes use stable identities and calendar dates. Package/item units cannot be interpreted as kilograms.")
code('''for scope, panel in prepared.panels.items():
    print(scope)
    display(panel.head(5))''')
for n, title, description, marker in [
    (8,"Historical sales","Lags and rolling features use prior observations only; missing targets remain unknown.","sales_"),
    (9,"Seasonal events","Overlapping calendar definitions are known as of issuance. Event flags do not prove a learned response.","is_"),
    (10,"Geographic sales trends","Store-origin geography summarizes participating stores, not citywide population demand or delivery destinations.","area_"),
    (11,"Aggregated buying behavior","Historical aggregate telemetry is used only when supplied. Customer ranking is a separate rule-based task.","views")]:
    md(f"## {n}. Feature Engineering — {title}\n{description}")
    code(f'''for scope, frame in prepared.features.items():
    print(scope)
    columns = [c for c in frame.columns if {marker!r} in c]
    display(frame[columns].head(5))''')
md("## 12. Feature availability and leakage review\nAll source facts must satisfy known_at ≤ issue_time. Encoders and imputation fit within training folds. Final test dates do not choose the algorithm or feature group.")
code('''from bale_ml.features import feature_dictionary
display(feature_dictionary())''')
md("## 13. Baselines\nRepeat last week and the mean of the last four matching weekdays compete on identical eligible scored keys. Neither treats unknown dates as zero.")
md("## 14. Chronological evaluation\nEarlier training origins → validation weeks for selection → untouched final test week → refit the frozen choice for publication. The following dates are computed for this source.")
code('''from datetime import date
display(issue_schedule(date.fromisoformat(bundle.manifest["start_date"]), date.fromisoformat(bundle.manifest["end_date"]), settings))''')
md("## 15. Train LightGBM, XGBoost and Random Forest\nPooled direct-horizon models cover days 1–7. Validation MAE selects the best trained ML candidate and ablation. Baselines remain comparisons even when they are stronger. The untouched final test cannot replace this choice. CPU runtime depends on dataset size.")
code('''result = run_experiment(config, bundle, settings=settings)
display(result.summary["selected_models"])''')
md("## 16. Evaluation\nMAE, RMSE, predicted-minus-actual bias and WAPE are reported with scored counts. WAPE is null for zero actual totals. Worse-than-baseline results remain visible.")
code('''display(result.metrics)
display(result.coverage)
from bale_ml.exports.research import figures
diagnostics = figures(result, prepared)
for name, content in diagnostics.items():
    print(name)
    display(Image(data=content))''')
md("## 17. Feature ablations\nCompare A0 → A1 → A2 → A3 on common rows. A3 is unavailable without telemetry. A difference in synthetic error is not causal evidence.")
code('''from bale_ml.evaluation.reporting import ablation_deltas
display(ablation_deltas(result.metrics))
display(result.summary.get("training_calendar_coverage", {}))''')
md("## 18. Seven-day forecasts and refusals\nWithheld forecasts have null predicted units and a reason. Unsupported groups do not receive invented predictions. Independently estimated scopes need not sum exactly.")
code('''display(result.forecasts.head(14))
display(result.refusals.head(14))
print("Published:", result.summary["published_rows"], "Withheld:", result.summary["withheld_rows"])''')
md("## 19. Geographic, seasonal and store insights\nHistorical seasonal summaries are descriptive. Local campaigns do not become citywide events. Select a store from the input roster to inspect its own forecasts.")
code('''from bale_ml.exports.website import website_payloads
if bundle.manifest["data_kind"] == "synthetic":
    public_tables = website_payloads(result, bundle, prepared, history_days=90)
    display(json.loads(public_tables["insights/geographic_trends.json"]))
    display(json.loads(public_tables["insights/seasonal_trends.json"]))
selected_store = bundle.tables["stores.csv"][0]["store_id"]
display(result.forecasts.loc[result.forecasts.store_id == selected_store].head(21))'''.replace('from bale_ml.exports.website', 'import json\nfrom bale_ml.exports.website'))
md("""### 19A. Historical product and category rankings (SO-01–SO-03)
Choose a store and a historical date range below. These are **accepted recorded completed sales**, not unconstrained demand. A day excluded from training can still contain recorded sales: partial reporting retains a lower bound, and stockouts do not erase actual purchases. Category totals count sellable items/packages, not kilograms or litres.
""")
code('''from bale_ml.insights import store_owner_insights, summarize_history
store_report = store_owner_insights(prepared, result)
HISTORICAL_START = bundle.manifest["start_date"]
HISTORICAL_END = bundle.manifest["end_date"]
own_daily = [r for r in store_report["daily_sales"] if r["store_id"] == selected_store]
historical_rankings = pd.DataFrame(summarize_history(own_daily, HISTORICAL_START, HISTORICAL_END))
for scope in ("store_product", "store_category"):
    display(historical_rankings.loc[historical_rankings.task_scope == scope].head(10))
''')
md("""### 19B. Historical seasonal event and year (SO-01–SO-02)
Select an occurrence from the known calendar. Overlapping Ber Months and Christmas count the same recorded sale in separate analyses; never add those event totals. Growth requires a preceding-year occurrence with comparable length and complete observations in both periods. A short dataset cannot establish recurring annual seasonality.
""")
code('''events = prepared.snapshot.tables["seasonal_events.csv"]
display(pd.DataFrame(events)[["event_id", "event_name", "date_start", "date_end", "geographic_scope"]])
EVENT_ID = next((r["event_id"] for r in store_report["seasonal_sales"] if r["store_id"] == selected_store), None)
selected_season = pd.DataFrame([r for r in store_report["seasonal_sales"] if r["store_id"] == selected_store and r["event_id"] == EVENT_ID])
display(selected_season)
if not selected_season.empty:
    import matplotlib.pyplot as plt
    category_sales = selected_season.loc[selected_season.task_scope == "store_category"]
    if not category_sales.empty:
        category_names = {r["category_id"]: r["category_name"] for r in prepared.snapshot.tables["categories.csv"]}
        ax = category_sales.assign(name=category_sales.category_id.map(category_names)).plot.bar(x="name", y="recorded_units", legend=False)
        ax.set(title="Selected-store historical seasonal recorded sales", ylabel="Sellable item units")
        plt.show()
''')
md("""### 19C. Buyer delivery barangays (SO-04)
Buyer delivery destinations are distinct from the store's location and are not proof of residence. Orders without a reliable known mapping remain unknown. Distinct order counts are calculated independently for all/category/product filters and must not be added across products. The website uses pinned public indicative Panabo polygons, joined by PSGC codes, with attribution.
""")
code('''buyer_sales = pd.DataFrame(store_report["buyer_sales"])
if not buyer_sales.empty:
    own_buyer = buyer_sales.loc[(buyer_sales.store_id == selected_store) & (buyer_sales.task_scope == "all")]
    buyer_summary = own_buyer.groupby("buyer_area_id", dropna=False)[["recorded_units", "completed_orders"]].sum().sort_values("recorded_units", ascending=False)
    display(buyer_summary)
    print("Unknown areas remain a separate group; no residence or location is inferred.")
else:
    print("No accepted completed sales are available for buyer-area analysis.")
''')
md("""### 19D. Seven-day rankings and seasonal forecast context (SO-05–SO-06)
These quantities come from fitted models. Separate product and category rankings require seven publishable dates; a withheld day leaves the total unavailable. Independently estimated category and product forecasts need not reconcile. Calendar membership is shown even if the best trained ablation did not use seasonal variables. Historical event selection never extends the horizon.
""")
code('''display(pd.DataFrame([r for r in store_report["forecast_rankings"] if r["store_id"] == selected_store]))
display(pd.DataFrame([r for r in store_report["forecast_context"] if r["store_id"] == selected_store]))
for scope, choice in result.summary["selected_models"].items():
    baseline = result.summary["best_validation_baselines"][scope]
    if baseline["validation_MAE"] < choice["validation_MAE"]:
        print("BASELINE COMPARISON WARNING:", scope, baseline["method"], "has lower validation MAE than the published trained model.")
''')
md("## 20. Synthetic customer recommendations\nThese are transparent rule-based rankings for fictional profiles. They are not personal numerical ML forecasts; forecast MAE does not measure recommendation relevance.")
code('''display(result.recommendations.head(15))''')
md("## 21. Export and validate\nThe research ZIP is private and may include detailed audits. The website ZIP is synthetic-only and contains allowlisted result records, not raw sales or model binaries. Download both and keep them separate. Website import UI is delivered in Phase 6.")
code('''from bale_ml.exports import export_bundles, validate_research_bundle, validate_website_bundle
exports = export_bundles(result, bundle, prepared, WORK/"exports")
validate_research_bundle(exports.research)
if exports.website:
    validate_website_bundle(exports.website)
for path in (exports.research, exports.website):
    if path:
        print(path.name, path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest())
        try:
            from google.colab import files
        except ImportError:
            print("Local download path:", path)
        else:
            files.download(str(path))
if exports.website_omission_reason:
    print(exports.website_omission_reason)''')
md("## 22. Findings, reproducibility and limitations\nRead the computed narrative below. Save the input ZIP, source digest, run settings and exports together. Tiny results are a functional check, not a real-world accuracy claim. Longer history does not guarantee seasonal target coverage when training origins are sampled. Remote Colab execution must be verified independently of local notebook tests.")
code('''from bale_ml.exports.research import narrative
display(Markdown(narrative(result, prepared)))''')
notebook = dict(cells=cells, metadata=dict(kernelspec=dict(display_name="Python 3", language="python", name="python3"), language_info=dict(name="python", version="3.12")), nbformat=4, nbformat_minor=5)
Path("Bale_Product_Demand_Forecasting_v2.ipynb").write_text(json.dumps(notebook, ensure_ascii=False, indent=1)+"\n", encoding="utf-8")
