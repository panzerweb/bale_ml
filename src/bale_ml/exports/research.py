"""Private research archive and diagnostic figures; never load a model binary."""

from datetime import datetime, timezone
import io
from pathlib import Path

import pandas as pd

from bale_ml.evaluation.reporting import ablation_deltas, write_experiment
from bale_ml.features import feature_dictionary
from bale_ml.pipeline import write_preparation
from .archive import json_bytes, records, read_archive, require, verify_manifest, zip_bytes


def narrative(result, prepared):
    summary = result.summary
    lines = [f"# Bale research run {summary['run_id']}", "", summary["notice"], "",
        f"Dataset: {summary['dataset_id']}; issue: {summary['forecast_issue_time']}; target: {summary['forecast_target']}.",
        "Recorded sellable packages/items are counted, not latent unmet demand or physical mass.", "",
        "## Usable data", f"Accepted completed lines: {len(prepared.snapshot.transactions)}. Quarantined records: {len(prepared.snapshot.quarantine)}.",
        f"Published daily forecasts: {summary['published_rows']}; withheld: {summary['withheld_rows']}.", "",
        "## Validation choice and held-out results"]
    for scope, choice in summary["selected_models"].items():
        lines += [f"- {scope}: {choice['method']} / {choice['ablation']}; validation MAE {choice['validation_MAE']:.6f}."]
        baseline = summary["best_validation_baselines"][scope]
        if baseline["validation_MAE"] < choice["validation_MAE"]:
            lines += [f"  - WARNING: {baseline['method']} has lower validation MAE ({baseline['validation_MAE']:.6f}). Publication is restricted to trained models by policy; this is not evidence of improvement over the baseline."]
        rows = result.metrics.loc[(result.metrics.task_scope == scope) & (result.metrics.stage == "test")]
        for row in rows.itertuples():
            wape = "not applicable (zero denominator)" if pd.isna(row.WAPE) else f"{row.WAPE:.4f}%"
            lines += [f"  - Held-out {row.method}/{row.ablation}: MAE {row.MAE:.6f}, RMSE {row.RMSE:.6f}, bias {row.bias:.6f}, WAPE {wape}; {row.rows} rows."]
    lines += ["", "The final test did not select or replace the model. Future publication refits the frozen validation choice.",
        "", "## Reproducibility", f"Settings: {summary['settings']}", f"Seed: {summary.get('random_seed', 'not present in older recorded result metadata')}",
        f"Source provenance: {summary.get('provenance')}", f"Dependencies: {summary.get('dependency_versions')}",
        "", "## Interpretation and limits", *[f"- {line}" for line in summary["limitations"]],
        "- Training origins are sampled; the amount of source history is not the number of supervised target examples.",
        "- A configured future Christmas flag does not prove a learned holiday response. Check positive seasonal training rows.",
        "- Website results are synthetic-only and sanitized. This research ZIP is private and may contain raw audit records."]
    return "\n".join(lines)+"\n"


def figures(result, prepared):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    payloads = {}
    source_label = "Synthetic data" if result.summary["data_kind"] == "synthetic" else "Private research data"
    def save(name, fig):
        buffer = io.BytesIO()
        fig.tight_layout()
        fig.savefig(buffer, format="png", dpi=120)
        payloads[name] = buffer.getvalue()
        plt.close(fig)
    scopes = list(result.summary["selected_models"])
    fig, axes = plt.subplots(1, len(scopes), figsize=(5*len(scopes), 4), squeeze=False)
    for axis, scope in zip(axes[0], scopes):
        rows = result.metrics.loc[(result.metrics.task_scope == scope) & (result.metrics.stage == "validation")].sort_values("MAE").drop_duplicates("method")
        axis.barh(rows.method+" / "+rows.ablation, rows.MAE, color="#32634b")
        axis.set(title=scope, xlabel="Validation MAE (same eligible daily keys)")
    fig.suptitle(f"{source_label} — measured validation comparison", y=1.05)
    save("figures/validation_comparison.png", fig)
    fig, axes = plt.subplots(1, len(scopes), figsize=(5*len(scopes), 4), squeeze=False)
    for axis, scope in zip(axes[0], scopes):
        choice = result.summary["selected_models"][scope]
        subset = result.test_predictions.loc[(result.test_predictions.task_scope == scope) & (result.test_predictions.method == choice["method"]) & (result.test_predictions.ablation == choice["ablation"])]
        axis.hist(subset.predicted_units-subset.actual_units, bins=20, color="#32634b")
        axis.axvline(0, color="black", linewidth=1)
        axis.set(title=scope, xlabel="Held-out predicted − actual units", ylabel="Scored rows")
    save("figures/test_residuals.png", fig)
    deltas = ablation_deltas(result.metrics)
    fig, axes = plt.subplots(1, len(scopes), figsize=(5*len(scopes), 4), squeeze=False)
    for axis, scope in zip(axes[0], scopes):
        for method, rows in deltas.loc[deltas.task_scope == scope].groupby("method"):
            axis.plot(rows.ablation, rows.MAE, marker="o", label=method)
        axis.set(title=scope, ylabel="Validation MAE", xlabel="Feature group (same scored keys)")
        axis.legend(fontsize=8)
    save("figures/ablations.png", fig)
    selected = result.forecasts.loc[(result.forecasts.task_scope == "store_product") & (result.forecasts.forecast_status == "publishable")]
    if not selected.empty:
        first = selected.iloc[0]
        subset = selected.loc[(selected.store_id == first.store_id) & (selected.product_id == first.product_id) & (selected.variant_id == first.variant_id)]
        history = prepared.panels["store_product"]
        history = history.loc[(history.store_id == first.store_id) & (history.product_id == first.product_id) & (history.variant_id == first.variant_id)].tail(28)
        fig, axis = plt.subplots(figsize=(10, 4))
        axis.plot(history.date, history.units, label="Historical recorded units (gaps = unknown)")
        axis.plot(subset.forecast_date, subset.predicted_units, "o--", label="Seven-day predictions")
        axis.set(title=f"{source_label}: {first.store_name} / {first.product_name}", ylabel=first.unit_label)
        axis.legend(fontsize=8)
        fig.autofmt_xdate()
        save("figures/store_product_forecast.png", fig)
    area_panel = prepared.panels.get("area_category")
    if area_panel is not None and not area_panel.empty:
        category = area_panel.category_id.iloc[0]
        category_name = next((r["category_name"] for r in prepared.snapshot.tables["categories.csv"] if r["category_id"] == category), category)
        area_names = {r["area_id"]: r["barangay"] for r in prepared.snapshot.tables["areas.csv"]}
        selected_area = area_panel.loc[area_panel.category_id == category]
        fig, axis = plt.subplots(figsize=(10, 4))
        for area, frame in selected_area.groupby("area_id", observed=True):
            frame = frame.sort_values("date").tail(28)
            axis.plot(frame.date, frame.units, label=area_names.get(area, str(area)))
        axis.set(title=f"Participating areas: {category_name}", ylabel="Recorded item/package units (gaps = unknown)")
        axis.legend(fontsize=8)
        fig.autofmt_xdate()
        save("figures/geographic_history.png", fig)
        from .website import _seasons
        seasons = [r for r in _seasons(prepared, result)["historical_sales"] if r["category_id"] == category and r["mean_units"] is not None]
        if seasons:
            fig, axis = plt.subplots(figsize=(10, 4))
            axis.bar([r["event_type"].replace("_", " ").title() for r in seasons], [r["mean_units"] for r in seasons])
            axis.set(title=f"Descriptive overlapping periods: {category_name}", ylabel="Mean observed area/day item units")
            axis.tick_params(axis="x", rotation=25)
            save("figures/seasonal_history.png", fig)
    return payloads


