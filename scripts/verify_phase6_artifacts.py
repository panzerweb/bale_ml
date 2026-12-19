"""Read back actual browser downloads against source bundles and preserve handoff checks."""
import csv
import hashlib
import io
import json
from pathlib import Path
from bale_ml.exports import validate_website_bundle

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    root = Path(__file__).resolve().parents[1]
    results = root/"website/test-results"
    status = json.loads((results/".last-run.json").read_text())
    assert status["status"] == "passed" and not status["failedTests"]
    fixtures = [root/"fixtures/exports/website_demo_bundle.zip", root/"fixtures/exports/ordinary_commerce_bundle.zip"]
    checked = [validate_website_bundle(p) for p in fixtures]
    assert digest(fixtures[0]) == digest(root/"website/public/examples/website_demo_bundle.zip")
    downloads = list(results.rglob("selected-store.csv"))
    assert len(downloads) == 1
    rows = list(csv.DictReader(io.StringIO(downloads[0].read_text(encoding="utf-8-sig"))))
    public = checked[0]["data"]
    source = {tuple(r[k] for k in ("task_scope", "store_id", "category_id", "product_id", "variant_id", "forecast_date")): r
              for path in ("forecasts/store_categories.json", "forecasts/store_products.json") for r in public[path]}
    for row in rows:
        identity = tuple(row[k] or None for k in ("task_scope", "store_id", "category_id", "product_id", "variant_id", "forecast_date"))
        actual = source[identity]
        value = float(row["predicted_units"]) if row["predicted_units"] else None
        assert value == actual["predicted_units"]
        assert row["run_id"] == checked[0]["manifest"]["run_id"] and row["data_kind"] == "synthetic"
    data = json.loads(downloads[0].with_suffix(".json").read_text(encoding="utf-8"))
    assert len(data["records"]) == len(rows) and all(r["store_id"] == data["filters"]["store_id"] for r in data["records"])
    report = downloads[0].with_name("research-report.html").read_text(encoding="utf-8")
    assert checked[0]["manifest"]["run_id"] in report and "<script" not in report.lower()
    screenshots = list(results.rglob("*.png"))
    assert len(screenshots) == 4
    assert all(p.read_bytes().startswith(b'\x89PNG\r\n\x1a\n') for p in screenshots)
    source_zip = root/"artifacts/colab/bale_ml_source.zip"
    notebook = root/"Bale_Product_Demand_Forecasting_v2.ipynb"
    assert json.loads(notebook.read_text(encoding="utf-8"))["metadata"]["bale_source_sha256"] == digest(source_zip)
    assert digest(source_zip) == "46b9ea1432b467abda4bb5eee0471aaf4b5eeca8e961cb5b5987326dfe054b11"
    assert digest(root/"Bale_Backend_Demo_Colab.ipynb") == "8c9d0d3cdff4bec8a993f23c1ba6825fa3496d38df1c8b60a54c61f50ed7b153"
    phase2 = json.loads((root/"artifacts/phase2_verification.json").read_text())
    assert all(digest(root/r["filename"]) == r["sha256"] for r in phase2["results"])
    evidence = dict(browser_last_run=status, csv_rows_compared=len(rows), json_rows_compared=len(data["records"]),
        selected_store=data["filters"]["store_id"], colab_source_not_repacked=True, original_inputs_and_legacy_preserved=True,
        fixtures=[dict(path=str(p.relative_to(root)), bytes=p.stat().st_size, sha256=digest(p), run_id=c["manifest"]["run_id"]) for p, c in zip(fixtures, checked, strict=True)],
        browser_artifacts=[dict(path=str(p.relative_to(root)), bytes=p.stat().st_size, sha256=digest(p)) for p in [*screenshots, downloads[0], downloads[0].with_suffix(".json"), downloads[0].with_name("research-report.html")]],
        remote_colab="unverified", other_browser_engines="unverified")
    (root/"artifacts/phase6_verification.json").write_text(json.dumps(evidence, indent=2)+"\n")
    print(json.dumps(evidence, indent=2))

if __name__ == "__main__":
    main()
