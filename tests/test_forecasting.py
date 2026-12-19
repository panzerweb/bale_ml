"""Computed experiments, fold safety, common-key comparisons and refusal policies."""

from copy import deepcopy
from datetime import date, datetime, timedelta
import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from bale_ml.contracts import ExperimentConfig, TaskScope
from bale_ml.evaluation.metrics import compare_predictions, regression_metrics, select_validation
from bale_ml.evaluation.reporting import ablation_deltas, write_experiment
from bale_ml.forecasting.engine import IssueView, _decorate, _future_reason, attach_truth, run_experiment
from bale_ml.forecasting.models import BASELINES, TREE_METHODS, make_model, model_input, predict_nonnegative
from bale_ml.forecasting.schedule import TrainingSettings, issue_schedule
from bale_ml.ingestion.input_bundle import validate_input_bundle
from bale_ml.pipeline import prepare_data
from bale_ml.synthetic import GenerationConfig, generate_bundle


@pytest.fixture(scope="module")
def input_bundle(tmp_path_factory):
    path = tmp_path_factory.mktemp("forecast")/"seasonal.zip"
    generate_bundle(GenerationConfig(profile="seasonal_behavior"), path)
    return validate_input_bundle(path)


@pytest.fixture(scope="module")
def experiment(input_bundle):
    config = ExperimentConfig(issue_time=datetime.fromisoformat("2026-11-30T23:59:59+08:00"))
    return run_experiment(config, input_bundle, settings=TrainingSettings(trees=4, threads=1, max_training_origins=3))


def test_metric_definitions_and_zero_denominator():
    metrics = regression_metrics([1, 3], [2, 1])
    assert metrics["MAE"] == 1.5
    assert metrics["RMSE"] == pytest.approx(np.sqrt(2.5))
    assert metrics["bias"] == -.5
    assert metrics["WAPE"] == 75
    assert regression_metrics([0, 0], [0, 1])["WAPE"] is None
    assert regression_metrics([], [])["MAE"] is None
    with pytest.raises(ValueError):
        regression_metrics([np.nan], [1])


def test_schedule_reserves_final_week_before_selection():
    schedule = issue_schedule(date(2024, 1, 1), date(2026, 11, 30), TrainingSettings())
    assert schedule["test_start"] == date(2026, 11, 24)
    assert schedule["test_end"] == date(2026, 11, 30)
    assert all(d+timedelta(days=7) <= schedule["test_issue"] for d in schedule["validation_issues"])
    assert max(schedule["training_origins"])+timedelta(days=7) <= min(schedule["validation_issues"])
    assert len(schedule["training_origins"]) == 12
    with pytest.raises(ValueError):
        issue_schedule(date(2026, 11, 1), date(2026, 11, 30), TrainingSettings())


@pytest.mark.parametrize("kwargs", [{"trees": 0}, {"threads": -1}, {"validation_folds": 1}, {"max_training_origins": 1}, {"minimum_history_days": 29}])
def test_invalid_training_settings_fail(kwargs):
    with pytest.raises(ValueError):
        TrainingSettings(**kwargs)


def test_weekday_baselines_use_observed_calendar_days_not_row_positions():
    start = date(2026, 1, 1)
    end = start+timedelta(days=27)
    panel = pd.DataFrame([dict(store_id="S", category_id="C", date=start+timedelta(days=n), units=float(n+1),
        cohort_id="S", unit_label="item", observation_status="observed") for n in range(28)])
    features = pd.DataFrame([dict(store_id="S", category_id="C", forecast_date=end+timedelta(days=n),
        cohort_id="S", unit_label="item") for n in range(1, 8)])
    decorated = _decorate(features, panel, "store_category", end)
    assert decorated[BASELINES[0]].tolist() == list(range(22, 29))
    assert decorated[BASELINES[1]].tolist() == [11.5+n for n in range(7)]
    panel = panel.iloc[1:]
    assert pd.isna(_decorate(features, panel, "store_category", end).iloc[0][BASELINES[1]])


def test_comparison_rejects_different_scored_keys_and_selection_rejects_test():
    predictions = pd.DataFrame([dict(task_scope="store_category", stage="validation", method=m, ablation="A0",
        scored_key=key, actual_units=1., predicted_units=1., group_id="S", issue_time="2026-01-01")
        for m, key in (("random_forest", "one"), ("xgboost", "two"))])
    with pytest.raises(ValueError, match="identical scored keys"):
        compare_predictions(predictions)
    with pytest.raises(ValueError, match="validation"):
        select_validation(pd.DataFrame([dict(stage="test")]))


