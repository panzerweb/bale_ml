"""Read back the final notebook/source pair and compare public values to private results."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile
import pandas as pd
from bale_ml.exports import validate_website_bundle, validate_research_bundle
from bale_ml.exports.website import FORECAST_PATHS

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=Path("artifacts/colab/release_kernel_check"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    notebook = root/"Bale_Product_Demand_Forecasting_v2.ipynb"
    source = root/"artifacts/colab/bale_ml_source.zip"
    assert json.loads(notebook.read_text(encoding="utf-8"))["metadata"]["bale_source_sha256"] == digest(source)
    assert notebook.read_bytes() == (source.parent/notebook.name).read_bytes()
    executed = json.loads((args.work/"executed.ipynb").read_text(encoding="utf-8"))
    codes = [c for c in executed["cells"] if c["cell_type"] == "code"]
    assert all(c["execution_count"] is not None and all(o["output_type"] != "error" for o in c["outputs"]) for c in codes)
    websites = list((args.work/"source/artifacts").rglob("website_demo_bundle.zip"))
    assert len(websites) == 1
    website = websites[0]
    research = website.with_name("research_bundle.zip")
    data = validate_website_bundle(website)["data"]
    private_manifest = validate_research_bundle(research)
    with zipfile.ZipFile(research) as z:
        forecasts = pd.read_csv(io.BytesIO(z.read("research_tables/forecasts.csv")), low_memory=False)
        metrics = pd.read_csv(io.BytesIO(z.read("research_tables/metrics.csv")))
        summary = json.loads(z.read("research_tables/experiment_summary.json"))
        figure_names = [n for n in z.namelist() if n.endswith(".png")]
    compared = 0
    for scope, name in FORECAST_PATHS.items():
        actual = forecasts.loc[forecasts.task_scope == scope].to_dict("records")
        for recorded, public in zip(actual, data[name], strict=True):
            assert recorded["forecast_status"] == public["forecast_status"]
            assert str(recorded["forecast_date"]) == public["forecast_date"]
            assert pd.isna(recorded["predicted_units"]) if public["predicted_units"] is None else abs(recorded["predicted_units"]-public["predicted_units"]) < 1e-12
            compared += 1
    for record in data["metric_comparison.json"]:
        rows = metrics.loc[(metrics.task_scope == record["task_scope"]) & (metrics.stage == record["stage"]) & (metrics.method == record["method"]) & (metrics.ablation == record["ablation"])]
        assert len(rows) == 1
        value = rows.iloc[0][record["metric_name"]]
        assert pd.isna(value) if record["value"] is None else abs(value-record["value"]) < 1e-12
    with zipfile.ZipFile(source) as z:
        source_provenance = json.loads(z.read("source_manifest.json"))["provenance"]
    assert summary["provenance"]["package_code_sha256"] == source_provenance["package_code_sha256"]
    assert summary["provenance"]["source_transport"] == "verified_source_archive"
    phase2 = json.loads((root/"artifacts/phase2_verification.json").read_text())
    for result in phase2["results"]:
        assert digest(root/result["filename"]) == result["sha256"]
    assert digest(root/"Bale_Backend_Demo_Colab.ipynb") == "8c9d0d3cdff4bec8a993f23c1ba6825fa3496d38df1c8b60a54c61f50ed7b153"
    report = dict(source_sha256=digest(source), fresh_local_kernel_code_cells=len(codes),
        dependency_installation="skipped_existing_pinned_environment", remote_colab="unverified",
        forecast_rows_compared=compared, metric_records_compared=len(data["metric_comparison.json"]), figures=figure_names,
        published_rows=summary["published_rows"], withheld_rows=summary["withheld_rows"], selected_models=summary["selected_models"],
        legacy_and_phase2_inputs_unchanged=True, website_browser_import="Phase 6, unimplemented",
        files=[dict(path=str(p), bytes=p.stat().st_size, sha256=digest(p)) for p in (notebook, source, research, website)])
    destination = root/"artifacts/phase5_verification.json"
    destination.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
