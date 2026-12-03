"""
PharmaSovereign-TN - Week 2.
Causal shortage evaluation without future deliveries.
"""

from pathlib import Path
import sys
import json

import joblib
import numpy as np
import pandas as pd
import sklearn

from sklearn.metrics import (
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    mean_absolute_error,
    mean_squared_error,
)

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "backend"))

from tunisovereign_core.pharma_inventory_features import (
    FEATURE_COLUMNS,
    GROUP_KEYS,
    build_inventory_features,
)

from tunisovereign_core.pharma_shortage import (
    predict_shortage,
)


df = pd.read_csv(
    ROOT / "data" / "pharma_inventory.csv",
    dtype={
        "gtin": str,
        "pharmacy_node_id": str,
    },
    parse_dates=["date"],
)

# Final evaluation with frozen model parameters.

df = df[
    df["split"].isin(["train", "validation", "test"])
].copy()

df = df.sort_values(
    GROUP_KEYS + ["date"]
).reset_index(drop=True)

# Closing stock of yesterday is known before
# forecasting today's demand.

df["available_stock"] = (
    df.groupby(GROUP_KEYS)["closing_stock"]
    .shift(1)
)

features = build_inventory_features(df)

val = features[
    features["split"] == "test"
].copy()

assert len(val) == 16500
assert (val["split"] == "test").all()

assert val["available_stock"].notna().all()

np.testing.assert_allclose(
    val["available_stock"],
    val["opening_stock"],
)

artifact = joblib.load(
    ROOT / "artifacts"
    / "pharma_demand_forecast.joblib"
)

assert artifact["features"] == FEATURE_COLUMNS
assert artifact["sklearn_version"] == sklearn.__version__
assert artifact["horizon_days"] == 1


assert artifact["selected_method"] == (
    "HGB_leaves31_lr0.05_iter200"
)

assert artifact["selection_metric"] == "MAE"
assert artifact["random_state"] == 42

model = artifact["model"]

assert model is not None

# Independent demand forecasting evaluation.

demand_prediction = np.maximum(
    model.predict(val[FEATURE_COLUMNS]),
    0,
)

demand_actual = val["target_demand"].to_numpy()

demand_metrics = {
    "mae": float(
        mean_absolute_error(
            demand_actual,
            demand_prediction,
        )
    ),
    "rmse": float(
        np.sqrt(
            mean_squared_error(
                demand_actual,
                demand_prediction,
            )
        )
    ),
    "wape_pct": float(
        100 * np.abs(
            demand_actual - demand_prediction
        ).sum() / demand_actual.sum()
    ),
}

print("===== FINAL DEMAND FORECAST =====")
print(json.dumps(demand_metrics, indent=4))


if model is not None:

    selected_prediction = np.maximum(
        model.predict(val[FEATURE_COLUMNS]),
        0,
    )

else:

    baseline_columns = {
        "Persistence": "demand_lag_1",
        "MovingAverage7": "demand_mean_7",
        "MovingAverage28": "demand_mean_28",
    }

    selected_prediction = val[
        baseline_columns[
            artifact["selected_method"]
        ]
    ].to_numpy()


stock = val["available_stock"].to_numpy()

actual_demand = val["target_demand"].to_numpy()

# Reference scenario: no new deliveries.
# Actual future receipts must not enter predictions.

actual_deficit = np.maximum(
    actual_demand - stock,
    0,
)

actual_shortage = (
    actual_deficit > 0
).astype(int)

methods = {
    "Persistence": val["demand_lag_1"],
    "MovingAverage7": val["demand_mean_7"],
    "MovingAverage28": val["demand_mean_28"],
}

methods[artifact["selected_method"]] = (
    selected_prediction
)

results = []
outputs = {}

print("===== SHORTAGE EVALUATION =====")
print("Evaluation split: test")
print("Observations:", len(val))
print("Forecast horizon: 24 hours")
print("Scenario: no confirmed replenishment")

for method, prediction in methods.items():

    result = predict_shortage(
        prediction,
        stock,
        confirmed_replenishment=0,
    )

    y_pred = result["shortage_risk"]

    predicted_deficit = (
        result["forecasted_deficit_24h"]
    )

    tn, fp, fn, tp = confusion_matrix(
        actual_shortage,
        y_pred,
        labels=[0, 1],
    ).ravel()

    row = {
        "method": method,

        "precision": float(
            precision_score(
                actual_shortage,
                y_pred,
                zero_division=0,
            )
        ),

        "recall": float(
            recall_score(
                actual_shortage,
                y_pred,
                zero_division=0,
            )
        ),

        "f1_score": float(
            f1_score(
                actual_shortage,
                y_pred,
                zero_division=0,
            )
        ),

        "deficit_mae": float(
            mean_absolute_error(
                actual_deficit,
                predicted_deficit,
            )
        ),

        "deficit_rmse": float(
            np.sqrt(
                mean_squared_error(
                    actual_deficit,
                    predicted_deficit,
                )
            )
        ),

        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
    }

    results.append(row)
    outputs[method] = result


ranking = pd.DataFrame(results).sort_values(
    "f1_score",
    ascending=False,
)

reports = ROOT / "reports"

reports.mkdir(exist_ok=True)

ranking.to_csv(
    reports / "shortage_test_comparison.csv",
    index=False,
)

selected_method = artifact["selected_method"]

selected = outputs[selected_method]

output = val[[
    "date",
    "pharmacy_node_id",
    "pharmacy_node",
    "governorate",
    "gtin",
    "available_stock",
    "target_demand",
]].copy()

output["predicted_demand"] = (
    selected["predicted_demand"]
)

output["actual_deficit_no_replenishment"] = (
    actual_deficit
)

output["forecasted_deficit_24h"] = (
    selected["forecasted_deficit_24h"]
)

output["actual_shortage_no_replenishment"] = (
    actual_shortage
)

output["predicted_shortage"] = (
    selected["shortage_risk"]
)

# Observed shortages are retained separately.
# These may differ because of actual deliveries.

output["observed_shortage"] = (
    val["is_shortage"].to_numpy()
)

output.to_csv(
    reports / "shortage_test_predictions.csv",
    index=False,
)

selected_metrics = next(
    row for row in results
    if row["method"] == selected_method
)

summary = {
    "evaluation_split": "test",
    "observations": len(val),
    "demand_forecast_metrics": demand_metrics,
    "horizon_hours": 24,
    "scenario": "no_confirmed_replenishment",
    "selected_demand_method": selected_method,
    "reference_shortages": int(
        actual_shortage.sum()
    ),
    "predicted_shortages": int(
        selected["shortage_risk"].sum()
    ),
    "observed_shortages": int(
        val["is_shortage"].sum()
    ),
    "selected_metrics": selected_metrics,
}

with open(
    reports / "shortage_test_summary.json",
    "w",
) as f:

    json.dump(
        summary,
        f,
        indent=4,
        allow_nan=False,
    )

print("\n===== METHOD COMPARISON =====")
print(ranking.to_string(index=False))

print("\n===== SELECTED MODEL =====")
print(json.dumps(summary, indent=4))

print("\n[PASS] Previous-day stock verified")
print("[PASS] Saved demand model reused")
print("[PASS] Future deliveries excluded")
print("[PASS] Final test split evaluated")
print("[PASS] Shortage reports generated")
print("===== FINAL SHORTAGE EVALUATION SUCCESS =====")