@pytest.mark.parametrize("method", TREE_METHODS)
def test_fold_pipeline_handles_unseen_ids_without_learning_from_prediction_rows(method, input_bundle):
    prepared = prepare_data(ExperimentConfig(issue_time=datetime.fromisoformat("2026-11-01T23:59:59+08:00")), input_bundle)
    features = prepared.features["store_product"]
    train = model_input(features, "store_product", "A3")
    model = make_model(method, "store_product", "A3", seed=42, trees=3, threads=1)
    model.fit(train, np.arange(len(train), dtype=float) % 10)
    medians = model.named_steps["preprocessing"].named_transformers_["numeric"].statistics_.copy()
    encoder = model.named_steps["preprocessing"].named_transformers_["identities"]
    identities = [values.copy() for values in encoder.categories_]
    unknown = features.head(2).copy()
    unknown["store_id"] = "NEVER_TRAINED_ID"
    unknown["sales_lag_1"] = 1000000
    unknown["actual_units"] = 99999999
    prediction = predict_nonnegative(model, unknown, "store_product", "A3")
    assert np.isfinite(prediction).all() and (prediction >= 0).all()
    np.testing.assert_equal(medians, model.named_steps["preprocessing"].named_transformers_["numeric"].statistics_)
    for before, after in zip(identities, encoder.categories_):
        np.testing.assert_equal(before, after)
        assert "NEVER_TRAINED_ID" not in after
    assert "actual_units" not in model_input(unknown, "store_product", "A3")


def test_three_models_baselines_ablations_and_identical_populations_execute(experiment):
    validation = experiment.metrics.loc[experiment.metrics.stage == "validation"]
    assert set(validation.method) == set(TREE_METHODS+BASELINES)
    for scope, rows in validation.groupby("task_scope"):
        assert set(rows.loc[rows.method.isin(TREE_METHODS), "ablation"]) == {"A0", "A1", "A2", "A3"}
        assert rows.scored_key_sha256.nunique() == 1
        assert rows.rows.nunique() == 1 and rows.groups.nunique() == 1
    assert len(ablation_deltas(experiment.metrics)) == 36


def test_fit_audit_labels_precede_issue_and_final_test_never_selects(experiment):
    for row in experiment.fit_audit.itertuples():
        issue = pd.Timestamp(row.issue_time).tz_convert("Asia/Manila").date()
        assert date.fromisoformat(row.maximum_label_date) <= issue
        assert pd.Timestamp(row.maximum_origin).tz_convert("Asia/Manila").date() < issue
        if row.stage in {"validation", "test"}:
            assert date.fromisoformat(row.maximum_label_date) < date(2026, 11, 24)
    assert experiment.summary["test_used_for_selection"] is False
    assert experiment.summary["selected_models"] == select_validation(experiment.metrics.loc[(experiment.metrics.stage == "validation") & experiment.metrics.method.isin(TREE_METHODS)])


def test_final_test_outcome_changes_cannot_change_validation_selection(input_bundle, experiment):
    altered = deepcopy(input_bundle)
    for row in altered.tables["transactions.csv"]:
        if row["transaction_datetime"][:10] >= "2026-11-24":
            row["quantity"] = str(float(row["quantity"])*20)
    changed = run_experiment(ExperimentConfig(issue_time=datetime.fromisoformat("2026-11-30T23:59:59+08:00")), altered,
        settings=TrainingSettings(trees=4, threads=1, max_training_origins=3))
    assert changed.summary["selected_models"] == experiment.summary["selected_models"]
    pd.testing.assert_frame_equal(changed.metrics.loc[changed.metrics.stage == "validation"].reset_index(drop=True),
        experiment.metrics.loc[experiment.metrics.stage == "validation"].reset_index(drop=True))
    assert not changed.test_predictions.actual_units.equals(experiment.test_predictions.actual_units)


