"""
PharmaSovereign-TN - Week 2
Independent final test evaluation.
No training or parameter tuning.
"""

from pathlib import Path
import sys
import json

import numpy as np
import pandas as pd
import joblib
import sklearn

from sklearn.metrics import (
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    mean_absolute_error,
    mean_squared_error,
    average_precision_score,
    roc_auc_score,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.tunisovereign_core.pharma_features import (
    build_features,
    FEATURE_COLUMNS,
)

from backend.tunisovereign_core.pharma_detection import (
    fixed_threshold,
    rolling_zscore_detection,
    hybrid_detection,
)

from backend.tunisovereign_core.pharma_forecasting import (
    rolling_predictions,
    forecast_temperature,
    HORIZONS,
    WINDOW,
)

reports = ROOT / "reports"

with open(reports / "detection_validation.json") as f:
    detection_config = json.load(f)

with open(reports / "forecasting_validation.json") as f:
    forecasting_config = json.load(f)

assert detection_config["evaluation_split"] == "validation"
assert forecasting_config["evaluation_split"] == "validation"

saved = joblib.load(
    ROOT / "artifacts/pharma_isolation_forest.joblib"
)

assert saved["features"] == FEATURE_COLUMNS
assert saved["sklearn_version"] == sklearn.__version__

# 1. Independent test data
df = pd.read_csv(
    ROOT / "data/pharma_cold_chain.csv",
    dtype={"gtin": str},
    parse_dates=["timestamp"],
)

test = df[df["split"] == "test"].copy()

assert len(test) == 16000
assert test["lot_number"].nunique() == 8

other = df[df["split"] != "test"]

assert set(test["lot_number"]).isdisjoint(
    other["lot_number"]
)

features = build_features(test)

assert len(features) == 15904

assert features["is_anomaly"].sum() == (
    test["is_anomaly"].sum()
)

y = features["is_anomaly"].to_numpy()

X = features[FEATURE_COLUMNS].to_numpy(
    dtype=float
)

scores = -saved["model"].score_samples(X)

ml_pred = (
    scores > saved["threshold"]
).astype(int)

print("===== INDEPENDENT TEST DATA =====")
print("Raw observations:", len(test))
print("Evaluated observations:", len(features))
print("Independent batches:", test["lot_number"].nunique())
print("Anomalies:", int(y.sum()))

# 2. Classification metrics
def classification_metrics(y_true, pred):

    tn, fp, fn, tp = confusion_matrix(
        y_true, pred, labels=[0, 1]
    ).ravel()

    return {
        "precision": float(
            precision_score(y_true, pred, zero_division=0)
        ),
        "recall": float(
            recall_score(y_true, pred, zero_division=0)
        ),
        "f1_score": float(
            f1_score(y_true, pred, zero_division=0)
        ),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
    }


# 3. Evaluate frozen configurations
results = []
details = []

for config in detection_config["best_by_method"]:

    method = config["method"]
    z = config["z_threshold"]

    if method == "Fixed threshold":
        pred = fixed_threshold(features)

    elif method == "IsolationForest":
        pred = ml_pred

    elif method == "Rolling Z-score":
        pred = rolling_zscore_detection(features, z)

    elif method in ["Hybrid OR", "Hybrid AND"]:

        mode = method.split()[-1].lower()

        pred = hybrid_detection(
            features,
            ml_pred,
            z_threshold=z,
            mode=mode,
        )

        assert np.all(
            pred[fixed_threshold(features) == 1] == 1
        )

    else:
        raise ValueError(f"Unknown method: {method}")

    results.append({
        "method": method,
        "z_threshold": z,
        **classification_metrics(y, pred),
    })

    for anomaly in features["anomaly_type"].unique():

        if anomaly == "normal":
            continue

        mask = features["anomaly_type"].eq(
            anomaly
        ).to_numpy()

        details.append({
            "method": method,
            "anomaly_type": anomaly,
            "observations": int(mask.sum()),
            "detected": int(pred[mask].sum()),
            "recall": float(pred[mask].mean()),
        })

    features[method] = pred

detection = pd.DataFrame(results)

print("\n===== FINAL DETECTION RESULTS =====")
print(detection.round(4).to_string(index=False))

detection.to_csv(
    reports / "final_detection_metrics.csv",
    index=False,
)

pd.DataFrame(details).to_csv(
    reports / "final_detection_by_anomaly.csv",
    index=False,
)

features["isolation_score"] = scores

features.to_csv(
    reports / "final_detection_predictions.csv",
    index=False,
)

auc = {
    "roc_auc": float(roc_auc_score(y, scores)),
    "average_precision": float(
        average_precision_score(y, scores)
    ),
}

print("\n===== ISOLATION FOREST SCORE METRICS =====")
print(json.dumps(auc, indent=4))


# 4. Numerical forecasting evaluation
forecast_results = []

for config in forecasting_config["best_by_horizon"]:

    horizon = int(config["horizon_minutes"]) // 5
    method = config["method"]

    frames = []

    for _, group in test.groupby(
        ["gtin", "lot_number"]
    ):

        group = group.sort_values("timestamp")

        pred = rolling_predictions(
            group["temperature_c"].to_numpy(),
            horizon=horizon,
        )

        frames.append(pred)

    evaluation = pd.concat(
        frames, ignore_index=True
    )

    actual = evaluation["actual"]
    predicted = evaluation[method]

    forecast_results.append({
        "method": method,
        "horizon_minutes": horizon * 5,
        "observations": len(evaluation),
        "mae": float(
            mean_absolute_error(actual, predicted)
        ),
        "rmse": float(np.sqrt(
            mean_squared_error(actual, predicted)
        )),
    })

forecasting = pd.DataFrame(forecast_results)

print("\n===== FINAL FORECASTING RESULTS =====")
print(forecasting.round(4).to_string(index=False))

forecasting.to_csv(
    reports / "final_forecasting_metrics.csv",
    index=False,
)


# 5. Early-warning evaluation
# Evaluate only origins with current temperature in range.
# Fixed linear trend method, horizon = 30 minutes.
# This is an exploratory early-warning candidate.

warning_actual = []
warning_predicted = []

for _, group in test.groupby(
    ["gtin", "lot_number"]
):

    values = group.sort_values(
        "timestamp"
    )["temperature_c"].to_numpy()

    for i in range(WINDOW - 1, len(values) - 6):

        current = values[i]

        if not 2 <= current <= 8:
            continue

        history = values[i - WINDOW + 1:i + 1]
        future = values[i + 1:i + 7]

        result = forecast_temperature(
            history,
            horizon=6,
            method="linear",
        )

        actual_risk = bool(
            np.any((future < 2) | (future > 8))
        )

        warning_actual.append(int(actual_risk))
        warning_predicted.append(
            int(result["excursion_risk"])
        )

early_warning = classification_metrics(
    warning_actual,
    warning_predicted,
)

early_warning["horizon_minutes"] = 30
early_warning["method"] = "linear"
early_warning["observations"] = len(warning_actual)

print("\n===== EARLY WARNING RESULTS =====")
print(json.dumps(early_warning, indent=4))


# 6. Final scientific report
summary = {
    "evaluation_split": "test",
    "synthetic_data": True,
    "raw_test_rows": len(test),
    "evaluated_detection_rows": len(features),
    "test_batches": 8,
    "selected_detection_config": (
        detection_config["best_overall"]
    ),
    "detection_results": results,
    "isolation_forest_scores": auc,
    "forecasting_results": forecast_results,
    "early_warning_exploratory": early_warning,
}

with open(
    reports / "final_ml_evaluation.json",
    "w",
) as f:
    json.dump(summary, f, indent=4)

print("\n[PASS] Independent test batches")
print("[PASS] Frozen model and parameters")
print("[PASS] Five detection methods evaluated")
print("[PASS] Three forecast horizons evaluated")
print("[PASS] Early-warning evaluation completed")
print("===== FINAL EVALUATION SUCCESS =====")