def make_research_bundle(result, prepared, *, output_dir, overwrite=False):
    root = Path(output_dir)
    # Reuse actual private writers rather than constructing an alternate evaluation.
    write_experiment(result, root/"research_tables", overwrite=overwrite)
    write_preparation(prepared, root/"preparation", overwrite=overwrite)
    payloads = {}
    for folder in (root/"research_tables", root/"preparation"):
        for path in sorted(folder.iterdir()):
            if path.is_file() and path.suffix in {".json", ".csv"}:
                payloads[f"{folder.name}/{path.name}"] = path.read_bytes()
    payloads["report.md"] = narrative(result, prepared).encode("utf-8")
    payloads["feature_dictionary.json"] = json_bytes(feature_dictionary())
    from bale_ml.insights import store_owner_insights
    payloads["store_owner_insights.json"] = json_bytes(store_owner_insights(prepared, result))
    payloads.update(figures(result, prepared))
    manifest = dict(bundle_type="bale_ml_research_results", schema_version="1.0.0", data_kind=result.summary["data_kind"],
        notice=result.summary["notice"], export_visibility="private_research_only", run_id=result.summary["run_id"],
        dataset_id=result.summary["dataset_id"], generated_at_utc=datetime.now(timezone.utc).isoformat(),
        model_artifacts="omitted_no_model_deserialization_or_browser_binaries", feature_version=result.summary["feature_version"])
    content = zip_bytes(payloads, manifest)
    validate_research_bundle(content)
    return content


def validate_research_bundle(source):
    paths = {"manifest.json", "report.md", "feature_dictionary.json", "store_owner_insights.json", "figures/validation_comparison.png", "figures/test_residuals.png", "figures/ablations.png", "figures/store_product_forecast.png", "figures/geographic_history.png", "figures/seasonal_history.png"}
    experiment = {"metrics", "validation_predictions", "test_predictions", "forecasts", "refusals", "fit_audit", "coverage", "recommendations", "ablations", "horizon_metrics", "seasonal_metrics"}
    preparation = {"accepted_transactions", "quarantine_private", "duplicates_private", "excluded_status_private", *[f"{prefix}_{scope}" for prefix in ("panel", "features") for scope in ("area_category", "store_category", "store_product")]}
    paths |= {f"research_tables/{name}.csv" for name in experiment} | {f"preparation/{name}.csv" for name in preparation}
    paths |= {"research_tables/experiment_summary.json", "research_tables/experiment_manifest.json", "preparation/preparation_manifest.json", "preparation/preparation_summary.json", "preparation/feature_dictionary.json"}
    payloads = read_archive(source, allowed=lambda name: name in paths)
    manifest = verify_manifest(payloads, "bale_ml_research_results")
    require(manifest.get("export_visibility") == "private_research_only" and manifest.get("data_kind") in {"synthetic", "real", "mixed"}, "Research provenance/visibility mismatch")
    require({"report.md", "feature_dictionary.json", "research_tables/metrics.csv", "research_tables/experiment_summary.json", "preparation/preparation_summary.json"} <= set(payloads), "Incomplete research archive")
    for name, content in payloads.items():
        if name.endswith(".png"):
            require(content.startswith(b'\x89PNG\r\n\x1a\n'), "Invalid figure encoding")
    return manifest