def test_publication_null_refusals_and_rule_based_recommendations(experiment):
    forecasts = experiment.forecasts
    published = forecasts.loc[forecasts.forecast_status == "publishable"]
    refused = forecasts.loc[forecasts.forecast_status == "withheld"]
    assert not published.empty and not refused.empty
    assert np.isfinite(published.predicted_units).all() and published.predicted_units.ge(0).all()
    assert refused.predicted_units.isna().all() and refused.refusal_reason.ne("").all()
    assert set(forecasts.horizon_day) == set(range(1, 8))
    assert forecasts.forecast_date.min() == date(2026, 12, 1)
    assert forecasts.forecast_date.max() == date(2026, 12, 7)
    assert set(forecasts.task_scope) == {scope.value for scope in TaskScope}
    assert experiment.recommendations.source.eq("rule_based_synthetic_preferences").all()
    assert not any("MAE" in column for column in experiment.recommendations)
    for _, rows in experiment.recommendations.groupby("customer_id"):
        assert rows["rank"].tolist() == list(range(1, len(rows)+1))


def test_future_offer_expiry_and_known_stockout_refuse_without_fabricated_zero(input_bundle):
    config = ExperimentConfig(issue_time=datetime.fromisoformat("2026-11-30T23:59:59+08:00"))
    prepared = prepare_data(config, input_bundle)
    metadata = {name: prepared.snapshot.tables[name] for name in ("stores.csv", "products.csv", "product_offerings.csv", "inventory_daily.csv")}
    view = IssueView(date(2026, 11, 30), prepared.panels, prepared.features, metadata, prepared.snapshot.audit)
    row = prepared.features["store_product"].iloc[0].to_dict()
    for offering in metadata["product_offerings.csv"]:
        if offering["store_id"] == row["store_id"]:
            offering["effective_until"] = "2026-11-30"
    assert _future_reason(row, "store_product", view) == "future_offering_unavailable"
    metadata["inventory_daily.csv"] = [dict(store_id=row["store_id"], product_id=row["product_id"], variant_id=row["variant_id"],
        date=row["forecast_date"], stock_units=0, availability_status="stockout")]
    assert _future_reason(row, "store_product", view) == "known_future_stockout"


def test_truth_joins_refuse_changed_cohorts_and_unknown_targets():
    request = pd.DataFrame([dict(store_id="S", category_id="C", forecast_date=date(2026, 1, 2), cohort_id="old", unit_label="item")])
    panel = pd.DataFrame([dict(store_id="S", category_id="C", date=date(2026, 1, 2), cohort_id="new", unit_label="item", units=3., observation_status="observed")])
    assert attach_truth(request, panel, "store_category", known_by=date(2026, 1, 2)).empty
    panel["cohort_id"] = "old"
    panel["observation_status"] = "partial_report"
    assert attach_truth(request, panel, "store_category", known_by=date(2026, 1, 2)).empty


def test_private_outputs_are_computed_hashed_and_not_trained_zip(experiment, tmp_path):
    write_experiment(experiment, tmp_path)
    manifest = json.loads((tmp_path/"experiment_manifest.json").read_text())
    assert manifest["bundle_type"] == "bale_ml_private_experiment"
    for name, digest in manifest["files"].items():
        assert hashlib.sha256((tmp_path/name).read_bytes()).hexdigest() == digest
    assert not list(tmp_path.glob("*.zip")) and not list(tmp_path.glob("*.joblib"))


def test_expired_source_catalog_produces_explicit_all_withheld_forecasts(input_bundle):
    expired = deepcopy(input_bundle)
    for row in expired.tables["product_offerings.csv"]:
        row["effective_until"] = "2026-11-30"
    result = run_experiment(ExperimentConfig(issue_time=datetime.fromisoformat("2026-11-30T23:59:59+08:00"), scopes=(TaskScope.STORE_PRODUCT,)),
        expired, settings=TrainingSettings(trees=2, threads=1, max_training_origins=2))
    assert result.summary["published_rows"] == 0
    assert result.forecasts.predicted_units.isna().all()
    assert result.forecasts.forecast_status.eq("withheld").all()
    assert "future_offering_unavailable" in set(result.forecasts.refusal_reason)


def test_rule_based_customer_demo_is_disabled_for_real_sources(input_bundle, experiment):
    from bale_ml.forecasting.engine import _recommendations
    real = deepcopy(input_bundle)
    real.manifest["data_kind"] = "real"
    assert _recommendations(real, None, experiment.forecasts).empty
