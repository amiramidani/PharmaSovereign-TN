"""
Train, calibrate and select IsolationForest.
No final test data is used.
"""

from pathlib import Path
from itertools import product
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
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.tunisovereign_core.pharma_ml import (
    PharmaAnomalyEngine,
)

from backend.tunisovereign_core.pharma_features import (
    FEATURE_COLUMNS,
)

train = pd.read_csv(
    ROOT / "data/features_train.csv",
    dtype={"gtin": str},
)

val = pd.read_csv(
    ROOT / "data/features_validation.csv",
    dtype={"gtin": str},
)

assert len(train) == 69580
assert len(val) == 13916
assert train["is_anomaly"].sum() == 0
assert val["is_anomaly"].sum() == 1170

assert set(train["split"]) == {"train"}
assert set(val["split"]) == {"validation"}

assert set(train["lot_number"]).isdisjoint(
    val["lot_number"]
)

y_val = val["is_anomaly"].to_numpy()


def evaluate(y_true, y_pred):

    tn, fp, fn, tp = confusion_matrix(
        y_true, y_pred, labels=[0, 1]
    ).ravel()

    return {
        "precision": float(
            precision_score(
                y_true, y_pred, zero_division=0
            )
        ),
        "recall": float(
            recall_score(
                y_true, y_pred, zero_division=0
            )
        ),
        "f1_score": float(
            f1_score(
                y_true, y_pred, zero_division=0
            )
        ),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
    }


print("===== TRAINING ISOLATION FOREST =====")
print("Training observations:", len(train))
print("Validation observations:", len(val))
print("Number of features:", len(FEATURE_COLUMNS))

results = []
best = None
best_engine = None
best_rank = None

for n_estimators, max_samples in product(
    [100, 200],
    [256, 512, 1024],
):

    engine = PharmaAnomalyEngine(
        n_estimators=n_estimators,
        max_samples=max_samples,
        random_state=42,
    )

    engine.fit(train)

    train_scores = engine.anomaly_scores(train)
    val_scores = engine.anomaly_scores(val)

    for quantile in [0.95, 0.97, 0.99, 0.995]:

        threshold = float(
            np.quantile(train_scores, quantile)
        )

        predictions = (
            val_scores > threshold
        ).astype(int)

        metrics = evaluate(y_val, predictions)

        row = {
            "n_estimators": n_estimators,
            "max_samples": max_samples,
            "quantile": quantile,
            "threshold": threshold,
            **metrics,
        }

        results.append(row)

        print(
            f"Trees={n_estimators} | "
            f"Samples={max_samples} | "
            f"Quantile={quantile} | "
            f"F1={metrics['f1_score']:.4f}"
        )

        # Prefer F1, then recall, then precision.
        rank = (
            metrics["f1_score"],
            metrics["recall"],
            metrics["precision"],
        )

        if best_rank is None or rank > best_rank:

            best = row.copy()
            best_engine = engine
            best_rank = rank


# Restore the exact selected threshold.
best_engine.threshold = best["threshold"]

artifacts = ROOT / "artifacts"
reports = ROOT / "reports"

artifacts.mkdir(exist_ok=True)
reports.mkdir(exist_ok=True)

# Save the fitted model and its configuration.
model_path = artifacts / "pharma_isolation_forest.joblib"

joblib.dump(
    {
        "model": best_engine.model,
        "threshold": best_engine.threshold,
        "features": FEATURE_COLUMNS,
        "sklearn_version": sklearn.__version__,
        "random_state": 42,
    },
    model_path,
    compress=3,
)

# Verify that the saved model works after loading.
saved = joblib.load(model_path)

loaded_scores = -saved["model"].score_samples(
    val[saved["features"]].to_numpy(dtype=float)
)

loaded_predictions = (
    loaded_scores > saved["threshold"]
).astype(int)

assert np.array_equal(
    loaded_predictions,
    best_engine.predict(val),
)

assert len(results) == 24

# Week 1 baseline: fixed thermal threshold.
baseline_pred = (
    (val["temperature_c"] < 2)
    | (val["temperature_c"] > 8)
).astype(int)

baseline = evaluate(y_val, baseline_pred)

ranking = pd.DataFrame(results).sort_values(
    ["f1_score", "recall", "precision"],
    ascending=False,
)

ranking.to_csv(
    reports / "isolation_forest_search.csv",
    index=False,
)

summary = {
    "evaluation_split": "validation",
    "training_rows": len(train),
    "validation_rows": len(val),
    "configurations_tested": len(results),
    "selected_model": best,
    "fixed_threshold_baseline": baseline,
    "features": FEATURE_COLUMNS,
    "sklearn_version": sklearn.__version__,
}

with open(
    reports / "isolation_forest_validation.json",
    "w",
) as f:
    json.dump(summary, f, indent=4)

print("\n===== BEST CONFIGURATION =====")
print(json.dumps(best, indent=4))

print("\n===== WEEK 1 BASELINE =====")
print(json.dumps(baseline, indent=4))

print("\n[PASS] 24 configurations evaluated")
print("[PASS] Model saved successfully")
print("[PASS] Reloaded model predictions verified")
print("[PASS] Final test data not used")

print("\n===== TRAINING SUCCESS =====")
