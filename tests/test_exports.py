"""Computed public fixture, corruption/privacy rejection and source trust boundary."""
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
from datetime import datetime
import runpy
import zipfile

import pytest

from bale_ml.colab_bootstrap import unpack_source
from bale_ml.exports import validate_website_bundle
from bale_ml.exports.archive import ExportValidationError, json_bytes, parse_json, zip_bytes

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT/"fixtures/exports/website_demo_bundle.zip"


@pytest.fixture(scope="module")
def computed(tmp_path_factory):
    from bale_ml.synthetic import GenerationConfig, generate_bundle
    from bale_ml.ingestion.input_bundle import validate_input_bundle
    from bale_ml.contracts import ExperimentConfig
    from bale_ml.pipeline import prepare_data, run_experiment
    from bale_ml.forecasting.schedule import TrainingSettings
    path = tmp_path_factory.mktemp("export_source")/"input.zip"
    generate_bundle(GenerationConfig(profile="seasonal_behavior"), path)
    bundle = validate_input_bundle(path)
    config = ExperimentConfig(issue_time=datetime.fromisoformat("2026-11-30T23:59:59+08:00"))
    return (run_experiment(config, bundle, settings=TrainingSettings(trees=4, threads=1, max_training_origins=3)), bundle, prepare_data(config, bundle))


def test_actual_export_parity_and_private_research(computed, tmp_path):
    from bale_ml.exports import export_bundles, validate_research_bundle
    result, bundle, prepared = computed
    outputs = export_bundles(result, bundle, prepared, tmp_path/"outputs", history_days=7)
    assert validate_research_bundle(outputs.research)["export_visibility"] == "private_research_only"
    data = validate_website_bundle(outputs.website)["data"]
    source = result.forecasts.loc[result.forecasts.task_scope == "store_product"].reset_index(drop=True)
    exported = data["forecasts/store_products.json"]
    for actual, row in zip(source.to_dict("records"), exported, strict=True):
        assert actual["forecast_status"] == row["forecast_status"]
        if row["predicted_units"] is not None:
            assert actual["predicted_units"] == row["predicted_units"]
    with pytest.raises(FileExistsError):
        export_bundles(result, bundle, prepared, tmp_path/"outputs")


@pytest.mark.parametrize("kind", ["real", "mixed"])
def test_non_synthetic_data_can_only_export_private(computed, tmp_path, kind):
    from bale_ml.exports import export_bundles
    result, bundle, prepared = deepcopy(computed)
    for manifest in (result.summary, bundle.manifest, prepared.snapshot.manifest):
        manifest["data_kind"] = kind
    outputs = export_bundles(result, bundle, prepared, tmp_path/kind)
    assert outputs.research.exists() and outputs.website is None
    assert not (tmp_path/kind/"website_demo_bundle.zip").exists()


def test_mismatched_source_is_refused_before_writing(computed, tmp_path):
    from bale_ml.exports import export_bundles
    result, bundle, prepared = deepcopy(computed)
    bundle.manifest["dataset_id"] = "different"
    with pytest.raises(ExportValidationError, match="Mismatched"):
        export_bundles(result, bundle, prepared, tmp_path/"refused")
    assert not (tmp_path/"refused").exists()


def contents():
    with zipfile.ZipFile(FIXTURE) as z:
        return {n: z.read(n) for n in z.namelist()}


def mutate(path, change):
    payloads = contents()
    manifest = json.loads(payloads.pop("manifest.json"))
    if path == "manifest.json":
        change(manifest)
    else:
        value = json.loads(payloads[path])
        change(value)
        payloads[path] = json_bytes(value)
    return zip_bytes(payloads, manifest)


def test_computed_fixture_has_all_scopes_and_comparable_scores():
    checked = validate_website_bundle(FIXTURE)
    data = checked["data"]
    summary = data["experiment_summary.json"]
    forecasts = [r for p, rows in data.items() if p.startswith("forecasts/") for r in rows]
    assert len([r for r in forecasts if r["forecast_status"] == "publishable"]) == summary["published_rows"]
    assert len([r for r in forecasts if r["forecast_status"] == "withheld"]) == summary["withheld_rows"]
    assert {r["task_scope"] for r in forecasts} == {"area_category", "store_category", "store_product"}
    assert {r["method"] for r in data["metric_comparison.json"]} >= {"lightgbm", "xgboost", "random_forest", "repeat_last_week"}
    assert b"transaction_item_id" not in b"".join(contents().values())


