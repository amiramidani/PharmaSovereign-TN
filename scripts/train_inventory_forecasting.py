"""
PharmaSovereign-TN - Week 2.
Next-day pharmaceutical demand forecasting.
"""

from pathlib import Path
import sys
import json

import joblib
import numpy as np
import pandas as pd
import sklearn

from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
)


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "backend"))

from tunisovereign_core.pharma_inventory_features import (
    FEATURE_COLUMNS,
    build_inventory_features,
)


REPORTS = ROOT / "reports"
ARTIFACTS = ROOT / "artifacts"

REPORTS.mkdir(exist_ok=True)
ARTIFACTS.mkdir(exist_ok=True)


df = pd.read_csv(
    ROOT / "data" / "pharma_inventory.csv",
    dtype={
        "gtin": str,
        "pharmacy_node_id": str,
    },
    parse_dates=["date"],
)

# Exclude final test data before feature generation.

df = df[
    df["split"].isin(["train", "validation"])
].copy()

features = build_inventory_features(df)

train = features[
    features["split"] == "train"
].copy()

val = features[
    features["split"] == "validation"
].copy()

assert len(train) == 72450
assert len(val) == 16350

assert train["date"].max() < val["date"].min()

X_train = train[FEATURE_COLUMNS]
y_train = train["target_demand"]

X_val = val[FEATURE_COLUMNS]
y_val = val["target_demand"]


print("===== INVENTORY FORECASTING =====")
print("Training observations:", len(train))
print("Validation observations:", len(val))
print("Number of features:", len(FEATURE_COLUMNS))


results = []
predictions = {}


def evaluate(method, prediction):

    prediction = np.maximum(
        np.asarray(prediction, dtype=float),
        0,
    )

    assert prediction.shape == (len(val),)
    assert np.isfinite(prediction).all()

    mae = mean_absolute_error(
        y_val, prediction
    )

    rmse = np.sqrt(
        mean_squared_error(
            y_val, prediction
        )
    )

    denominator = np.abs(y_val).sum()

    wape = (
        100
        * np.abs(y_val - prediction).sum()
        / denominator
    )

    row = {
        "method": method,
        "mae": float(mae),
        "rmse": float(rmse),
        "wape_pct": float(wape),
    }

    results.append(row)
    predictions[method] = prediction

    print(
        f"{method}: "
        f"MAE={mae:.4f} | "
        f"RMSE={rmse:.4f} | "
        f"WAPE={wape:.2f}%"
    )


# 1. Statistical baselines

evaluate(
    "Persistence",
    val["demand_lag_1"],
)

evaluate(
    "MovingAverage7",
    val["demand_mean_7"],
)

evaluate(
    "MovingAverage28",
    val["demand_mean_28"],
)


# 2. Machine learning configurations

models = {}

configurations = [
    (15, 0.05, 150),
    (31, 0.05, 200),
    (31, 0.10, 150),
    (63, 0.05, 200),
]

for leaves, rate, iterations in configurations:

    name = (
        f"HGB_leaves{leaves}"
        f"_lr{rate}_iter{iterations}"
    )

    model = HistGradientBoostingRegressor(
        max_leaf_nodes=leaves,
        learning_rate=rate,
        max_iter=iterations,
        min_samples_leaf=30,
        l2_regularization=1.0,
        early_stopping=False,
        random_state=42,
    )

    model.fit(X_train, y_train)

    evaluate(
        name,
        model.predict(X_val),
    )

    models[name] = model


# 3. Model selection using validation MAE

ranking = pd.DataFrame(results).sort_values(
    ["mae", "rmse", "method"]
).reset_index(drop=True)

best = ranking.iloc[0].to_dict()

best_method = best["method"]

best_ml = ranking[
    ranking["method"].str.startswith("HGB_")
].iloc[0].to_dict()

best_ml_method = best_ml["method"]

artifact = {
    "selected_method": best_method,
    "model": models.get(best_method),
    "best_ml_method": best_ml_method,
    "best_ml_model": models[best_ml_method],
    "features": FEATURE_COLUMNS,
    "horizon_days": 1,
    "selection_metric": "MAE",
    "sklearn_version": sklearn.__version__,
    "random_state": 42,
}

path = ARTIFACTS / "pharma_demand_forecast.joblib"

joblib.dump(artifact, path)


# 4. Verify saved model

loaded = joblib.load(path)

baseline_columns = {
    "Persistence": "demand_lag_1",
    "MovingAverage7": "demand_mean_7",
    "MovingAverage28": "demand_mean_28",
}

if loaded["model"] is not None:

    restored = loaded["model"].predict(X_val)

else:

    restored = val[
        baseline_columns[best_method]
    ].to_numpy()

np.testing.assert_allclose(
    np.maximum(restored, 0),
    predictions[best_method],
)


# 5. Export validation reports

ranking.to_csv(
    REPORTS / "inventory_forecast_comparison.csv",
    index=False,
)

output = val[[
    "date",
    "pharmacy_node_id",
    "gtin",
    "target_demand",
]].copy()

output["predicted_demand"] = (
    predictions[best_method]
)

output["absolute_error"] = np.abs(
    output["target_demand"]
    - output["predicted_demand"]
)

output.to_csv(
    REPORTS / "inventory_forecast_predictions.csv",
    index=False,
)

summary = {
    "evaluation_split": "validation",
    "training_rows": len(train),
    "validation_rows": len(val),
    "configurations_tested": len(results),
    "best_overall": best,
    "best_machine_learning": best_ml,
    "forecast_horizon_hours": 24,
}

with open(
    REPORTS / "inventory_forecast_validation.json",
    "w",
) as f:

    json.dump(
        summary,
        f,
        indent=4,
        allow_nan=False,
    )


print("\n===== MODEL COMPARISON =====")
print(ranking.to_string(index=False))

print("\n===== BEST CONFIGURATION =====")
print(json.dumps(best, indent=4))

print("\n[PASS] Seven configurations evaluated")
print("[PASS] Chronological validation")
print("[PASS] Model saved successfully")
print("[PASS] Reloaded predictions verified")
print("[PASS] Final test excluded from training and selection")
print("===== INVENTORY FORECASTING SUCCESS =====")
