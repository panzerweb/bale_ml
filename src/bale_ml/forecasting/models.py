"""CPU candidate pipelines; all learned preprocessing is fitted on a training fold."""

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from bale_ml.features.engineering import FAMILIES

TREE_METHODS = ("random_forest", "xgboost", "lightgbm")
BASELINES = ("repeat_last_week", "mean_last_four_matching_weekdays")


def model_columns(scope: str, ablation: str) -> tuple[list[str], list[str]]:
    if ablation not in {"A0", "A1", "A2", "A3"}:
        raise ValueError("Unknown ablation")
    # Stable scope IDs are base identity inputs; A2 adds historical geographic values.
    categorical = {"area_category": ["area_id", "category_id"],
        "store_category": ["store_id", "category_id"],
        "store_product": ["store_id", "category_id", "product_id", "variant_id"]}[scope]
    numeric = list(FAMILIES["historical"]+FAMILIES["calendar"])
    if ablation >= "A1":
        numeric += list(FAMILIES["seasons"])
    if ablation >= "A2":
        numeric += list(FAMILIES["geography"])
    if ablation >= "A3":
        numeric += list(FAMILIES["behavior"])
    return categorical, numeric


def model_input(rows: pd.DataFrame, scope: str, ablation: str) -> pd.DataFrame:
    categories, numeric = model_columns(scope, ablation)
    result = rows[categories+numeric].copy()
    for column in categories:
        result[column] = result[column].fillna("__unavailable__").astype(str)
    for column in numeric:
        result[column] = pd.to_numeric(result[column], errors="coerce").astype(float)
    if np.isinf(result[numeric].to_numpy()).any():
        raise ValueError("Infinite model features are unsupported")
    return result


def make_model(method: str, scope: str, ablation: str, *, seed: int, trees: int, threads: int) -> Pipeline:
    categorical, numeric = model_columns(scope, ablation)
    preprocessing = ColumnTransformer([
        ("identities", OneHotEncoder(handle_unknown="ignore", sparse_output=False, dtype=np.float32), categorical),
        ("numeric", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True), numeric),
    ], remainder="drop", sparse_threshold=0)
    common = dict(n_estimators=trees, random_state=seed, n_jobs=threads)
    if method == "random_forest":
        estimator = RandomForestRegressor(**common, max_depth=10, min_samples_leaf=2)
    elif method == "xgboost":
        from xgboost import XGBRegressor
        estimator = XGBRegressor(**common, objective="reg:squarederror", tree_method="hist", device="cpu",
            max_depth=5, learning_rate=.08, subsample=1, colsample_bytree=1, verbosity=0)
    elif method == "lightgbm":
        from lightgbm import LGBMRegressor
        estimator = LGBMRegressor(**common, objective="regression", max_depth=5, num_leaves=24,
            learning_rate=.08, deterministic=True, force_col_wise=True, verbosity=-1)
    else:
        raise ValueError("Unknown model method")
    return Pipeline([("preprocessing", preprocessing), ("regressor", estimator)])


def predict_nonnegative(model: Pipeline, rows: pd.DataFrame, scope: str, ablation: str) -> np.ndarray:
    predictions = np.asarray(model.predict(model_input(rows, scope, ablation)), dtype=float)
    if not np.isfinite(predictions).all():
        raise ValueError("Candidate produced non-finite predictions")
    return np.maximum(0, predictions)