@pytest.mark.parametrize("path,change", [
    ("manifest.json", lambda x: x.update(schema_version="2.0.0")),
    ("manifest.json", lambda x: x.update(data_kind="real")),
    ("forecasts/store_products.json", lambda x: x[0].update(store_id="MISSING")),
    ("forecasts/store_products.json", lambda x: x[0].update(horizon_day=99)),
    ("forecasts/store_products.json", lambda x: x[0].update(predicted_units=-1)),
    ("forecasts/store_products.json", lambda x: x[0].update(predicted_units=None, forecast_status="publishable")),
    ("forecasts/store_products.json", lambda x: x[0].update(email="secret@example.org")),
    ("demo/stores.json", lambda x: x[0].update(store_name="<script>alert(1)</script>")),
    ("demo/stores.json", lambda x: x.append(deepcopy(x[0]))),
    ("metric_comparison.json", lambda x: x[0].update(rows=0)),
    ("metric_comparison.json", lambda x: x[0].update(scored_key_sha256="0"*64)),
    ("history/observations.json", lambda x: x[0].update(actual_units=-1)),
])
def test_reject_invalid_records_even_when_checksums_are_recomputed(path, change):
    with pytest.raises(ExportValidationError):
        validate_website_bundle(mutate(path, change))


@pytest.mark.parametrize("extra", ["../escape.json", "models/model.pkl", "script.py", "C:/outside.json"])
def test_reject_extra_unsafe_entries(extra):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, content in contents().items():
            z.writestr(name, content)
        z.writestr(extra, b"{}")
    with pytest.raises(ExportValidationError):
        validate_website_bundle(buffer.getvalue())


def test_corrupt_checksum_missing_file_duplicate_path_bad_json():
    for mode in ("hash", "missing", "duplicate"):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as z:
            for name, content in contents().items():
                if mode == "missing" and name == "demo/stores.json":
                    continue
                z.writestr(name, content+b" " if mode == "hash" and name == "demo/stores.json" else content)
            if mode == "duplicate":
                with pytest.warns(UserWarning):
                    z.writestr("manifest.json", b"{}")
        with pytest.raises(ExportValidationError):
            validate_website_bundle(buffer.getvalue())
    for content in (b'{"a":1,"a":2}', b'{"a":NaN}', b'not json'):
        with pytest.raises(ExportValidationError):
            parse_json(content)


def test_source_archive_pin_membership_unpack_and_preservation(tmp_path):
    build = runpy.run_path(str(ROOT/"scripts/build_colab_source.py"))["build_source"]
    output = tmp_path/"source.zip"
    result = build(ROOT, output)
    content = output.read_bytes()
    assert hashlib.sha256(content).hexdigest() == result["sha256"]
    target = tmp_path/"unpacked"
    unpack_source(content, result["sha256"], target)
    unpack_source(content, result["sha256"], target)
    assert (target/"src/bale_ml/pipeline.py").read_bytes() == (ROOT/"src/bale_ml/pipeline.py").read_bytes()
    with zipfile.ZipFile(output) as z:
        assert not any(n.startswith((".venv/", ".git/", ".codex/", "website/")) or n.endswith(".ipynb") for n in z.namelist())
    with pytest.raises(ValueError):
        unpack_source(content+b"bad", result["sha256"], tmp_path/"bad")
    (target/"src/bale_ml/pipeline.py").write_text("preserve me", encoding="utf-8")
    with pytest.raises(FileExistsError):
        unpack_source(content, result["sha256"], target)
    assert (target/"src/bale_ml/pipeline.py").read_text() == "preserve me"


def test_json_schema_matches_exported_records():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((ROOT/"docs/schemas/website-results-v1.schema.json").read_text())
    checked = validate_website_bundle(FIXTURE)
    jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(checked["manifest"])
    for name, rows in checked["data"].items():
        kind = "forecast" if name.startswith("forecasts/") else "metric" if name == "metric_comparison.json" else None
        if kind:
            validator = jsonschema.Draft202012Validator(schema["$defs"][kind], format_checker=jsonschema.FormatChecker())
            for row in rows:
                validator.validate(row)


@pytest.mark.parametrize("entry", ["../escape.py", "/absolute.py", "C:/escape.py", "src\\escape.py"])
def test_source_even_with_matching_pin_rejects_unsafe_paths(tmp_path, entry):
    payload = b"never execute"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr(entry, payload)
        z.writestr("source_manifest.json", json.dumps(dict(bundle_type="bale_ml_trusted_source", files={entry: hashlib.sha256(payload).hexdigest()})))
    content = buffer.getvalue()
    # Windows zipfile may normalize backslashes; manifest mismatch must still refuse it.
    with pytest.raises(ValueError, match="Unsafe|membership mismatch"):
        unpack_source(content, hashlib.sha256(content).hexdigest(), tmp_path/"source")
    assert not (tmp_path/"source").exists()


def test_decompressed_budget_is_enforced():
    from bale_ml.exports.archive import read_archive
    with pytest.raises(ExportValidationError, match="Decompressed"):
        read_archive(FIXTURE, allowed=lambda name: True, max_total=1)
